#!/usr/bin/env python3
"""
btc_hf_fade.py — H1: "aşırı hareket / tasfiye dalgası vekili" tersine işlem (fade) backtesti.

Fikir: kısa pencerede olağandışı büyük bir hareketten sonra (N-dakikalık getiri > k × kayan σ,
isteğe bağlı hacim >= 2 × kayan ortalama ve tek yönlü taker akışı), zorunlu/panik akış fiyatı
taşırdığı için BTC kısmen geri döner. Bu script hareketin tersine pozisyon açar.

  - Sinyaller nedensel: sadece sinyal mumunun kapanışına kadarki veri. σ ve hacim tabanı son
    1 günün (sinyal mumu dahil) mumlarından; giriş bir SONRAKİ mumda olduğu için sızıntı yok.
  - Sinyal zaman dilimi 1m veya 5m; işlem yürütme her zaman 1m mumlarla.
  - Giriş: 'T' = sinyalden sonraki 1m mumun açılışı (taker);
           'M' = hareket yönünde ek 0.25σ uzağa limit; sonraki 5 dakikada fiyat limiti en az
                 1 tick GEÇERSE dolar (maker), dolmazsa işlem yok.
  - Çıkış: süre (15/60/240 dk, taker, süre sonu mumunun kapanışı); isteğe bağlı stop (taker 'S',
           hareket kadar ters yön) + hedef (hareketin %50'si geri dönüş, maker, geçerse).
           Aynı mumda stop + hedef = önce stop. Maker dolum mumunda hedef sayılmaz, stop sayılır.
  - Tek seferde tek pozisyon; yıl sonunda açık pozisyon son kapanıştan kapanır.
  - Seçim: en iyi varyant SADECE Y1 sonucuna göre; Y2-Y4 dokunulmadan raporlanır.

Çalıştırma: python btc_hf_fade.py   (veri btc_hf_lib ile .cache_hf/ altından okunur)
Bilgi amaçlıdır, yatırım tavsiyesi değildir.
"""
import itertools
import time
from pathlib import Path

import numpy as np

import btc_hf_lib as L

OUT_MD = Path(r"C:\Users\USER\AppData\Local\Temp\claude\s\248690888387\scratchpad\H1_results.md")
MIN = L.MIN
DAY_MIN = 1440
MAKER_OFF = 0.25      # maker limit uzaklığı (σ_N cinsinden), hareket yönünde
MAKER_WIN = 5         # maker dolum penceresi (1m mum)


# --------------------------------------------------------------------------- #
# Sinyaller (vektörel)
# --------------------------------------------------------------------------- #
def _roll_sum(x, w):
    """x[i-w+1..i] toplamı (i < w-1 için NaN)."""
    cs = np.r_[0.0, np.cumsum(x)]
    out = np.full(len(x), np.nan)
    out[w - 1:] = cs[w:] - cs[:-w]
    return out


def signals(B, tf, n, k, filt):
    """B: tf dakikalık mumlar. Dönüş: (sinyal mumu indeksleri, yön d (fade), hareket oranı, σ_N oranı).
    Hareket: c[i]/c[i-n]-1. σ_N = σ(1-mum log getiri, son 1 gün) * sqrt(n)."""
    c, v, tb = B["c"], B["v"], B["tb"]
    W = DAY_MIN // tf
    r = np.r_[np.nan, np.diff(np.log(c))]
    r0 = np.nan_to_num(r)
    s1 = _roll_sum(r0, W)
    s2 = _roll_sum(r0 * r0, W)
    sig1 = np.sqrt(np.maximum(s2 / W - (s1 / W) ** 2, 0.0))
    sigN = sig1 * np.sqrt(n)
    mv = np.full(len(c), np.nan)
    mv[n:] = c[n:] / c[:-n] - 1.0
    ok = np.abs(mv) >= k * sigN
    ok[:W + n] = False
    if filt == "vf":
        vN = _roll_sum(v, n)
        vbase = _roll_sum(v, W) / W * n
        tbN = _roll_sum(tb, n)
        imb = np.where(vN > 0, (2 * tbN - vN) / np.where(vN > 0, vN, 1), 0.0)   # +1 = hep taker alış
        ok &= vN >= 2.0 * vbase
        ok &= np.sign(mv) * imb >= 0.2          # akış hareket yönünde tek taraflı
    idx = np.flatnonzero(ok)
    return idx, -np.sign(mv[idx]).astype(int), mv[idx], sigN[idx]


