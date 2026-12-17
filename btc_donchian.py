"""Donchian 20/10 sanal portföyü (ileri test): btc_pro_portfolio_backtest.py'de çıtayı geçen aday.

Kural (backtestteki gibi, sadece long, kaldıraçsız, spot):
  Her UTC gün kapanışından sonra, her coin için kapanmış günlük mumlarla:
    pozisyon yoksa: kapanış > önceki 20 günün en yüksek kapanışı → AL (o anki portföy değerinin 1/10'u ×
      min(1, %60 / σ); σ = son 30 günün günlük log getirisi std'si × √365. 17 Aralık 2026'dan beri,
      docs/DONCHIAN_PLUS_TESTI.md: oynak coine daha az para, düşüş %27 → %19)
    pozisyon varsa: kapanış < önceki 10 günün en düşük kapanışı → SAT
  Dolum günlük kapanış fiyatından, maliyet taraf başı `cost_side_pct` (spot taker + kayma).
Backtestten fark: backtest her gün ağırlıkları yeniden ayarlıyordu; burada pozisyon açılışta 1/10 alınır, sonra
  dokunulmaz (daha az işlem). İlk çalışmada son günler yeniden oynatılır, o an trendde olan coinler alınır.
Karşılaştırma: başlangıçta 10 coine eşit bölünmüş al-tut.
Veri: data-api.binance.vision spot günlük mumları (GitHub'dan erişiliyor). Sahte paradır.
"""
import math
import time
from datetime import datetime, timezone

import btc_signals as bs

DAY = 86_400_000


def signal_states(closes, n=20, m=10):
    """Kapanış listesi (eskiden yeniye) → her gün sonundaki durum (0/1), backtestteki durum makinesiyle aynı."""
    out, s = [], 0
    for t in range(len(closes)):
        if t >= n:
            c = closes[t]
            if s == 1 and c < min(closes[t - m:t]):
                s = 0
            if s == 0 and c > max(closes[t - n:t]):
                s = 1
        out.append(s)
    return out


def vol_scale(closes, target, win=30):
    """min(1, hedef / yıllık oynaklık); son `win` günlük log getiriden (backtestteki vol_scale ile aynı)."""
    if not target or len(closes) < win + 1:
        return 1.0
    lr = [math.log(closes[i] / closes[i - 1]) for i in range(len(closes) - win, len(closes))]
    mu = sum(lr) / win
    sd = math.sqrt(sum((x - mu) ** 2 for x in lr) / (win - 1)) * math.sqrt(365)
    return min(1.0, target / sd) if sd > 0 else 1.0


