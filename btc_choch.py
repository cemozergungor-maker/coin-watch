"""4h price action sanal hesapları (ileri test): btc_price_action_backtest.py'deki iki kıl payı ayar.
  CHoCH 4h  = "D Yapı kırılımı, 4h, EMA200 filtreli"   (Choch, state _choch, config choch)
  İç mum 4h = "E İç mum kırılımı, 4h, EMA200 filtreli" (Choch(rule="E"), state _insidebar, config insidebar)

İç mum kuralı: bir önceki mum ana mumun içinde (iç mum); kapanış ana mumun tepesinin üstünde → LONG, stop ana
mumun dibi (dibinin altında → SHORT, stop ana mumun tepesi). Diğer her şey CHoCH ile aynı. Backtest: eğitimde seçilen
ayar buydu; test 1557 işlem +94R, +0.06R/işlem, t 1.8 (çıta 2) → kıl payı geçmedi.

CHoCH ayrıntıları:

UYARI: Bu ayar önceden yazılan seçim kuralını geçmedi (eğitimde 1h sürüm seçilmişti). Testte +78R, t 2.5, 7 yılın
6'sı pozitif ama işlem başı kenar küçük (+0.09R). Kullanıcı isteğiyle ileri test için eklendi.

Kural (backtestteki gibi, 4 saatlik mumlar, long + short):
  Salınım tepesi/dibi: önceki ve sonraki 5 mumun en yükseği/en düşüğü, 5 mum sonra kesinleşir.
  LONG: son salınım tepesi bir öncekinden düşükken (alçalan tepeler) kapanış son salınım tepesinin üstünde ve
        kapanış > EMA200. Stop: son salınım dibi. SHORT simetrik. Her seviye bir kez.
  Giriş sinyal mumundan sonraki mumun açılışı, hedef 2R, en fazla 30 mum (5 gün). Kapanmış mumlarla, sırayla:
  önce stop (mum stopun ötesinde açılırsa açılıştan), sonra hedef, süre dolunca kapanış. Coin başına tek pozisyon.
Hesap: btc_paper.Paper kuralları (bakiye × risk% / stop mesafesi, kaldıraç sınırı, en küçük emir), ayrı bakiye.
Veri: data-api.binance.vision spot 4h mumları. Sahte paradır.
"""
import time

import numpy as np

import btc_paper
import btc_signals as bs

H4 = 4 * 3_600_000
K = 5
RULES = {
    "D": dict(tag="CHoCH 4h", icon="🔀", state="_choch", cfg="choch",
              warn="<i>CHoCH 4h backtestte kıl payı aday (seçim kuralını geçmedi, işlem başı +0.09R). Sahte paradır, "
                   "yatırım tavsiyesi değildir.</i>",
              rule="4h yapı kırılımı (alçalan tepeler varken son tepenin üstünde kapanış → long, simetrik short), "
                   "stop son salınım"),
    "E": dict(tag="İç mum 4h", icon="📦", state="_insidebar", cfg="insidebar",
              warn="<i>İç mum 4h backtestte kıl payı aday (t 1.8, çıta 2; işlem başı +0.06R, maliyet 2 katına çıkınca "
                   "≈0). Sahte paradır, yatırım tavsiyesi değildir.</i>",
              rule="4h iç mum kırılımı (iç mumdan sonra kapanış ana mumun tepesinin üstünde → long, dibinin altında "
                   "→ short), stop ana mumun karşı ucu"),
}


def ema(x, n):
    a, out, m = 2 / (n + 1), np.empty(len(x)), x[0]
    for i, v in enumerate(x):
        m = a * v + (1 - a) * m
        out[i] = m
    return out