# --------------------------------------------------------------------------- #
# İşlem simülasyonu (sadece işlemler üzerinde döngü)
# --------------------------------------------------------------------------- #
def simulate(D, ent_idx, dirs, moves, sigs, ya, yb, entry, hold, sltp):
    """ent_idx: sinyal kapanışından sonraki ilk 1m mumun indeksi. [ya, yb) = yıl aralığı (1m)."""
    t, o, h, l, c = D["t"], D["o"], D["h"], D["l"], D["c"]
    trades = []
    free_from = ya            # bu indeksten itibaren yeni pozisyon açılabilir
    last = yb - 1
    j = int(np.searchsorted(ent_idx, ya))
    n_sig = len(ent_idx)
    while j < n_sig:
        e = int(ent_idx[j])
        if e >= yb:
            break
        if e < free_from:
            j = int(np.searchsorted(ent_idx, free_from))
            continue
        d, mvabs, sg = int(dirs[j]), abs(moves[j]), sigs[j]
        if entry == "T":
            p0, fb, kin = o[e], e, "T"
        else:
            lim = c[e - 1] * (1 - d * MAKER_OFF * sg)
            w1 = min(e + MAKER_WIN, yb)
            if d == 1:
                hit = np.flatnonzero(l[e:w1] <= lim - L.TICK)
            else:
                hit = np.flatnonzero(h[e:w1] >= lim + L.TICK)
            if len(hit) == 0:
                free_from = w1
                j += 1
                continue
            p0, fb, kin = lim, e + int(hit[0]), "M"   # bekleyen limit kendi fiyatından dolar
        x = min(fb + hold - 1, last)
        p1, kout = c[x], "T"
        if sltp:
            sl = p0 * (1 - d * mvabs)            # hareket kadar daha ters gider -> stop
            tp = p0 * (1 + d * 0.5 * mvabs)      # hareketin yarısı geri döner -> hedef (maker)
            hh, ll = h[fb:x + 1], l[fb:x + 1]
            if d == 1:
                st = np.flatnonzero(ll <= sl)
                tg = np.flatnonzero(hh >= tp + L.TICK)
            else:
                st = np.flatnonzero(hh >= sl)
                tg = np.flatnonzero(ll <= tp - L.TICK)
            if kin == "M":
                tg = tg[tg > 0]                  # dolum mumunda hedef sayılmaz (sıra bilinmez)
            si = st[0] if len(st) else 10 ** 9
            ti = tg[0] if len(tg) else 10 ** 9
            if si <= ti and si < 10 ** 9:
                b = fb + int(si)
                if b == fb:
                    p1 = sl                      # giriş mumu: açılış girişten önce
                else:                            # açılış stopun ötesindeyse (boşluk) açılıştan çık
                    p1 = min(sl, o[b]) if d == 1 else max(sl, o[b])
                x, kout = b, "S"
            elif ti < 10 ** 9:
                x, p1, kout = fb + int(ti), tp, "M"
        if d == 1:
            mae = max(0.0, (p0 - l[fb:x + 1].min()) / p0)
        else:
            mae = max(0.0, (h[fb:x + 1].max() - p0) / p0)
        trades.append(L.trade(int(t[fb]), int(t[x]) + MIN, d, float(p0), float(p1), kin, kout, float(mae)))
        free_from = x + 1
        j += 1
    return trades


