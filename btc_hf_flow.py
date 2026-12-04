#!/usr/bin/env python3
"""
btc_hf_flow.py — H3 "emir akışı momentumu" (order-flow momentum) backtesti, BTCUSDT perp 1m.

Hipotez: son L dakikadaki taker alış/satış dengesizliği (tb/v), isteğe bağlı kısa bir kırılımla
(fiyat son N mumun en yükseği/en düşüğü dışında) birlikte, sonraki H dakikada devam öngörür.
Literatür etkinin ~1 bp brüt ve çoğunlukla eşzamanlı olduğunu söylüyor: bu bir kontrol /
yanlışlama testi, ızgara küçük tutuldu (60 varyant).

Kurallar (nedensel):
  - Dengesizlik I_L = 2 * sum(tb) / sum(v) - 1, i. mumun kapanışında, sadece 0..i mumlarıyla.
  - Eşik: Y1 (örneklem içi) |I_L| dağılımının q. yüzdeliği; sabit sayı olarak tüm yıllara uygulanır.
  - Kırılım (N>0): long için c[i] > max(h[i-N..i-1]); short için c[i] < min(l[i-N..i-1]).
  - Giriş: i+1 mumunun açılışı, taker. Çıkış: i+H mumunun kapanışı (taker) veya stop
    (stop-market; aynı mumda = stop önce; boşlukla açılırsa açılış fiyatından).
  - Tek pozisyon; yeni sinyal ancak çıkış mumundan itibaren.
  - Maliyet / fonlama / 130 USDT simülasyonu: btc_hf_lib.
  - Seçim sadece Y1'e göre; Y2-Y4 dokunulmadan raporlanır.

Kullanım: python btc_hf_flow.py
"""
import os
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as swv

import btc_hf_lib as L

OUT = Path(os.getenv("H3_OUT", r"C:\Users\USER\AppData\Local\Temp\claude\s\248690888387\scratchpad\H3_results.md"))

LOOKS = [1, 5, 15]          # dengesizlik penceresi (dk)
QS = [0.90, 0.98]           # Y1 |I| yüzdeliği
BRK = [0, 15]               # kırılım penceresi (0 = yok)
HOLD_STOP = [(5, None), (15, None), (15, 0.004), (60, None), (60, 0.004)]


def roll_sum(x, n):
    c = np.r_[0.0, np.cumsum(x)]
    out = np.full(len(x), np.nan)
    out[n - 1:] = c[n:] - c[:-n]
    return out


def fwd_ext(a, H, fn):
    """i için fn(a[i+1 .. i+H]); sonda NaN."""
    out = np.full(len(a), np.nan)
    w = fn(swv(a, H), axis=1)          # w[j] = fn(a[j..j+H-1])
    out[:len(a) - H] = w[1:]
    return out


def run_variant(D, sig, H, stop, fwd_lo, fwd_hi):
    o, h, l, c, t = D["o"], D["h"], D["l"], D["c"], D["t"]
    n = len(c)
    idx = np.flatnonzero(sig)
    idx = idx[idx < n - H - 1]
    trades, p = [], 0
    while p < len(idx):
        i = int(idx[p])
        d = int(sig[i])
        e = i + H
        p0 = o[i + 1]
        k_out, p1 = "T", c[e]
        lo, hi = fwd_lo[i], fwd_hi[i]
        if stop is not None:
            sp = p0 * (1 - d * stop)
            hit = (lo <= sp) if d == 1 else (hi >= sp)
            if hit:
                seg = l[i + 1:e + 1] if d == 1 else h[i + 1:e + 1]
                j = int(np.argmax(seg <= sp)) if d == 1 else int(np.argmax(seg >= sp))
                e = i + 1 + j
                op = o[e]
                p1 = min(op, sp) if d == 1 else max(op, sp)
                k_out = "S"
                lo, hi = l[i + 1:e + 1].min(), h[i + 1:e + 1].max()
        mae = max(0.0, (p0 - lo) / p0) if d == 1 else max(0.0, (hi - p0) / p0)
        trades.append(L.trade(int(t[i + 1]), int(t[e]) + L.MIN, d, p0, p1, "T", k_out, mae))
        p = int(np.searchsorted(idx, e, side="left"))
    return trades


def split_years(trades):
    out = []
    for _, y0, y1 in L.YEARS:
        out.append([x for x in trades if y0 <= x[0] < y1])
    return out


def gross_bp(trades):
    if not trades:
        return 0.0
    return float(np.mean([x[2] * (x[4] - x[3]) / x[3] for x in trades]) * 1e4)