def swings(h, l):
    """j mumunda kesinleşmiş son ve önceki salınım tepesi/dibi (btc_price_action_backtest.swings ile aynı)."""
    N = len(h)
    sh_, shp_, sl_, slp_ = (np.full(N, np.nan) for _ in range(4))
    sh = shp = sl = slp = np.nan
    for j in range(N):
        i = j - K
        if i >= K:
            if h[i] == h[i - K:i + K + 1].max():
                shp, sh = sh, h[i]
            if l[i] == l[i - K:i + K + 1].min():
                slp, sl = sl, l[i]
        sh_[j], shp_[j], sl_[j], slp_[j] = sh, shp, sl, slp
    return sh_, shp_, sl_, slp_


def choch_signals(h, l, c):
    """(j, yön, stop) listesi — btc_price_action_backtest.signals(..., 'D') ile aynı."""
    sh, shp, sl, slp = swings(h, l)
    used, out = set(), []
    for j in range(1, len(c)):
        a, ap, b, bp_ = sh[j - 1], shp[j - 1], sl[j - 1], slp[j - 1]
        if np.isfinite(ap) and a < ap and c[j] > a and ("L", a) not in used and np.isfinite(b):
            used.add(("L", a)); out.append((j, 1, b))
        if np.isfinite(bp_) and b > bp_ and c[j] < b and ("S", b) not in used and np.isfinite(a):
            used.add(("S", b)); out.append((j, -1, a))
    return out


def inside_signals(h, l, c):
    """(j, yön, stop) listesi — btc_price_action_backtest.signals(..., 'E') ile aynı."""
    out = []
    for j in range(2, len(c)):
        if h[j - 1] < h[j - 2] and l[j - 1] > l[j - 2]:
            if c[j] > h[j - 2]:
                out.append((j, 1, l[j - 2]))
            elif c[j] < l[j - 2]:
                out.append((j, -1, h[j - 2]))
    return out


class _Acct(btc_paper.Paper):
    head = ""

    def _say(self, tg, msg):
        if self.notify and tg:
            tg.send(self.head + msg)


