#!/usr/bin/env python3
"""
btc_market.py — btc_trend icin piyasa bilgileri (hepsi ucretsiz, GitHub'dan erisilebilir):
  - Binance duyurulari: yeni listeleme / delist (www.binance.com bapi) + spot'ta yeni acilan USDT ciftleri
  - Coinbase primi: BTC Coinbase (USD) / Binance (USDT, Coinbase USDT-USD ile duzeltilmis) - 1
  - Baglam: Korku/Acgozluluk (alternative.me), BTC dominansi + toplam piyasa (CoinGecko), stablecoin piyasa degeri
  - Makro takvim: ABD yuksek etkili veriler (ForexFactory haftalik JSON), olaydan once uyari
  - /piyasa komutu
Bilgi amaclidir; backtest edilmedi.
"""
import logging
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

log = logging.getLogger("btc_market")
TZ = ZoneInfo("Europe/Istanbul")
H = {"User-Agent": "coin-watch/2.0", "Accept": "application/json"}
ANN = "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query?type=1&catalogId={}&pageNo=1&pageSize=10"
ANN_LINK = "https://www.binance.com/en/support/announcement/{}"
BAPI = "https://data-api.binance.vision/api/v3"
CB = "https://api.exchange.coinbase.com/products/{}/ticker"
FNG = "https://api.alternative.me/fng/?limit=2"
CG = "https://api.coingecko.com/api/v3"
FF = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
GUN = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]


def get(url, timeout=20):
    try:
        r = requests.get(url, headers=H, timeout=timeout)
        r.raise_for_status()
        return r.json()
    except (requests.RequestException, ValueError) as e:
        log.warning("istek hatasi %s: %s", url[:80], e)
        return None


def usd(x):
    a = abs(x)
    s = f"${a/1e12:.2f}T" if a >= 1e12 else f"${a/1e9:.2f}B" if a >= 1e9 else f"${a/1e6:.1f}M"
    return ("-" if x < 0 else "") + s


