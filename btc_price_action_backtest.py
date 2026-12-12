#!/usr/bin/env python3
"""
btc_price_action_backtest.py — Daha önce denenmemiş 5 price action kuralı, 10 coin, Binance vadeli (15m → 1h / 4h).
(Mum ve grafik formasyonları, ORB, Donchian ayrı raporlarda.)

Ortak tanımlar (sonuç görülmeden sabit):
  Salınım (swing) dibi/tepesi: kendinden önceki ve sonraki 5 mumun en düşüğü/en yükseği; 5 mum sonra kesinleşir ve
  ancak o andan itibaren kullanılır. ATR 14. Trend filtresi: long sadece kapanış > EMA200, short sadece < EMA200.
  Giriş sinyal mumundan sonraki mumun açılışı. Hedef 2R. En fazla 48 mum (1h) / 30 mum (4h) tutulur, sonra kapanıştan
  çıkış. Aynı mumda stop ve hedef → önce stop; mum stopun ötesinde açılırsa açılıştan (kayma). Coin başına aynı anda
  tek pozisyon. Risk girişin %0.1'inden küçükse işlem yok. Maliyet %0.14/işlem (R'den düşülür), funding yok.

Kurallar (her biri long + simetrik short):
  A LİKİDİTE AVI: mum son kesinleşmiş salınım dibinin altına iner ama kapanışı üstünde → LONG. Stop: mumun dibi.
     Her salınım seviyesi bir kez kullanılır.
  B KIRILIM + GERİ TEST: kapanış son salınım tepesini kırar; sonraki 10 mum içinde dibi seviyeye (+%0.1) değip
     kapanışı seviyenin üstünde kalan ilk mum → LONG. Stop: o mumun dibi − 0.1 ATR.
  C DESTEKTE PİN BAR: alt fitil ≥ mum boyunun 2/3'ü, mum boyu ≥ 1 ATR, mum dibi son salınım dibine 0.5 ATR'den yakın
     → LONG. Stop: pin barın dibi.
  D YAPI KIRILIMI (CHoCH): alçalan tepeler varken (son salınım tepesi < bir öncekinden) kapanış son salınım
     tepesinin üstüne çıkar → LONG. Stop: son salınım dibi. Her seviye bir kez.
  E İÇ MUM KIRILIMI: bir önceki mum ana mumun içinde (iç mum); kapanış ana mumun tepesinin üstünde → LONG.
     Stop: ana mumun dibi.
Izgara: her kural × zaman dilimi {1h, 4h} × trend filtresi {yok, EMA200} = 4 ayar, toplam 20.
Seçim: her kuralda eğitim (2020–2023) toplam net R'si en yüksek ayar; test (2024–2026) dokunulmadan.
Çıta (multi15/ORB ile aynı): testte ≥100 işlem, toplam R > 0, işlem başı t ≥ 2, test yıllarının ≥2'si pozitif,
  7 yılın ≥5'i pozitif.

Kullanım: python btc_price_action_backtest.py   Çıktı: ekrana ve docs/PRICE_ACTION_TESTI.md
Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import sys
from datetime import datetime, timezone

import numpy as np

import btc_multi15_backtest as mb
import btc_patterns_backtest as pb
import btc_strategy_gen_slow as gs

REPORT = gs.BASE_DIR / "docs" / "PRICE_ACTION_TESTI.md"
HR = 3_600_000
COINS = list(pb.COINS)
K = 5
TGT = 2.0
COST_PCT = 0.14
MIN_RISK = 0.001
MAXH = {1: 48, 4: 30}
YRS = list(range(2020, 2027))
TRAIN_END = 2023


def bars(sym, n_h):
    D = mb.load(sym)
    g = D["t"] // (n_h * HR)
    idx = np.flatnonzero(np.r_[True, g[1:] != g[:-1]])
    last = np.r_[idx[1:], len(g)] - 1
    full = (last - idx + 1) == 4 * n_h
    t = g[idx][full] * n_h * HR
    keep = (t >= gs.START) & (t < gs.END)
    return dict(t=t[keep], o=D["o"][idx][full][keep], h=np.maximum.reduceat(D["h"], idx)[full][keep],
                l=np.minimum.reduceat(D["l"], idx)[full][keep], c=D["c"][last][full][keep])


def ema(x, n):
    a, out, m = 2 / (n + 1), np.empty_like(x), x[0]
    for i, v in enumerate(x):
        m = a * v + (1 - a) * m
        out[i] = m
    return out


def atr(h, l, c, n=14):
    tr = np.maximum(h - l, np.maximum(abs(h - np.r_[c[0], c[:-1]]), abs(l - np.r_[c[0], c[:-1]])))
    out = np.empty_like(tr)
    out[0] = tr[0]
    for i in range(1, len(tr)):
        out[i] = (out[i - 1] * (n - 1) + tr[i]) / n
    return out


def swings(h, l):
    """Her mum j için: j'de kullanılabilir (kesinleşmiş) son ve bir önceki salınım tepesi/dibi (değer, pivot indeksi)."""
    N = len(h)
    out = {k: np.full(N, np.nan) for k in ("sh", "sh_prev", "sl", "sl_prev", "sh_i", "sl_i")}
    sh = shp = sl = slp = np.nan
    shi = sli = -1
    for j in range(N):
        i = j - K                                   # j'de kesinleşen pivot adayı
        if i >= K:
            if h[i] == h[i - K:i + K + 1].max():
                shp, sh, shi = sh, h[i], i
            if l[i] == l[i - K:i + K + 1].min():
                slp, sl, sli = sl, l[i], i
        out["sh"][j], out["sh_prev"][j], out["sl"][j], out["sl_prev"][j] = sh, shp, sl, slp
        out["sh_i"][j], out["sl_i"][j] = shi, sli
    return out


