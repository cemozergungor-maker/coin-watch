#!/usr/bin/env python3
"""
btc_ema50_pullback_backtest.py — X'teki "BEST Day Trading Strategy" videosu (@IamMavion, 16 Ara 2026), 10 coin, vadeli.

Videodaki kurallar (altyazıdan), burada sayıya döküldü (sonuç görülmeden sabit):
  1. EMA 50 (kapanış). Önceki W mumun hepsi EMA'nın ALTINDA kapanmış, bu mum ÜSTÜNDE kapanıyor → kırılım (long kurulum).
  2. Kırılım mumunun gövdesi son 20 mumun ortalama gövdesinin 3 katından büyükse kurulum yok ("çok büyük kırılım").
  3. Kırılımdan sonra üst üste 2 kırmızı mum (kapanış < açılış) = geri çekilme. Çizgi = kırılım mumundan geri
     çekilmenin ilk mumuna kadarki en yüksek tepe (salınım tepesi).
  4. Giriş: kapanış çizginin üstünde → sonraki mumun açılışında long.
  5. İptal: giriş gelmeden herhangi bir kapanış EMA'nın altında → kurulum iptal. Kırılımdan sonra 50 mum içinde giriş
     gelmezse de iptal.
  6. Stop: Chandelier (22 mumun en yüksek tepesi − 3 × ATR22), sinyal mumunda sabitlenir. Hedef 2R.
  Short tam simetrik. Coin başına tek pozisyon. En fazla 96 mum (15m) / 48 (1h) / 30 (4h) tutulur, sonra kapanıştan.
  Aynı mumda stop + hedef → önce stop; stopun ötesinde açılış → açılıştan. Risk girişin %0.1'inden küçükse işlem yok.
  Maliyet %0.14/işlem (R'den düşülür), funding yok.
Izgara: zaman dilimi {15m, 1h, 4h} × W ("bir süredir altında") {5, 20} = 6 ayar.
Seçim: eğitim (2020–2023) toplam net R'si en yüksek ayar; test (2024–2026) dokunulmadan.
Çıta (önceki testlerle aynı): testte ≥100 işlem, toplam R > 0, t ≥ 2, test yıllarının ≥2'si pozitif, 7 yılın ≥5'i pozitif.
Videodaki iddia (AUDJPY 2020–24, 32 işlem, %65 isabet) forex; burada test edilemez, isabet ve R/işlem kıyaslanır.

Kullanım: python btc_ema50_pullback_backtest.py   Çıktı: ekrana ve docs/EMA50_GERI_CEKILME_TESTI.md
Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import sys
from datetime import datetime, timezone

import numpy as np

import btc_multi15_backtest as mb
import btc_patterns_backtest as pb
import btc_price_action_backtest as pa
import btc_strategy_gen_slow as gs

REPORT = gs.BASE_DIR / "docs" / "EMA50_GERI_CEKILME_TESTI.md"
MIN = 60_000
COINS = list(pb.COINS)
TFS = (15, 60, 240)
WS = (5, 20)
MAXH = {15: 96, 60: 48, 240: 30}
TGT, COST_PCT, MIN_RISK, BIG, WAIT = 2.0, 0.14, 0.001, 3.0, 50
YRS, TRAIN_END = pa.YRS, pa.TRAIN_END


def bars(sym, m):
    D = mb.load(sym)
    g = D["t"] // (m * MIN)
    idx = np.flatnonzero(np.r_[True, g[1:] != g[:-1]])
    last = np.r_[idx[1:], len(g)] - 1
    full = (last - idx + 1) == m // 15
    t = g[idx][full] * m * MIN
    keep = (t >= gs.START) & (t < gs.END)
    return dict(t=t[keep], o=D["o"][idx][full][keep], h=np.maximum.reduceat(D["h"], idx)[full][keep],
                l=np.minimum.reduceat(D["l"], idx)[full][keep], c=D["c"][last][full][keep])


def roll(x, n, fn):
    out = np.full(len(x), np.nan)
    for i in range(n - 1, len(x)):
        out[i] = fn(x[i - n + 1:i + 1])
    return out


def signals(B, W):
    """Döner: liste (j, yön, stop); j sinyal mumu (kapanışında bilinir)."""
    o, h, l, c = B["o"], B["h"], B["l"], B["c"]
    e = pa.ema(c, 50)
    a = pa.atr(h, l, c, 22)
    hh, ll = roll(h, 22, np.max), roll(l, 22, np.min)
    body = abs(c - o)
    avgb = roll(body, 20, np.mean)
    above = c > e
    out = []
    for d in (1, -1):
        side = above if d == 1 else ~above
        st = None                                         # dict: j0, line, pulled
        for j in range(max(W, 50), len(c)):
            if st is not None:
                if not side[j] or j - st["j0"] > WAIT:     # EMA'nın öte yanında kapanış / zaman aşımı → iptal
                    st = None
                elif st["line"] is None:
                    red = (c[j] < o[j]) if d == 1 else (c[j] > o[j])
                    red1 = (c[j - 1] < o[j - 1]) if d == 1 else (c[j - 1] > o[j - 1])
                    if red and red1 and j - 1 > st["j0"]:
                        seg = slice(st["j0"], j - 1)        # kırılım mumu → geri çekilmenin ilk mumundan önce
                        st["line"] = h[seg].max() if d == 1 else l[seg].min()
                else:
                    if (c[j] - st["line"]) * d > 0:
                        stop = hh[j] - 3 * a[j] if d == 1 else ll[j] + 3 * a[j]
                        out.append((j, d, stop))
                        st = None
                        continue
            if st is None and side[j] and not side[j - W:j].any():
                if np.isfinite(avgb[j - 1]) and body[j] > BIG * avgb[j - 1]:
                    continue
                st = dict(j0=j, line=None)
    out.sort()
    return out


def simulate(B, sigs, m):
    o, h, l, c, t = B["o"], B["h"], B["l"], B["c"], B["t"]
    N, maxh, busy, trades = len(c), MAXH[m], -1, []
    for j, d, stop in sigs:
        if j + 1 >= N or j + 1 <= busy:
            continue
        E = o[j + 1]
        risk = (E - stop) * d
        if not np.isfinite(risk) or risk <= 0 or risk / E < MIN_RISK:
            continue
        T = E + d * TGT * risk
        end = min(N - 1, j + maxh)
        oo, hh, ll = o[j + 1:end + 1], h[j + 1:end + 1], l[j + 1:end + 1]
        hs, ht = (ll <= stop, hh >= T) if d == 1 else (hh >= stop, ll <= T)
        a_ = np.argmax(hs) if hs.any() else len(hs)
        b_ = np.argmax(ht) if ht.any() else len(ht)
        if a_ < len(hs) and a_ <= b_:
            X, k = (min(oo[a_], stop) if d == 1 else max(oo[a_], stop)), a_
        elif b_ < len(ht):
            X, k = T, b_
        else:
            X, k = c[end], end - j - 1
        rg = (X - E) * d / risk
        busy = j + 1 + k
        trades.append((datetime.fromtimestamp(t[j] / 1000, timezone.utc).year, rg, rg - COST_PCT / 100 * E / risk))
    return trades


def main():
    allr = {}
    for m in TFS:
        for sym in COINS:
            B = bars(sym, m)
            for W in WS:
                allr.setdefault((m, W), {})[sym] = simulate(B, signals(B, W), m)
            print("bitti", m, sym, flush=True)
    tab = []
    for key, per in allr.items():
        rows = [r for v in per.values() for r in v]
        days = (gs.END - gs.START) / 86_400_000
        tab.append(dict(key=key, tr=pa.summ([r for r in rows if r[0] <= TRAIN_END]),
                        te=pa.summ([r for r in rows if r[0] > TRAIN_END]), al=pa.summ(rows), perday=len(rows) / days,
                        coin={s: pa.summ([r for r in v if r[0] > TRAIN_END]) for s, v in per.items()}))

    def passes(x):
        te, al = x["te"], x["al"]
        return (te["n"] >= 100 and te["R"] > 0 and te["t"] >= 2
                and sum(al["yr"][y] > 0 for y in range(TRAIN_END + 1, 2027)) >= 2
                and sum(al["yr"][y] > 0 for y in YRS) >= 5)

    tf = {15: "15m", 60: "1h", 240: "4h"}
    name = lambda k: f"{tf[k[0]]}, W={k[1]}"
    best = max(tab, key=lambda x: x["tr"]["R"])
    b = best
    L = [f"# EMA50 + geri çekilme kırılımı (X videosu) — {datetime.now(timezone.utc):%Y-%m-%d}\n",
         "Kaynak: @IamMavion, \"BEST Day Trading Strategy Explained in 4 Minutes\" (X, 16 Ara 2026). Kurallar, ızgara "
         "ve çıta: `btc_ema50_pullback_backtest.py` başındaki açıklama (sonuç görülmeden yazıldı). 10 coin, vadeli, "
         f"hedef 2R, Chandelier stop (22, 3×ATR), maliyet %{COST_PCT}/işlem. Eğitim 2020–2023, test 2024–2026.\n",
         "Videodaki iddia: AUDJPY 2020–2024, 32 işlem, 21 kârlı (%65) → 2R hedefle ≈ +0.95R/işlem (maliyet hariç).\n",
         "## Karar (eğitimde en iyi ayar)\n",
         f"Seçilen: **{name(b['key'])}** — test {b['te']['n']} işlem, brüt {b['te']['Rg']:+.0f}R, "
         f"**net {b['te']['R']:+.0f}R**, ort. {b['te']['avg']:+.3f}R, t {b['te']['t']:+.1f}, isabet %{b['te']['win']:.0f} → "
         + ("**ÇITAYI GEÇTİ (aday)**" if passes(b) else "**çıtayı geçmedi**") + ".\n",
         f"Testte çıtayı geçen ayar (seçimden bağımsız, bilgi): {sum(passes(x) for x in tab)} / {len(tab)}. "
         f"Testte net pozitif: {sum(x['te']['R'] > 0 for x in tab)} / {len(tab)}, brüt pozitif: "
         f"{sum(x['te']['Rg'] > 0 for x in tab)} / {len(tab)}.\n",
         "## Tüm ayarlar\n",
         "| Ayar | İşlem/gün (10 coin) | Eğitim n | Eğitim R | Test n | Test brüt R | Test net R | Ort. R | t | İsabet % | "
         + " | ".join(str(y) for y in YRS) + " |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|" + "---:|" * len(YRS)]
    for x in sorted(tab, key=lambda x: x["key"]):
        mark = " •" if x is best else ""
        L.append(f"| {name(x['key'])}{mark} | {x['perday']:.1f} | {x['tr']['n']} | {x['tr']['R']:+.0f} | {x['te']['n']} | "
                 f"{x['te']['Rg']:+.0f} | {x['te']['R']:+.0f} | {x['te']['avg']:+.3f} | {x['te']['t']:+.1f} | "
                 f"{x['te']['win']:.0f} | " + " | ".join(f"{x['al']['yr'][y]:+.0f}" for y in YRS) + " |")
    L += ["", "• eğitimde en iyi ayar. Yıl sütunları net R.", "",
          f"## Seçilen ayar, coin bazında test (2024–2026)\n",
          "| Coin | İşlem | Net R | Ort. R | İsabet % |", "|---|---:|---:|---:|---:|"]
    for s, v in b["coin"].items():
        L.append(f"| {s} | {v['n']} | {v['R']:+.0f} | {v['avg']:+.3f} | {v['win']:.0f} |")
    L += ["", "> Bilgi amaçlıdır, yatırım tavsiyesi değildir."]
    txt = "\n".join(L)
    REPORT.write_text(txt, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    main()
