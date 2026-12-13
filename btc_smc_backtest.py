#!/usr/bin/env python3
"""
btc_smc_backtest.py — Alfa Trade Club price action playlist kuralları (docs/ALFA_PRICE_ACTION_OZETI.md),
10 coin, Binance vadeli (15m → 1h / 4h). Kurallar sonuç görülmeden sabitlendi.

Ortak (btc_price_action_backtest ile aynı): salınım = önceki/sonraki 5 mumun en yükseği/düşüğü, 5 mum sonra kesinleşir.
ATR 14. Hedef 2R, girişten sonra en fazla 48 mum (1h) / 30 mum (4h), sonra kapanıştan çıkış. Aynı mumda stop+hedef →
önce stop. Maliyet %0.14/işlem (limit girişte bile, temkinli). Coin başına aynı anda tek pozisyon. Risk < %0.1 → yok.

MSB (long; short tam ayna): alçalan tepeler varken (son kesinleşmiş salınım tepesi SH < bir öncekinden) kapanış SH'nin
fitil ucunun üstüne çıkar (videodaki tanım: fitil ucunun ötesinde kapanış). Her SH bir kez.
  m  = SH pivotundan MSB mumuna kadar en düşük mum (kırılım hareketinin başladığı dip).
  SL0 = SH pivotu anında bilinen son salınım dibi. Likidite alındı ⇔ low[m] < SL0.
Bölgeler (MSB mumu kapanışında oluşur, en fazla 100 mum bekler, sadece İLK temas):
  OB          : m ve öncesindeki 5 mum içinde son düşüş mumu (c<o); bölge o mumun low–high'ı.
  OB+FVG      : OB, ve OB'den sonraki ilk 3 mumda yükseliş FVG'si (low[k+1] > high[k-1]) varsa ("dragon fruit").
  BREAKER     : likidite alındıysa; SH pivotu ve öncesindeki 5 mum içinde son yükseliş mumu; bölge low–high.
  MITIGATION  : likidite alınmadıysa (daha yüksek dip); bölge BREAKER ile aynı yöntem.
  QML         : likidite alındıysa; giriş seviyesi SL0 (sol omuz), bölge tabanı low[m] (baş).
  FVG         : m..MSB arasındaki ilk yükseliş FVG'si; bölge [high[k-1], low[k+1]], taban low[m] (hareketin dibi).
Stop: bölge tabanı − 0.1 ATR (QML ve FVG'de taban = baş / hareket dibi).
Giriş:
  limit : fiyat bölge tepesine değince bölge tepesinden (altında açılırsa açılıştan). Dolum mumunda stop görülürse stop.
  teyit : temas mumu bölge tepesinin üstünde kapanırsa sonraki mumun açılışından; kapanmazsa bölge iptal.
Izgara: 6 kural × {1h, 4h} × {limit, teyit} × {filtresiz, EMA200} = 48. EMA200: long sadece MSB kapanışı > EMA200.
Seçim: her kuralda eğitim (2020–2023) net R'si en yüksek ayar; test (2024–2026) dokunulmadan.
Çıta (öncekilerle aynı): testte ≥100 işlem, R > 0, t ≥ 2, test yıllarının ≥2'si pozitif, 7 yılın ≥5'i pozitif.

Kullanım: python btc_smc_backtest.py   Çıktı: ekrana ve docs/SMC_TESTI.md
Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import sys
from datetime import datetime, timezone

import numpy as np

import btc_price_action_backtest as pa

REPORT = pa.gs.BASE_DIR / "docs" / "SMC_TESTI.md"
RULES = ["OB", "OBFVG", "BRK", "MIT", "QML", "FVG"]
NAMES = {"OB": "Order block", "OBFVG": "OB + FVG (dragon fruit)", "BRK": "Breaker block",
         "MIT": "Mitigation block", "QML": "Quasimodo (QML)", "FVG": "Fair value gap"}
LOOK = 5
EXPIRE = 100
YRS, TRAIN_END = pa.YRS, pa.TRAIN_END


def last_candle(o, c, lo, hi, bull):
    for k in range(hi, lo - 1, -1):
        if (c[k] > o[k]) if bull else (c[k] < o[k]):
            return k
    return -1


def zones(B):
    """Long bölgeleri (negatif fiyatla çağrılınca short). Döner: {kural: [(j, tepe, taban)]}."""
    o, h, l, c, a = B["o"], B["h"], B["l"], B["c"], B["atr"]
    S = B["sw"]
    out = {r: [] for r in RULES}
    used = set()
    for j in range(1, len(c)):
        sh, shp = S["sh"][j - 1], S["sh_prev"][j - 1]
        if not (np.isfinite(sh) and np.isfinite(shp) and sh < shp and c[j] > sh and sh not in used):
            continue
        used.add(sh)
        si = int(S["sh_i"][j - 1])
        m = si + int(np.argmin(l[si:j + 1]))
        sl0 = S["sl"][si]
        swept = np.isfinite(sl0) and l[m] < sl0
        ob = last_candle(o, c, max(0, m - LOOK), m, bull=False)
        if ob >= 0:
            out["OB"].append((j, h[ob], l[ob]))
            if any(l[k + 1] > h[k - 1] for k in range(ob + 1, min(ob + 4, j))):
                out["OBFVG"].append((j, h[ob], l[ob]))
        bm = last_candle(o, c, max(0, si - LOOK), si, bull=True)
        if bm >= 0:
            out["BRK" if swept else "MIT"].append((j, h[bm], l[bm]))
        if swept:
            out["QML"].append((j, sl0, l[m]))
        for k in range(m + 1, j):
            if l[k + 1] > h[k - 1]:
                out["FVG"].append((j, l[k + 1], l[m]))
                break
    return out


def build(sym, n_h):
    B = pa.bars(sym, n_h)
    sides = {}
    for d in (1, -1):
        X = dict(t=B["t"])
        if d == 1:
            X.update(o=B["o"], h=B["h"], l=B["l"], c=B["c"])
        else:
            X.update(o=-B["o"], h=-B["l"], l=-B["h"], c=-B["c"])
        X["atr"] = pa.atr(B["h"], B["l"], B["c"])
        X["ema200"] = pa.ema(X["c"], 200)
        X["sw"] = pa.swings(X["h"], X["l"])
        sides[d] = (X, zones(X))
    return sides


def run_cfg(sides, rule, n_h, mode, filt):
    """İki yönü birleştirip coin başına tek pozisyon kuralıyla süzer. Döner: [(yıl, brüt R, net R)]."""
    cand = []
    for d, (X, zs) in sides.items():
        for k, q, tj, rg, E in trades_with_risk(X, zs[rule], n_h, mode, filt):
            cand.append((k, q, tj, rg, E))
    cand.sort()
    busy, rows = -1, []
    for k, q, tj, rg, rn in cand:
        if k <= busy:
            continue
        busy = q
        rows.append((datetime.fromtimestamp(tj / 1000, timezone.utc).year, rg, rn))
    return rows


def trades_with_risk(X, zs, n_h, mode, filt):
    """trades() + maliyet: net R = brüt R − maliyet% × giriş / risk."""
    o, h, l, c, t, a, e = X["o"], X["h"], X["l"], X["c"], X["t"], X["atr"], X["ema200"]
    N, maxh = len(c), pa.MAXH[n_h]
    out = []
    for j, top, base in zs:
        if j < 200 or (filt and c[j] <= e[j]) or c[j] <= top:
            continue
        stop = base - 0.1 * a[j]
        end = min(N - 1, j + EXPIRE)
        hit = np.flatnonzero(l[j + 1:end + 1] <= top)
        if not len(hit):
            continue
        k = j + 1 + hit[0]
        if mode == "limit":
            E = min(o[k], top)
            risk = E - stop
            if risk <= 0 or risk / abs(E) < pa.MIN_RISK:
                continue
            if l[k] <= stop:
                X_ = min(o[k], stop)
                rg = (X_ - E) / risk
                out.append((k, k, t[j], rg, rg - pa.COST_PCT / 100 * abs(E) / risk))
                continue
            s0 = k + 1
        else:
            if c[k] <= top or k + 1 >= N:
                continue
            E, s0 = o[k + 1], k + 1
            risk = E - stop
            if risk <= 0 or risk / abs(E) < pa.MIN_RISK:
                continue
        T = E + pa.TGT * risk
        last = min(N - 1, s0 + maxh - 1)
        if s0 > last:
            continue
        oo, hh, ll = o[s0:last + 1], h[s0:last + 1], l[s0:last + 1]
        hs, ht = ll <= stop, hh >= T
        ia = np.argmax(hs) if hs.any() else len(hs)
        ib = np.argmax(ht) if ht.any() else len(ht)
        if ia < len(hs) and ia <= ib:
            X_, q = min(oo[ia], stop), s0 + ia
        elif ib < len(ht):
            X_, q = T, s0 + ib
        else:
            X_, q = c[last], last
        rg = (X_ - E) / risk
        out.append((k, q, t[j], rg, rg - pa.COST_PCT / 100 * abs(E) / risk))
    return out


def main():
    allr = {}
    for n_h in (1, 4):
        for sym in pa.COINS:
            sides = build(sym, n_h)
            for rule in RULES:
                for mode in ("limit", "teyit"):
                    for filt in (False, True):
                        allr.setdefault((rule, n_h, mode, filt), {})[sym] = run_cfg(sides, rule, n_h, mode, filt)
            print("bitti", n_h, sym, flush=True)
    summ = pa.summ
    tab = []
    for key, per in allr.items():
        rows = [r for v in per.values() for r in v]
        tab.append(dict(key=key, tr=summ([r for r in rows if r[0] <= TRAIN_END]),
                        te=summ([r for r in rows if r[0] > TRAIN_END]), al=summ(rows),
                        cpos=sum(summ([r for r in v if r[0] > TRAIN_END])["R"] > 0 for v in per.values())))

    def passes(x):
        te, al = x["te"], x["al"]
        return (te["n"] >= 100 and te["R"] > 0 and te["t"] >= 2
                and sum(al["yr"][y] > 0 for y in range(TRAIN_END + 1, 2027)) >= 2
                and sum(al["yr"][y] > 0 for y in YRS) >= 5)

    name = lambda k: f"{k[1]}h {k[2]} {'EMA200' if k[3] else 'filtresiz'}"
    best = {r: max((x for x in tab if x["key"][0] == r), key=lambda x: x["tr"]["R"]) for r in RULES}
    L = [f"# Alfa Trade Club SMC kuralları backtesti — {datetime.now(timezone.utc):%Y-%m-%d}\n",
         "Kurallar, ızgara ve çıta: `btc_smc_backtest.py` başındaki açıklama (sonuç görülmeden yazıldı); kaynak "
         "`docs/ALFA_PRICE_ACTION_OZETI.md`. 10 coin, vadeli, 1h ve 4h, hedef 2R, maliyet "
         f"%{pa.COST_PCT}/işlem. Eğitim 2020–2023, test 2024–2026. R = stop mesafesi.\n",
         "## Karar (her kuralda eğitimde en iyi ayar)\n",
         "| Kural | Seçilen ayar | Eğitim R | Test işlem | Test brüt R | **Test net R** | Ort. R | t | İsabet % | "
         "Testte + coin | Sonuç |",
         "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for r in RULES:
        x = best[r]
        L.append(f"| {NAMES[r]} | {name(x['key'])} | {x['tr']['R']:+.0f} | {x['te']['n']} | {x['te']['Rg']:+.0f} | "
                 f"**{x['te']['R']:+.0f}** | {x['te']['avg']:+.3f} | {x['te']['t']:+.1f} | {x['te']['win']:.0f} | "
                 f"{x['cpos']}/10 | " + ("**GEÇTİ (aday)**" if passes(x) else "geçmedi") + " |")
    L.append(f"\nTestte çıtayı geçen ayar (seçimden bağımsız, bilgi): {sum(passes(x) for x in tab)} / {len(tab)}. "
             f"Testte net pozitif: {sum(x['te']['R'] > 0 for x in tab)} / {len(tab)}. "
             f"Testte brüt pozitif: {sum(x['te']['Rg'] > 0 for x in tab)} / {len(tab)}.")
    L += ["", "## Tüm ayarlar\n",
          "| Kural | Ayar | Eğitim n | Eğitim R | Test n | Test brüt R | Test net R | Ort. R | t | "
          + " | ".join(str(y) for y in YRS) + " |",
          "|---|---|---:|---:|---:|---:|---:|---:|---:|" + "---:|" * len(YRS)]
    for x in sorted(tab, key=lambda x: (RULES.index(x["key"][0]), -x["tr"]["R"])):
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