class Choch:
    def __init__(self, cfg, state, fetch=None, rule="D"):
        self.rule, R = rule, RULES[rule]
        self.tag, self.icon, self.warn, self.rule_txt = R["tag"], R["icon"], R["warn"], R["rule"]
        self.sig_fn = choch_signals if rule == "D" else inside_signals
        cc = cfg.get(R["cfg"], {})
        self.coins = cc.get("symbols") or cfg["symbols"]
        self.cost = cc.get("cost_pct", 0.14)
        self.target = cc.get("target_r", 2.0)
        self.max_bars = cc.get("max_bars", 30)
        self.fetch = fetch or (lambda sym: bs.klines(sym, "4h", 1000))
        sub = dict(cfg)
        sub["paper"] = dict(start_usdt=cc.get("start_usdt", cfg.get("account_usdt", 130)),
                            risk_pct=cc.get("risk_pct", 1.0), max_leverage=cc.get("max_leverage", 3),
                            max_trades_per_day=cc.get("max_trades_per_day", 20),
                            daily_loss_limit_pct=cc.get("daily_loss_limit_pct", 100),
                            max_open=cc.get("max_open", 10), notify=cc.get("notify", True), notify_skip=False)
        sub["signals"] = []
        self.s = state.setdefault(R["state"], {})
        self.acct = _Acct(sub, {"_paper": self.s})
        self.acct.head = f"{self.icon} <b>{self.tag} sanal</b> "
        self.s.setdefault("meta", {})

    def key(self, sym):
        return f"{sym} [{self.tag}]"

    def tick(self, tg=None, now=None):
        """Her 4 saatlik mum kapanışından sonra bir kez. Dönüş: bir şey yapıldıysa True."""
        now = now or time.time()
        now_ms = int(now * 1000)
        bar = now_ms // H4
        if self.s.get("bar") == bar or now - self.s.get("_try", 0) < 300:
            return False
        self.s["_try"] = now
        data = {}
        for sym in self.coins:
            k = self.fetch(sym)
            if not k:
                return False
            closed = [x for x in k if x["t"] + H4 <= now_ms]
            if len(closed) < 250 or closed[-1]["t"] != (bar - 1) * H4:
                return False                                   # son mum henüz gelmedi, sonra tekrar
            live = [x for x in k if x["t"] == bar * H4]
            data[sym] = (closed, live[0]["o"] if live else closed[-1]["c"])
        did = False
        for sym, (k, px_now) in data.items():
            t = np.array([x["t"] for x in k])
            o, h, l, c = (np.array([x[f] for x in k], dtype=float) for f in "ohlc")
            key = self.key(sym)
            m = self.s["meta"].get(key)
            if m and key in self.s["pos"]:
                did |= self._manage(key, m, t, o, h, l, c, tg)
            if key in self.s["pos"]:
                continue
            self.s["meta"].pop(key, None)
            sig = self._signal(o, h, l, c)
            if not sig:
                continue
            d, stop = sig
            E = px_now
            risk = (E - stop) * d
            if risk <= 0 or risk / E < 0.001:
                continue
            T = E + d * self.target * risk
            self.acct.open(key, sym, dict(entry=E, side=d, sl0=stop), self.cost, tg)
            if key in self.s["pos"]:
                self.s["meta"][key] = dict(stop=stop, target=T, t_entry=int(bar * H4), side=d)
                if tg:
                    tg.send(f"{self.icon} {sym.replace('USDT', '')} {'LONG' if d == 1 else 'SHORT'} · giriş {E:,.6g} · stop "
                            f"{stop:,.6g} · hedef {T:,.6g} (2R) · en geç 5 gün\n" + self.warn)
                did = True
        self.s["bar"] = bar
        return did

    def _signal(self, o, h, l, c):
        """Son kapanmış mumda sinyal varsa (yön, stop); yoksa None."""
        j = len(c) - 1
        sig = [s for s in self.sig_fn(h, l, c) if s[0] == j]
        if not sig:
            return None
        _, d, stop = sig[0]
        e200 = ema(c, 200)
        if (c[j] - e200[j]) * d <= 0:
            return None
        return d, stop

    def _manage(self, key, m, t, o, h, l, c, tg):
        d, stop, T = m["side"], m["stop"], m["target"]
        idx = [i for i in range(len(t)) if t[i] >= m["t_entry"] and t[i] > m.get("t_done", -1)]
        for n, i in enumerate(idx):
            held = int((t[i] - m["t_entry"]) // H4) + 1
            hit_s = l[i] <= stop if d == 1 else h[i] >= stop
            hit_t = h[i] >= T if d == 1 else l[i] <= T
            if hit_s:
                px = min(o[i], stop) if d == 1 else max(o[i], stop)
                self.acct.close(key, px, "stop", tg)
                return True
            if hit_t:
                self.acct.close(key, T, "hedef 2R", tg)
                return True
            if held >= self.max_bars:
                self.acct.close(key, c[i], f"süre doldu ({self.max_bars} mum)", tg)
                return True
            m["t_done"] = int(t[i])
        return False

    def summary_line(self, prices):
        eq, _ = self.acct.equity(prices)
        st = self.s
        return (f"{self.icon} {self.tag} sanal: <b>{eq:.2f}</b> USDT ({(eq - st['start']) / st['start'] * 100:+.1f}%), "
                f"açık {len(st['pos'])}, kapanan {len(st['hist'])}")

    def text(self, prices):
        body = self.acct.text(prices)
        body = body.replace("🧾 <b>Sanal hesap</b>", f"{self.icon} <b>{self.tag} sanal hesap</b>", 1)
        lines = [x for x in body.split("\n") if not x.startswith("<i>Kurallar")]
        lines.append(f"<i>Kural: {self.rule_txt}, {RULES[self.rule].get('filt', 'EMA200 yönünde')}, hedef 2R, en fazla 5 gün. "
                     "İşlem başı %1 risk, ≤3x, "
                     "%0.14 maliyet, funding hariç.</i>")
        lines.append(self.warn)
        return "\n".join(lines)