def main():
    print("Veri yükleniyor...")
    D = L.load_1m()
    fund = L.Funding(L.load_funding())
    o, h, l, c, v, tb = (D[k] for k in ("o", "h", "l", "c", "v", "tb"))
    n = len(c)
    print(f"{n} adet 1m mum")
    y1a, y1b = L.year_slices(D["t"])[L.IS_YEAR]

    imb = {}
    for Lk in LOOKS:
        sv, st = roll_sum(v, Lk), roll_sum(tb, Lk)
        with np.errstate(invalid="ignore", divide="ignore"):
            imb[Lk] = np.where(sv > 0, 2 * st / sv - 1, 0.0)
    brk = {0: (np.ones(n, bool), np.ones(n, bool))}
    for N in BRK:
        if N:
            ph = np.full(n, np.inf)
            pl = np.full(n, -np.inf)
            ph[N:] = swv(h, N).max(axis=1)[:-1]
            pl[N:] = swv(l, N).min(axis=1)[:-1]
            brk[N] = (c > ph, c < pl)
    fwd = {H: (fwd_ext(l, H, np.min), fwd_ext(h, H, np.max)) for H in sorted({x[0] for x in HOLD_STOP})}

    rows, gross = [], {}
    for Lk in LOOKS:
        a = np.abs(imb[Lk][y1a:y1b])
        a = a[np.isfinite(a)]
        for q in QS:
            thr = float(np.quantile(a, q))
            for N in BRK:
                up, dn = brk[N]
                sig = np.zeros(n, np.int8)
                sig[(imb[Lk] > thr) & up] = 1
                sig[(imb[Lk] < -thr) & dn] = -1
                for H, stop in HOLD_STOP:
                    name = f"L{Lk} q{q:.2f}(|I|>{thr:.2f}) brk{N} H{H} " + (f"stop{stop * 100:.1f}%" if stop else "stopsuz")
                    tr = run_variant(D, sig, H, stop, *fwd[H])
                    py = split_years(tr)
                    R = L.report_rows(name, py, fund)
                    R["gross_y"] = [gross_bp(x) for x in py]
                    R["mae_max"] = max((x[7] for x in tr), default=0) * 100
                    R["y1_sum"] = R["years"][0]["sum_pct"]
                    rows.append(R)
                    print(f"{name}: {R['per_day']:.1f}/gün, ort. net {R['avg_bp']:.1f} bp, "
                          f"brüt Y1..Y4 " + "/".join(f"{g:.1f}" for g in R["gross_y"]) +
                          f", Y1 {R['y1_sum']:.1f}%, OOS {R['oos_sum']:.1f}%")

    nvar = len(rows)
    elig = [R for R in rows if R["years"][0]["per_day"] >= 10]
    best = max(elig or rows, key=lambda R: R["y1_sum"])
    npass = sum(L.passes(R) for R in rows)
    top = sorted(rows, key=lambda R: R["y1_sum"], reverse=True)[:10]

    md = ["# H3 — Emir akışı momentumu (taker dengesizliği + kırılım), BTCUSDT perp 1m", "",
          f"Varyant sayısı: **{nvar}**. passes() geçen: **{npass}**.", "",
          "Dönemler: " + "; ".join(y[0] for y in L.YEARS) + ". Y1 örneklem içi (eşik ve seçim), Y2-Y4 örneklem dışı.", "",
          "Maliyet: giriş taker (%0.05 + 1 bp), çıkış taker (%0.05 + 1 bp) veya stop (%0.05 + 3 bp), fonlama gerçek oran.", "",
          "## Y1'e göre seçilen varyant (Y1'de >=10 işlem/gün olanlar arasında en yüksek Y1 net)", "",
          L.md_table([best]), "",
          f"passes(): {'EVET' if L.passes(best) else 'HAYIR'}. Ortalama brüt bp Y1..Y4: "
          + " / ".join(f"{g:.2f}" for g in best["gross_y"]) + f". Maks. MAE: %{best['mae_max']:.2f}.", "",
          "## Y1 net getirisine göre ilk 10 varyant", "", L.md_table(top), "",
          "## Tüm varyantlar", "", L.md_table(rows), "",
          "## Brüt (maliyet öncesi) ortalama getiri, bp — Y1 / Y2 / Y3 / Y4", "",
          "| Varyant | Y1 | Y2 | Y3 | Y4 |", "|---|---|---|---|---|"]
    md += [f"| {R['name']} | " + " | ".join(f"{g:.2f}" for g in R["gross_y"]) + " |" for R in rows]
    md += ["", "Bilgi amaçlıdır, yatırım tavsiyesi değildir."]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(md), encoding="utf-8")
    print()
    print(f"Varyant sayısı: {nvar}, passes() geçen: {npass}")
    print("Seçilen (Y1):")
    print(L.md_table([best]))
    print("Brüt bp Y1..Y4:", " / ".join(f"{g:.2f}" for g in best["gross_y"]))
    print("İlk 10 (Y1'e göre):")
    print(L.md_table(top))
    print(f"Yazıldı: {OUT}")


if __name__ == "__main__":
    main()