# --------------------------------------------------------------------------- #
def main():
    t_start = time.time()
    D = L.load_1m()
    fund = L.Funding(L.load_funding())
    print(f"{len(D['t'])} adet 1m mum yüklendi")
    yslices = L.year_slices(D["t"])
    bars = {1: D, 5: L.resample(D, 5)}

    # Izgara: (tf, n) 4 x k 3 x filtre 2 = 24 sinyal seti; x 5 (giriş, çıkış) = 120 varyant
    tfn = [(1, 1), (1, 5), (5, 1), (5, 6)]
    ks = [2.0, 3.0, 5.0]
    filts = ["yok", "vf"]
    exits = [("T", 15, False), ("T", 60, False), ("T", 240, False), ("M", 60, False), ("T", 60, True)]

    rows = []
    for (tf, n), k, filt in itertools.product(tfn, ks, filts):
        B = bars[tf]
        idx, dirs, moves, sigs = signals(B, tf, n, k, filt)
        close_t = B["t"][idx] + tf * MIN                 # sinyal mumunun kapanış zamanı
        ent_idx = np.searchsorted(D["t"], close_t)       # sonraki ilk 1m mum
        keep = ent_idx < len(D["t"])
        ent_idx, dirs, moves, sigs = ent_idx[keep], dirs[keep], moves[keep], sigs[keep]
        for entry, hold, sltp in exits:
            name = f"{tf}m n{n} k{k:g} {filt} {entry} H{hold}" + (" SL/TP" if sltp else "")
            per_year = [simulate(D, ent_idx, dirs, moves, sigs, a, b, entry, hold, sltp) for a, b in yslices]
            R = L.report_rows(name, per_year, fund)
            R["y1_per_day"] = R["years"][0]["per_day"]
            R["maxmae"] = max((tr[7] for tt in per_year for tr in tt), default=0.0) * 100
            rows.append(R)
        print(f"  {tf}m n{n} k{k:g} {filt}: {len(idx)} sinyal  ({time.time() - t_start:.0f} sn)")

    nvar = len(rows)
    passed = [R for R in rows if L.passes(R)]
    by_y1 = sorted(rows, key=lambda R: R["years"][0]["sum_pct"], reverse=True)
    best = by_y1[0]
    hf = [R for R in by_y1 if R["y1_per_day"] >= 10]
    best_hf = hf[0] if hf else None
    hf_all = sorted([R for R in rows if R["per_day"] >= 10], key=lambda R: R["oos_sum"], reverse=True)

    out = []
    out.append("# H1 — Aşırı hareket / tasfiye vekili fade backtesti (BTCUSDT perp)\n")
    out.append("Dönemler: " + "; ".join(y[0] for y in L.YEARS) + ". Y1 = seçim, Y2-Y4 = örneklem dışı.")
    out.append(f"Maliyet/bacak: T {L.LEG['T']*1e4:.0f} bp, S {L.LEG['S']*1e4:.0f} bp, M {L.LEG['M']*1e4:.0f} bp + gerçek fonlama.")
    out.append(f"Denenen varyant sayısı: **{nvar}**. Çıtayı geçen (passes): **{len(passed)}**.\n")
    out.append("## Y1'e göre seçilen varyant (walk-forward)\n")
    out.append(L.md_table([best]))
    out.append(f"\nMaks. MAE: {best['maxmae']:.2f} %; Y1..Y4 işlem sayısı: " +
               ", ".join(str(c["n"]) for c in best["years"]))
    out.append("\n## Y1'de >=10 işlem/gün olanlar arasında Y1'e göre en iyi\n")
    if best_hf:
        out.append(L.md_table([best_hf]))
        out.append(f"\nMaks. MAE: {best_hf['maxmae']:.2f} %; Y1..Y4 işlem sayısı: " +
                   ", ".join(str(c["n"]) for c in best_hf["years"]))
    else:
        out.append("Y1'de >=10 işlem/gün yapan varyant yok.")
    out.append(f"\n## Ortalama >=10 işlem/gün olan varyantlar ({len(hf_all)} adet), OOS'a göre ilk 10 (bilgi; seçim değil)\n")
    out.append(L.md_table(hf_all[:10]) if hf_all else "Yok.")
    if passed:
        out.append("\n## Çıtayı geçenler\n")
        out.append(L.md_table(passed))
    out.append("\n## Y1 net %'ye göre ilk 20\n")
    out.append(L.md_table(by_y1[:20]))
    out.append(f"\nY1'de pozitif: {sum(R['years'][0]['sum_pct'] > 0 for R in rows)}/{nvar}; "
               f"4 yılın hepsinde pozitif: {sum(R['ok_years'] == 4 for R in rows)}/{nvar}; "
               f"OOS pozitif: {sum(R['oos_sum'] > 0 for R in rows)}/{nvar}.")
    out.append("\n## Tüm varyantlar\n")
    out.append(L.md_table(rows))
    out.append("\nBilgi amaçlıdır, yatırım tavsiyesi değildir.")
    md = "\n".join(out)
    print(md)
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text(md, encoding="utf-8")
    print(f"\nYazıldı: {OUT_MD}  ({time.time() - t_start:.0f} sn)")


if __name__ == "__main__":
    main()