def signals(B, rule):
    """Döner: liste (j, yön, stop). j sinyal mumu (kapanışında bilinir)."""
    o, h, l, c = B["o"], B["h"], B["l"], B["c"]
    a = B["atr"]
    S = B["sw"]
    out = []
    N = len(c)
    used = set()
    if rule == "A":
        for j in range(1, N):
            sl, sh = S["sl"][j - 1], S["sh"][j - 1]
            if np.isfinite(sl) and ("L", sl) not in used and l[j] < sl < c[j]:
                used.add(("L", sl)); out.append((j, 1, l[j]))
            if np.isfinite(sh) and ("S", sh) not in used and h[j] > sh > c[j]:
                used.add(("S", sh)); out.append((j, -1, h[j]))
    elif rule == "B":
        brk_l = brk_s = None                         # (seviye, kırılım mumu)
        for j in range(1, N):
            sh, sl = S["sh"][j - 1], S["sl"][j - 1]
            if np.isfinite(sh) and c[j] > sh and ("L", sh) not in used:
                used.add(("L", sh)); brk_l = (sh, j); continue
            if np.isfinite(sl) and c[j] < sl and ("S", sl) not in used:
                used.add(("S", sl)); brk_s = (sl, j); continue
            if brk_l and j - brk_l[1] <= 10:
                lv = brk_l[0]
                if l[j] <= lv * 1.001 and c[j] > lv:
                    out.append((j, 1, l[j] - 0.1 * a[j])); brk_l = None
            if brk_s and j - brk_s[1] <= 10:
                lv = brk_s[0]
                if h[j] >= lv * 0.999 and c[j] < lv:
                    out.append((j, -1, h[j] + 0.1 * a[j])); brk_s = None
    elif rule == "C":
        rng = h - l
        lw = np.minimum(o, c) - l
        uw = h - np.maximum(o, c)
        for j in range(1, N):
            if rng[j] < a[j] or rng[j] <= 0:
                continue
            sl, sh = S["sl"][j - 1], S["sh"][j - 1]
            if lw[j] >= rng[j] * 2 / 3 and np.isfinite(sl) and abs(l[j] - sl) <= 0.5 * a[j]:
                out.append((j, 1, l[j]))
            elif uw[j] >= rng[j] * 2 / 3 and np.isfinite(sh) and abs(h[j] - sh) <= 0.5 * a[j]:
                out.append((j, -1, h[j]))
    elif rule == "D":
        for j in range(1, N):
            sh, shp, sl, slp = S["sh"][j - 1], S["sh_prev"][j - 1], S["sl"][j - 1], S["sl_prev"][j - 1]
            if np.isfinite(shp) and sh < shp and c[j] > sh and ("L", sh) not in used and np.isfinite(sl):
                used.add(("L", sh)); out.append((j, 1, sl))
            if np.isfinite(slp) and sl > slp and c[j] < sl and ("S", sl) not in used and np.isfinite(sh):
                used.add(("S", sl)); out.append((j, -1, sh))
    elif rule == "E":
        for j in range(2, N):
            if h[j - 1] < h[j - 2] and l[j - 1] > l[j - 2]:
                if c[j] > h[j - 2]:
                    out.append((j, 1, l[j - 2]))
                elif c[j] < l[j - 2]:
                    out.append((j, -1, h[j - 2]))
    return out


