"""Sanal hesap (paper trading): btc_trend sinyallerini sahte bakiyeyle USDT cinsinden işler.

btc_trader.py'nin kurallarıyla aynı: bakiye × risk% / stop mesafesi, kaldıraç sınırı, en küçük emir,
günlük işlem ve zarar limiti (UTC günü), TP1'de yarısı kapanır, stop girişe çekilir.
Fark: 10 coin aynı hesapta (aynı anda en fazla `max_open` pozisyon) ve emir borsaya gitmez.
Dolum sinyal fiyatından kabul edilir; maliyet profilin cost_pct'si (gidiş-dönüş). Funding dahil değil
(fapi GitHub'dan erişilemiyor).
"""
import time
from datetime import datetime, timezone


def floor_step(x, step):
    return int(x / step + 1e-9) * step if step else x


class Paper:
    def __init__(self, cfg, state):
        self.cfg = cfg
        tc, pc = cfg.get("trader", {}), cfg.get("paper", {})
        self.risk_pct = pc.get("risk_pct", tc.get("risk_per_trade_pct", 1.0))
        self.lev = pc.get("max_leverage", tc.get("max_leverage", 3))
        self.max_day = pc.get("max_trades_per_day", tc.get("max_trades_per_day", 3))
        self.loss_lim = pc.get("daily_loss_limit_pct", tc.get("daily_loss_limit_pct", 3.0))
        self.max_open = pc.get("max_open", 3)
        self.notify = pc.get("notify", True)
        self.notify_skip = pc.get("notify_skip", False)   # 10 coinde çok mesaj olur; sayılar raporda
        start = float(pc.get("start_usdt", cfg.get("account_usdt", 130)))
        self.s = state.setdefault("_paper", {})
        self.s.setdefault("start", start)
        self.s.setdefault("bal", start)
        for k, v in (("pos", {}), ("hist", []), ("skip", {})):
            self.s.setdefault(k, v)

    # ---- yardımcılar ----
    def _day(self):
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        d = self.s.get("day")
        if not d or d["date"] != today:
            self.s["day"] = d = {"date": today, "start": self.s["bal"], "trades": 0}
        return d

    def _skip(self, key, why, tg):
        self.s["skip"][why] = self.s["skip"].get(why, 0) + 1
        self.s["last_skip"] = dict(t=time.time(), key=key, why=why)
        if self.notify_skip and tg:
            tg.send(f"🧾 Sanal hesap: {key} açılmadı — {why}.")

    def _say(self, tg, msg):
        if self.notify and tg:
            tg.send("🧾 <b>Sanal hesap</b> " + msg)

    # ---- sinyal olayları (btc_trend.check_signals çağırır) ----
    def open(self, key, sym, pos, cost_pct, tg=None):
        if key in self.s["pos"]:
            return
        d = self._day()
        if d["trades"] >= self.max_day:
            return self._skip(key, f"günlük işlem sınırı ({self.max_day})", tg)
        if self.s["bal"] < d["start"] * (1 - self.loss_lim / 100):
            return self._skip(key, f"günlük zarar sınırı (%{self.loss_lim:g})", tg)
        if len(self.s["pos"]) >= self.max_open:
            return self._skip(key, f"aynı anda en fazla {self.max_open} pozisyon", tg)
        entry, s = pos["entry"], pos["side"]
        dist = abs(entry - pos["sl0"])
        if not dist:
            return
        bal = self.s["bal"]
        mn, min_qty, step = self.cfg.get("min_order", {}).get(sym, [5.0, 0.0, 0.0])
        used = sum(p["qty"] * p["entry"] / self.lev for p in self.s["pos"].values())
        free = bal - used
        risk_usdt = bal * self.risk_pct / 100
        ok = lambda q: q > 0 and q >= min_qty and q * entry >= mn
        q_risk = floor_step(risk_usdt / dist, step)
        qty = floor_step(min(risk_usdt / dist, free * self.lev / entry * 0.98), step)
        if not ok(qty):
            return self._skip(key, "serbest teminat yetmiyor" if ok(q_risk) else "risk en küçük emrin altında", tg)
        fee = qty * entry * cost_pct / 200          # gidiş-dönüş maliyetin yarısı girişte
        self.s["bal"] -= fee
        self.s["pos"][key] = dict(sym=sym, side=s, entry=entry, sl0=pos["sl0"], qty=qty, qty0=qty, step=step,
                                  min_qty=min_qty, cost_pct=cost_pct, risk=qty * dist, pnl=-fee, t=time.time())
        d["trades"] += 1
        self._say(tg, f"{key} {'LONG' if s == 1 else 'SHORT'} açtı: {qty:.6g} @ {entry:,.6g} "
                      f"≈ {qty * entry:,.0f} USDT, risk ≈ {qty * dist:.2f} USDT · bakiye {self.s['bal']:.2f}")

    def _realize(self, p, qty, price):
        pnl = (price - p["entry"]) * p["side"] * qty - qty * price * p["cost_pct"] / 200
        p["pnl"] += pnl
        p["qty"] = round(p["qty"] - qty, 10)
        self.s["bal"] += pnl
        return pnl

    def tp1(self, key, price, tg=None):
        p = self.s["pos"].get(key)
        if not p or p.get("tp1_hit"):
            return
        p["tp1_hit"] = True
        half = floor_step(p["qty"] / 2, p["step"])
        if half >= max(p["min_qty"], 1e-12):     # btc_trader gibi: yarım miktar en küçük emrin altındaysa kapatmaz
            pnl = self._realize(p, half, price)
            self._say(tg, f"{key} TP1: yarısı kapandı {pnl:+.2f} USDT · bakiye {self.s['bal']:.2f}")

    def close(self, key, price, why, tg=None):
        p = self.s["pos"].pop(key, None)
        if not p:
            return
        self._realize(p, p["qty"], price)
        r = p["pnl"] / p["risk"] if p["risk"] else 0.0
        self.s["hist"].append(dict(t=time.time(), t_open=p["t"], key=key, sym=p["sym"], side=p["side"],
                                   pnl=round(p["pnl"], 4), r=round(r, 3), why=why))
        self.s["hist"] = self.s["hist"][-500:]
        self._say(tg, f"{key} kapandı ({why}): <b>{p['pnl']:+.2f} USDT</b> ({r:+.2f}R) · "
                      f"bakiye <b>{self.s['bal']:.2f}</b> USDT")

    # ---- rapor ----
    def equity(self, prices):
        unreal = sum((prices.get(p["sym"], p["entry"]) - p["entry"]) * p["side"] * p["qty"]
                     for p in self.s["pos"].values())
        return self.s["bal"] + unreal, unreal

    def text(self, prices, days=None):
        s = self.s
        eq, unreal = self.equity(prices)
        h = s["hist"] if days is None else [x for x in s["hist"] if x["t"] >= time.time() - days * 86400]
        head = "tüm zamanlar" if days is None else f"son {days} gün"
        lines = [f"🧾 <b>Sanal hesap</b> ({head})",
                 f"<code>Başlangıç {s['start']:.2f} │ Bakiye {s['bal']:.2f} │ Açıkla {eq:.2f} USDT "
                 f"({(eq - s['start']) / s['start'] * 100:+.1f}%)</code>"]
        if h:
            n, w = len(h), sum(x["pnl"] > 0 for x in h)
            lines.append(f"Kapanan {n} işlem, isabet %{w / n * 100:.0f}, toplam <b>{sum(x['pnl'] for x in h):+.2f} USDT</b>, "
                         f"ort. {sum(x['r'] for x in h) / n:+.2f}R/işlem")
            # Uyuşma kontrolü: sanal hesabın R'si backtest beklentisiyle
            for pr in self.cfg.get("signals", []):
                k = [x for x in h if x["key"].endswith(f"[{pr['name']}]")]
                if pr.get("backtest_r") is not None and k:
                    lines.append(f"🧪 {pr['name']}: sanal {sum(x['r'] for x in k) / len(k):+.2f}R/işlem ({len(k)}) · "
                                 f"backtest {pr['backtest_r']:+.2f}R" + (" — 30 işlemden az, fark normal" if len(k) < 30 else ""))
        else:
            lines.append("Bu dönemde kapanan sanal işlem yok.")
        if s["pos"]:
            lines.append(f"Açık {len(s['pos'])} pozisyon, anlık {unreal:+.2f} USDT:")
            for key, p in s["pos"].items():
                px = prices.get(p["sym"], p["entry"])
                lines.append(f"• {key} {'L' if p['side'] == 1 else 'S'} {p['qty']:.6g} @ {p['entry']:,.6g} → "
                             f"{(px - p['entry']) * p['side'] * p['qty']:+.2f} USDT" + (" (TP1 ✅)" if p.get("tp1_hit") else ""))
        if s["skip"]:
            lines.append("Açılamayan sinyaller: " + ", ".join(f"{k} {v}" for k, v in
                                                            sorted(s["skip"].items(), key=lambda x: -x[1])))
        lines.append(f"<i>Kurallar: %{self.risk_pct:g} risk, ≤{self.lev}x, günde ≤{self.max_day} işlem, "
                     f"günlük zarar ≤%{self.loss_lim:g}, aynı anda ≤{self.max_open}. Dolum sinyal fiyatından, "
                     f"maliyet dahil, funding hariç. Sahte paradır, yatırım tavsiyesi değildir.</i>")
        return "\n".join(lines)