class Donchian:
    def __init__(self, cfg, state, fetch=None):
        dc = cfg.get("donchian", {})
        self.coins = dc.get("symbols") or cfg["symbols"]
        self.n, self.m = dc.get("n", 20), dc.get("m", 10)
        self.cost = dc.get("cost_side_pct", 0.1) / 100
        self.notify = dc.get("notify", True)
        self.vol_tgt = dc.get("vol_target_pct", 60) / 100
        self.vol_win = dc.get("vol_window", 30)
        self.fetch = fetch or (lambda sym: bs.klines(sym, "1d", 60))
        start = float(dc.get("start_usdt", cfg.get("account_usdt", 130)))
        self.s = state.setdefault("_donchian", {})
        for k, v in (("start", start), ("cash", start), ("pos", {}), ("hist", []), ("bh", {}), ("eq", [])):
            self.s.setdefault(k, v)

    def _closed(self, sym, now_ms):
        k = self.fetch(sym)
        if not k:
            return None
        k = [x for x in k if x["t"] + DAY <= now_ms]       # sadece kapanmış günler
        return k if len(k) > self.n else None

    def equity(self, prices):
        return self.s["cash"] + sum(p["qty"] * prices.get(sym, p["px"]) for sym, p in self.s["pos"].items())

    def tick(self, tg=None, now=None):
        """Günde bir kez (UTC gün kapanışından sonra). Dönüş: işlem yapıldıysa True."""
        now = now or time.time()
        today = datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%d")
        if self.s.get("day") == today or now - self.s.get("_try", 0) < 600:
            return False
        self.s["_try"] = now                                    # veri gelmezse 10 dk sonra tekrar
        now_ms = int(now * 1000)
        data = {}
        for sym in self.coins:
            k = self._closed(sym, now_ms)
            if k is None:
                return False                                   # veri eksikse sonra tekrar dene
            data[sym] = k
        last = {sym: k[-1]["c"] for sym, k in data.items()}
        sig = {sym: signal_states([x["c"] for x in k], self.n, self.m)[-1] for sym, k in data.items()}
        scale = {sym: vol_scale([x["c"] for x in k], self.vol_tgt, self.vol_win) for sym, k in data.items()}
        first = not self.s.get("day")
        if first:
            self.s["bh"] = {sym: px for sym, px in last.items()}
            self.s["t0"] = now
        msgs = []
        for sym in self.coins:                                  # önce satışlar (nakit açılsın)
            p = self.s["pos"].get(sym)
            if p and sig[sym] == 0:
                px = last[sym]
                val = p["qty"] * px * (1 - self.cost)
                self.s["cash"] += val
                pnl = val - p["cost"]
                self.s["pos"].pop(sym)
                self.s["hist"].append(dict(t=now, t_open=p["t"], sym=sym, entry=p["px"], exit=px, pnl=round(pnl, 4),
                                           pct=round(pnl / p["cost"] * 100, 2)))
                msgs.append(f"🔴 SAT {sym.replace('USDT', '')} @ {px:,.6g} → {pnl:+.2f} USDT ({pnl / p['cost'] * 100:+.1f}%)")
        eq = self.equity(last)
        for sym in self.coins:
            if sym not in self.s["pos"] and sig[sym] == 1:
                usd = min(eq / len(self.coins) * scale[sym], self.s["cash"])
                if usd < 5:
                    continue
                px = last[sym]
                self.s["cash"] -= usd
                self.s["pos"][sym] = dict(qty=usd * (1 - self.cost) / px, px=px, cost=usd, t=now)
                msgs.append(f"🟢 AL {sym.replace('USDT', '')} @ {px:,.6g} · {usd:.2f} USDT"
                            + (f" (oynaklık payı %{scale[sym] * 100:.0f})" if scale[sym] < 1 else "")
                            + (" (başlangıç: zaten trendde)" if first else ""))
        self.s["hist"] = self.s["hist"][-500:]
        eq = self.equity(last)
        self.s["eq"] = (self.s["eq"] + [[today, round(eq, 4)]])[-400:]
        self.s["day"] = today
        self.s["last_px"] = last
        # bir sonraki kapanış için tetik seviyeleri: AL = son n kapanışın en yükseği, ÇIK = son m kapanışın en düşüğü
        self.s["lv"] = {sym: [max(x["c"] for x in k[-self.n:]), min(x["c"] for x in k[-self.m:]), round(scale[sym], 3)]
                        for sym, k in data.items()}
        if msgs and self.notify and tg:
            tg.send("📐 <b>Donchian sanal portföy</b>\n" + "\n".join(msgs) +
                    f"\nDeğer <b>{eq:.2f}</b> USDT ({(eq - self.s['start']) / self.s['start'] * 100:+.1f}%) · "
                    f"{len(self.s['pos'])}/{len(self.coins)} coinde\n<i>Sahte paradır, yatırım tavsiyesi değildir.</i>")
        return bool(msgs)

    def bh_return(self, prices):
        b = self.s.get("bh") or {}
        r = [prices.get(sym, px) / px - 1 for sym, px in b.items() if px]
        return sum(r) / len(r) if r else 0.0

    def summary_line(self, prices):
        prices = {**self.s.get("last_px", {}), **prices}
        eq = self.equity(prices)
        return (f"📐 Donchian sanal: <b>{eq:.2f}</b> USDT ({(eq - self.s['start']) / self.s['start'] * 100:+.1f}%), "
                f"{len(self.s['pos'])}/{len(self.coins)} coinde · al-tut {self.bh_return(prices) * 100:+.1f}%")

    def text(self, prices):
        s = self.s
        prices = {**s.get("last_px", {}), **prices}
        eq = self.equity(prices)
        since = datetime.fromtimestamp(s["t0"], timezone.utc).strftime("%Y-%m-%d") if s.get("t0") else "—"
        lines = [f"📐 <b>Donchian {self.n}/{self.m} sanal portföy</b> (başlangıç {since})",
                 f"<code>Başlangıç {s['start']:.2f} │ Nakit {s['cash']:.2f} │ Değer {eq:.2f} USDT "
                 f"({(eq - s['start']) / s['start'] * 100:+.1f}%)</code>",
                 f"Aynı günden al-tut (10 coin eşit): {self.bh_return(prices) * 100:+.1f}%"]
        if s["eq"]:
            vals = [v for _, v in s["eq"]]
            peak, dd = vals[0], 0.0
            for v in vals:
                peak = max(peak, v)
                dd = max(dd, 1 - v / peak)
            lines.append(f"En büyük düşüş (gün sonları): %{dd * 100:.1f}")
        h = s["hist"]
        if h:
            w = sum(x["pnl"] > 0 for x in h)
            lines.append(f"Kapanan {len(h)} işlem, isabet %{w / len(h) * 100:.0f}, toplam <b>{sum(x['pnl'] for x in h):+.2f} USDT</b>")
        if s["pos"]:
            lines.append("Açık pozisyonlar:")
            for sym, p in s["pos"].items():
                px = prices.get(sym, p["px"])
                lines.append(f"• {sym.replace('USDT', '')} @ {p['px']:,.6g} → {px:,.6g} "
                             f"({(px / p['px'] - 1) * 100:+.1f}%, {p['qty'] * px - p['cost']:+.2f} USDT)")
        else:
            lines.append("Açık pozisyon yok (hepsi nakitte).")
        lv = s.get("lv")
        if lv:
            lines.append(f"Sonraki günlük kapanış için seviyeler ({s.get('day', '—')} kapanışından):")
            for sym in self.coins:
                if sym not in lv:
                    continue
                al, cik = lv[sym][:2]
                sc = lv[sym][2] if len(lv[sym]) > 2 else 1.0
                px = prices.get(sym)
                name = sym.replace("USDT", "")
                if sym in s["pos"]:
                    far = f" (fiyat {(px / cik - 1) * 100:+.1f}% üstünde)" if px else ""
                    lines.append(f"• {name}: pozisyonda · ÇIK kapanış &lt; {cik:,.6g}{far}")
                else:
                    far = f" (fiyat {(px / al - 1) * 100:+.1f}%)" if px else ""
                    lines.append(f"• {name}: AL kapanış &gt; {al:,.6g}{far} · pay %{sc * 10:.0f}")
        lines.append(f"<i>Kural: kapanış {self.n} günlük zirvenin üstünde → al (değerin 1/10'u × min(1, "
                     f"%{self.vol_tgt * 100:g} / {self.vol_win} günlük oynaklık)), {self.m} günlük dibin altında → sat. "
                     f"Günlük kapanıştan dolum, taraf başı %{self.cost * 100:g} maliyet. Backtest (nokta-zamanlı top 10, "
                     f"2024–26): yıllık %+15.8, Sharpe 0.86, düşüş %19; kanıt zayıf (t 1.5). Sahte paradır, yatırım "
                     f"tavsiyesi değildir.</i>")
        return "\n".join(lines)