def simulate(B, sigs, n_h, filt):
    o, h, l, c, t = B["o"], B["h"], B["l"], B["c"], B["t"]
    e200 = B["ema200"]
    N = len(c)
    maxh = MAXH[n_h]
    busy = -1
    trades = []
    for j, d, stop in sigs:
        if j + 1 >= N or j + 1 <= busy or j < 200:
            continue
        if filt and (c[j] - e200[j]) * d <= 0:
            continue
        E = o[j + 1]
        risk = (E - stop) * d
        if risk <= 0 or risk / E < MIN_RISK:
            continue
        T = E + d * TGT * risk
        end = min(N - 1, j + maxh)
        oo, hh, ll = o[j + 1:end + 1], h[j + 1:end + 1], l[j + 1:end + 1]
        if d == 1:
            hs, ht = ll <= stop, hh >= T
        else:
            hs, ht = hh >= stop, ll <= T
        a_ = np.argmax(hs) if hs.any() else len(hs)
        b_ = np.argmax(ht) if ht.any() else len(ht)
        if a_ < len(hs) and a_ <= b_:
            X = min(oo[a_], stop) if d == 1 else max(oo[a_], stop)
            k = a_
        elif b_ < len(ht):
            X, k = T, b_
        else:
            X, k = c[end], end - j - 1
        rg = (X - E) * d / risk
        rn = rg - COST_PCT / 100 * E / risk
        busy = j + 1 + k
        trades.append((datetime.fromtimestamp(t[j] / 1000, timezone.utc).year, rg, rn))
    return trades


def summ(rows):
    if not rows:
        return dict(n=0, R=0.0, Rg=0.0, avg=0.0, t=0.0, win=0.0, yr={y: 0.0 for y in YRS})
    a = np.array(rows)
    R = a[:, 2]
    sd = R.std(ddof=1) if len(R) > 1 else 0
    return dict(n=len(R), R=R.sum(), Rg=a[:, 1].sum(), avg=R.mean(), t=R.mean() / sd * np.sqrt(len(R)) if sd else 0.0,
                win=(a[:, 1] > 0).mean() * 100, yr={y: R[a[:, 0] == y].sum() for y in YRS})


NAMES = {"A": "A Likidite avı", "B": "B Kırılım + geri test", "C": "C Destekte pin bar",
         "D": "D Yapı kırılımı (CHoCH)", "E": "E İç mum kırılımı"}