class Market:
    def __init__(self, cfg):
        self.c = cfg.get("market", {})
        self.last = {}
        self.cache = {}

    def due(self, key, sec):
        if time.time() - self.last.get(key, 0) < sec:
            return False
        self.last[key] = time.time()
        return True

    def cached(self, key, sec, fn):
        t, v = self.cache.get(key, (0, None))
        if v is None or time.time() - t > sec:
            v = fn()
            if v is not None:
                self.cache[key] = (time.time(), v)
        return v if v is not None else self.cache.get(key, (0, None))[1]

    # ------------------------------------------------------------ duyurular
    def announcements(self, state, tg):
        seen = state.get("_ann_seen")
        skip = [w.lower() for w in self.c.get("ann_skip", [])]
        items = []
        for cat, label in ((48, "🆕 Yeni listeleme"), (161, "⛔ Delist")):
            d = get(ANN.format(cat))
            try:
                arts = d["data"]["catalogs"][0]["articles"]
            except (TypeError, KeyError, IndexError):
                continue
            items += [(a["id"], label, a["title"], a["code"]) for a in arts]
        if not items:
            return
        ids = {i[0] for i in items}
        if seen is None:      # ilk calisma: sadece kaydet
            state["_ann_seen"] = sorted(ids)
            return
        new = [i for i in items if i[0] not in set(seen)]
        state["_ann_seen"] = sorted(set(seen) | ids)[-300:]
        for _, label, title, code in new:
            if any(w in title.lower() for w in skip):
                continue
            tg.send(f"📢 <b>Binance duyurusu</b> — {label}\n{title}\n<a href=\"{ANN_LINK.format(code)}\">Duyuru</a>\n"
                    "<i>Listeleme/delist haberleri sert hareket yaratabilir; ilk dakikalar çok oynaktır. Tavsiye değildir.</i>")

    def new_spot_pairs(self, state, tg):
        info = get(f"{BAPI}/exchangeInfo?permissions=SPOT", timeout=30)
        if not info:
            return
        syms = {s["symbol"] for s in info.get("symbols", []) if s["quoteAsset"] == "USDT" and s["status"] == "TRADING"}
        old = state.get("_spot_syms")
        state["_spot_syms"] = sorted(syms)
        if old is None:
            return
        new = sorted(syms - set(old))
        if new and len(new) <= 20:    # cok fazlaysa veri hatasi say
            tg.send("🆕 <b>Binance spot'ta işlem başladı:</b> " + ", ".join(new)
                    + "\n<i>Yeni listelenen coinlerde ilk saatler çok oynaktır. Tavsiye değildir.</i>")

    # ------------------------------------------------------------ Coinbase primi
    def premium(self):
        cb = get(CB.format("BTC-USD"))
        ut = get(CB.format("USDT-USD"))
        bn = get(f"{BAPI}/ticker/price?symbol=BTCUSDT")
        try:
            return (float(cb["price"]) / (float(bn["price"]) * float(ut["price"])) - 1) * 100
        except (TypeError, KeyError, ValueError, ZeroDivisionError):
            return None

    def premium_check(self, state, tg):
        p = self.premium()
        if p is None:
            return
        th, out = self.c.get("premium_pct", 0.1), self.c.get("premium_exit_pct", 0.05)
        st = state.setdefault("_cbp", {"zone": 0, "t": 0})
        st["v"] = round(p, 3)
        zone = st["zone"]
        if zone == 0 and abs(p) >= th:
            new = 1 if p > 0 else -1
        elif zone != 0 and abs(p) < out:
            new = 0
        else:
            return
        st["zone"] = new
        if new != 0 and time.time() - st.get("t", 0) >= self.c.get("premium_cooldown_min", 60) * 60:
            st["t"] = time.time()
            tg.send(f"🇺🇸 <b>Coinbase primi {p:+.2f}%</b> — "
                    + ("ABD tarafında alım baskısı (Coinbase BTC daha pahalı)." if new > 0
                       else "ABD tarafında satış baskısı (Coinbase BTC daha ucuz).")
                    + "\n<i>Kurumsal talep göstergesi olarak izlenir; tek başına yön sinyali değil, backtest edilmedi.</i>")

    # ------------------------------------------------------------ makro takvim
    def macro_events(self):
        d = self.cached("ff", 6 * 3600, lambda: get(FF))
        out = []
        for x in d or []:
            if x.get("country") != "USD" or x.get("impact") not in self.c.get("macro_impact", ["High"]):
                continue
            try:
                ts = datetime.fromisoformat(x["date"]).timestamp()
            except (KeyError, ValueError):
                continue
            out.append((ts, x["title"], x.get("forecast") or "", x.get("previous") or ""))
        return sorted(out)

    def macro_check(self, state, tg):
        before = self.c.get("macro_before_min", 60) * 60
        sent = state.setdefault("_macro_sent", [])
        now = time.time()
        groups = {}
        for ts, title, fc, prev in self.macro_events():
            if 0 < ts - now <= before and str(int(ts)) not in sent:
                groups.setdefault(ts, []).append((title, fc, prev))
        for ts, evs in sorted(groups.items()):
            sent.append(str(int(ts)))
            when = datetime.fromtimestamp(ts, TZ).strftime("%H:%M")
            L = [f"⏰ <b>{int((ts - now) // 60)} dk sonra ABD verisi</b> ({when})"]
            for title, fc, prev in evs:
                extra = ", ".join(s for s in (f"beklenti {fc}" if fc else "", f"önceki {prev}" if prev else "") if s)
                L.append(f"• {title}" + (f" ({extra})" if extra else ""))
            L.append("<i>Açıklama anında oynaklık artar, stoplar fitille patlayabilir.</i>")
            tg.send("\n".join(L))
        state["_macro_sent"] = sent[-50:]

    # ------------------------------------------------------------ baglam
    def context(self):
        def fetch():
            out = {}
            f = get(FNG)
            try:
                out["fng"] = (int(f["data"][0]["value"]), f["data"][0]["value_classification"], int(f["data"][1]["value"]))
            except (TypeError, KeyError, IndexError, ValueError):
                pass
            g = get(f"{CG}/global")
            try:
                g = g["data"]
                out["dom"] = g["market_cap_percentage"]["btc"]
                out["mcap"] = g["total_market_cap"]["usd"]
                out["mcap_ch"] = g["market_cap_change_percentage_24h_usd"]
            except (TypeError, KeyError):
                pass
            s = get(f"{CG}/coins/markets?vs_currency=usd&ids=tether,usd-coin")
            try:
                out["stable"] = sum(x["market_cap"] for x in s)
                out["stable_ch"] = sum(x["market_cap_change_24h"] or 0 for x in s)
            except (TypeError, KeyError):
                pass
            return out or None
        return self.cached("ctx", 600, fetch) or {}

    def context_lines(self):
        c = self.context()
        L = []
        if "fng" in c:
            v, cls, prev = c["fng"]
            tr = {"Extreme Fear": "aşırı korku", "Fear": "korku", "Neutral": "nötr", "Greed": "açgözlülük",
                  "Extreme Greed": "aşırı açgözlülük"}.get(cls, cls)
            L.append(f"😨 Korku/Açgözlülük: <b>{v}</b> ({tr}, dün {prev})")
        if "dom" in c:
            L.append(f"🌐 Toplam piyasa {usd(c['mcap'])} ({c['mcap_ch']:+.1f}% 24s) · BTC dominansı %{c['dom']:.1f}")
        if "stable" in c:
            L.append(f"💵 Stablecoin (USDT+USDC) {usd(c['stable'])} · 24s {'+' if c['stable_ch'] >= 0 else ''}"
                     f"{usd(c['stable_ch'])} ({'piyasaya para giriyor' if c['stable_ch'] > 0 else 'para çıkıyor'})")
        return L

    def piyasa_text(self, state):
        L = ["📊 <b>Piyasa</b>"] + self.context_lines()
        p = self.premium()
        if p is not None:
            L.append(f"🇺🇸 Coinbase primi: {p:+.3f}% "
                     + ("(ABD alım baskısı)" if p >= 0.05 else "(ABD satış baskısı)" if p <= -0.05 else "(nötr)"))
        now = time.time()
        ev = [e for e in self.macro_events() if e[0] > now][:6]
        if ev:
            L.append("\n⏰ <b>Yaklaşan ABD verileri</b> (İstanbul saati)")
            for ts, title, fc, prev in ev:
                dt = datetime.fromtimestamp(ts, TZ)
                L.append(f"• {GUN[dt.weekday()]} {dt.strftime('%d.%m %H:%M')} {title}"
                         + (f" (bek. {fc})" if fc else ""))
        L.append("\n<i>Bilgi amaçlıdır, yatırım tavsiyesi değildir.</i>")
        return "\n".join(L)

    # ------------------------------------------------------------ ana dongu
    def tick(self, state, tg):
        c = self.c
        jobs = [("ann", c.get("ann_interval_min", 5) * 60, lambda: self.announcements(state, tg)),
                ("pairs", 15 * 60, lambda: self.new_spot_pairs(state, tg)),
                ("cbp", c.get("premium_interval_sec", 60), lambda: self.premium_check(state, tg)),
                ("macro", 60, lambda: self.macro_check(state, tg))]
        for key, sec, fn in jobs:
            if c.get(key, True) is False or not self.due(key, sec):
                continue
            try:
                fn()
            except Exception as e:  # noqa: BLE001 - bir kaynak bozulsa digerleri calissin
                log.warning("market %s hata: %s", key, e)