def main():
    allr = {}
    for n_h in (1, 4):
        for sym in COINS:
            B = bars(sym, n_h)
            B["atr"] = atr(B["h"], B["l"], B["c"])
            B["ema200"] = ema(B["c"], 200)
            B["sw"] = swings(B["h"], B["l"])
            for rule in "ABCDE":
                sg = signals(B, rule)
                for filt in (False, True):
                    allr.setdefault((rule, n_h, filt), {})[sym] = simulate(B, sg, n_h, filt)
            print("bitti", n_h, sym, flush=True)
    tab = []
    for key, per in allr.items():
        rows = [r for v in per.values() for r in v]
        tab.append(dict(key=key, tr=summ([r for r in rows if r[0] <= TRAIN_END]),
                        te=summ([r for r in rows if r[0] > TRAIN_END]), al=summ(rows),
                        coin={s: summ([r for r in v if r[0] > TRAIN_END]) for s, v in per.items()}))

    def passes(x):
        te, al = x["te"], x["al"]
        return (te["n"] >= 100 and te["R"] > 0 and te["t"] >= 2
                and sum(al["yr"][y] > 0 for y in range(TRAIN_END + 1, 2027)) >= 2
                and sum(al["yr"][y] > 0 for y in YRS) >= 5)

    name = lambda k: f"{k[1]}h {'EMA200 filtreli' if k[2] else 'filtresiz'}"
    best = {r: max((x for x in tab if x["key"][0] == r), key=lambda x: x["tr"]["R"]) for r in "ABCDE"}
    L = [f"# Price action kuralları — {datetime.now(timezone.utc):%Y-%m-%d}\n",
         "Kurallar, ızgara ve çıta: `btc_price_action_backtest.py` başındaki açıklama (sonuç görülmeden yazıldı). "
         f"10 coin, vadeli, 1h ve 4h, hedef 2R, maliyet %{COST_PCT}/işlem. Eğitim 2020–2023, test 2024–2026. R = stop mesafesi.\n",
         "## Karar (her kuralda eğitimde en iyi ayar)\n",
         "| Kural | Seçilen ayar | Eğitim R | Test işlem | Test brüt R | **Test net R** | Ort. R | t | İsabet % | Sonuç |",
         "|---|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for r in "ABCDE":
        x = best[r]
        L.append(f"| {NAMES[r]} | {name(x['key'])} | {x['tr']['R']:+.0f} | {x['te']['n']} | {x['te']['Rg']:+.0f} | "
                 f"**{x['te']['R']:+.0f}** | {x['te']['avg']:+.3f} | {x['te']['t']:+.1f} | {x['te']['win']:.0f} | "
                 + ("**GEÇTİ (aday)**" if passes(x) else "geçmedi") + " |")
    L.append(f"\nTestte çıtayı geçen ayar (seçimden bağımsız, bilgi): {sum(passes(x) for x in tab)} / {len(tab)}. "
             f"Testte brüt pozitif: {sum(x['te']['Rg'] > 0 for x in tab)} / {len(tab)}.")
    L += ["", "## Tüm ayarlar\n",
          "| Kural | Ayar | Eğitim n | Eğitim R | Test n | Test brüt R | Test net R | Ort. R | t | "
          + " | ".join(str(y) for y in YRS) + " |",
          "|---|---|---:|---:|---:|---:|---:|---:|---:|" + "---:|" * len(YRS)]
    for x in sorted(tab, key=lambda x: (x["key"][0], -x["tr"]["R"])):
        k = x["key"]
        mark = " •" if x is best[k[0]] else ""
        L.append(f"| {NAMES[k[0]]} | {name(k)}{mark} | {x['tr']['n']} | {x['tr']['R']:+.0f} | {x['te']['n']} | "
                 f"{x['te']['Rg']:+.0f} | {x['te']['R']:+.0f} | {x['te']['avg']:+.3f} | {x['te']['t']:+.1f} | "
                 + " | ".join(f"{x['al']['yr'][y]:+.0f}" for y in YRS) + " |")
    L += ["", "• kuralın eğitimde en iyi ayarı. Yıl sütunları net R.", "", "> Bilgi amaçlıdır, yatırım tavsiyesi değildir."]
    txt = "\n".join(L)
    REPORT.write_text(txt, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    main()
