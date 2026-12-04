#!/usr/bin/env python3
"""
btc_hf_maker.py — H2: sadece-maker kısa vadeli ortalamaya dönüş (pasif likidite sağlama).

Fikir: yön tahmini değil; sabırsız taker'lara "gerilmiş" fiyatlarda likidite verip
spread/komisyon asimetrisini kazanmak.

Kural (1m mumlar, nedensel):
  - Çapa A = son N kapanmış 1m mumun hacim ağırlıklı ortalama fiyatı (rolling VWAP, bar <= i-1).
  - sigma = son 60 kapanmış 1m mumun log getiri std'si (bar <= i-1).
  - Pozisyon yokken bar i için: limit AL  = A*(1 - x*sigma), limit SAT = A*(1 + x*sigma).
    Emir bar i-1 kapanışında konur; kapanış seviyenin yanlış tarafındaysa emir "post-only"
    olamaz -> o bar emir yok. Dolum: bar i fiyatı seviyeyi EN AZ 1 TICK GEÇERSE (değmek yetmez).
    Aynı mumda iki taraf birden dolarsa işlem yok (belirsiz).
  - Çıkış: hedef = girişteki çapa A, maker limit (yine 1 tick geçme kuralı), giriş mumundan
    sonraki mumdan itibaren. Giriş mumu kapanışı hedefi zaten geçtiyse limit kapanışın 1 tick
    ötesine konur (post-only).
  - Zaman aşımı: T dakika içinde dolmazsa bar i+T kapanışında taker çıkış.
  - Stop (isteğe bağlı): girişten x*sigma daha öteye stop-market ('S'). Giriş mumunda da
    kontrol edilir (fiyat seviyeyi geçtikten sonra dip/tepe oluşur). Aynı mumda stop + hedef =
    önce stop. Boşlukla açılışta stop fiyatı = açılış.
  - Trend filtresi (isteğe bağlı): son 60 mumun verim oranı ER = |c[i-1]-c[i-61]| / sum|dc| < 0.3.
  - Tek pozisyon. MAE izlenir. Yıl sonunda açık pozisyon son kapanıştan (taker) kapatılır.

Başarısız Bollinger v2'den (btc_bb2_backtest.py) farkı:
  - v2 sürekli piyasadaydı (bant değince ters pozisyona dönüyordu), çıkış = karşı bant.
    Burada çıkış = çapa (ortalama), kısa zaman aşımı var, pozisyon yokken piyasa dışında.
  - v2 limit dolumu "değince dolar" kabul ediyordu; burada 1 tick GEÇME şartı + 1 bp ters seçilim.
  - v2 her iki bacakta maker değildi (çıkış/stop taker); burada giriş ve hedef çıkışı maker.
  - Seviyeler kapanış std'si (Bollinger) değil, 1m getiri oynaklığıyla ölçekli, çapa VWAP.
  - İsteğe bağlı rejim filtresi (düşük trend verimi).

Maliyet senaryoları:
  (a) BTCUSDT: btc_hf_lib.LEG (maker 2+1 bp, taker 5+1 bp, stop 5+3 bp)  <- ANA KARAR
  (b) BTCUSDC benzeri: maker 0 + 1 bp ters seçilim, taker 4+1 bp, stop 4+3 bp (duyarlılık;
      USDC defteri daha ince -> ters seçilim muhtemelen daha kötü; fonlama için BTCUSDT
      oranları vekil kullanılır).

Walk-forward: varyant SADECE Y1'e göre seçilir; Y2-Y4 dokunulmadan raporlanır.
Bilgi amaçlıdır, yatırım tavsiyesi değildir.

Çalıştırma: python btc_hf_maker.py
"""
import itertools
import time
from pathlib import Path

import numpy as np

import btc_hf_lib as L

OUT = Path(r"C:\Users\USER\AppData\Local\Temp\claude\s\248690888387\scratchpad\H2_results.md")
SIG_W = 60
ER_W = 60
ER_MAX = 0.3

GRID = dict(x=[1.5, 3.0, 5.0, 8.0], N=[15, 60, 240], T=[5, 15, 60], stop=[False, True], filt=[False, True])

SCEN_B = {"T": 0.0004 + L.SLIP, "S": 0.0004 + L.SLIP_STOP, "M": 0.0 + L.ADV_SEL}


def roll_sum(a, w):
    """s[i] = a[i-w+1..i] toplamı (i < w-1 için nan)."""
    cs = np.r_[0.0, np.cumsum(a)]
    s = np.full(len(a), np.nan)
    s[w - 1:] = cs[w:] - cs[:-w]
    return s


def lag1(a):
    return np.r_[np.nan, a[:-1]]


def indicators(D):
    h, l, c, v = D["h"], D["l"], D["c"], D["v"]
    r = np.r_[0.0, np.diff(np.log(c))]
    m1, m2 = roll_sum(r, SIG_W) / SIG_W, roll_sum(r * r, SIG_W) / SIG_W
    sig = np.sqrt(np.maximum(m2 - m1 * m1, 0.0))
    dc = np.r_[0.0, np.abs(np.diff(c))]
    er = np.full(len(c), np.nan)
    er[ER_W:] = np.abs(c[ER_W:] - c[:-ER_W])
    er = er / np.maximum(roll_sum(dc, ER_W), 1e-9)
    tp = (h + l + c) / 3
    anchors = {}
    for N in GRID["N"]:
        vv = roll_sum(v, N)
        anchors[N] = lag1(roll_sum(tp * v, N) / np.where(vv > 0, vv, np.nan))
    # bar i için kullanılacak değerler (<= i-1)
    return anchors, lag1(sig), lag1(er)


def simulate(D, A, S, ER, x, T, stop, filt, a, b):
    """[a, b) aralığında işlemler. Dönüş: btc_hf_lib.trade kayıtları listesi."""
    o, h, l, c, t = D["o"], D["h"], D["l"], D["c"], D["t"]
    cp = lag1(c)
    Lb, Ls = A * (1 - x * S), A * (1 + x * S)
    ok = np.isfinite(Lb) & np.isfinite(S)
    if filt:
        ok &= ER < ER_MAX
    fl = ok & (cp > Lb + L.TICK) & (l <= Lb - L.TICK)
    fs = ok & (cp < Ls - L.TICK) & (h >= Ls + L.TICK)
    cand = np.flatnonzero((fl ^ fs)[a:b]) + a
    trades = []
    k, i = 0, a
    while True:
        k = np.searchsorted(cand, i, side="left")
        if k >= len(cand):
            break
        i = int(cand[k])
        d = 1 if fl[i] else -1
        pin = Lb[i] if d == 1 else Ls[i]
        tgt = A[i]
        dist = x * S[i]
        sp = pin * (1 - d * dist) if stop else None
        # giriş mumu: stop kontrolü
        if stop and ((d == 1 and l[i] <= sp) or (d == -1 and h[i] >= sp)):
            mae = (pin - l[i]) / pin if d == 1 else (h[i] - pin) / pin
            trades.append(L.trade(t[i], t[i] + L.MIN, d, pin, sp, "M", "S", mae))
            i += 1
            continue
        tgt = max(tgt, c[i] + L.TICK) if d == 1 else min(tgt, c[i] - L.TICK)
        j0, j1 = i + 1, min(i + T, b - 1)
        if j0 > j1:   # yıl sonu
            pout, kout, je = c[i], "T", i
            mae = (pin - l[i]) / pin if d == 1 else (h[i] - pin) / pin
            trades.append(L.trade(t[i], t[je] + L.MIN, d, pin, pout, "M", kout, max(mae, 0)))
            i = je + 1
            continue
        hh, ll = h[j0:j1 + 1], l[j0:j1 + 1]
        if d == 1:
            hit_t = hh >= tgt + L.TICK
            hit_s = ll <= sp if stop else np.zeros(len(hh), bool)
        else:
            hit_t = ll <= tgt - L.TICK
            hit_s = hh >= sp if stop else np.zeros(len(hh), bool)
        ev = hit_t | hit_s
        if ev.any():
            m = int(np.argmax(ev))
            je = j0 + m
            if hit_s[m]:
                pout = min(o[je], sp) if d == 1 else max(o[je], sp)
                kout = "S"
            else:
                pout, kout = tgt, "M"
        else:
            je = j1
            pout, kout = c[je], "T"
        if d == 1:
            mae = (pin - min(l[i], l[j0:je + 1].min())) / pin
        else:
            mae = (max(h[i], h[j0:je + 1].max()) - pin) / pin
        trades.append(L.trade(t[i], t[je] + L.MIN, d, pin, pout, "M", kout, max(mae, 0.0)))
        i = je + 1
    return trades


def evaluate(name, per_year, fund, leg):
    saved = dict(L.LEG)
    L.LEG.update(leg)
    try:
        return L.report_rows(name, per_year, fund)
    finally:
        L.LEG.clear()
        L.LEG.update(saved)


def main():
    t_start = time.time()
    D = L.load_1m()
    F = L.load_funding()
    fund = L.Funding(F)
    anchors, S, ER = indicators(D)
    ys = L.year_slices(D["t"])
    keys = list(itertools.product(*GRID.values()))
    print(f"{len(D['t'])} mum, {len(keys)} varyant")
    res = {"a": [], "b": []}
    for n, (x, N, T, stop, filt) in enumerate(keys, 1):
        name = f"x{x} N{N} T{T} {'stop' if stop else 'stopsuz'} {'ER<0.3' if filt else 'filtresiz'}"
        per_year = [simulate(D, anchors[N], S, ER, x, T, stop, filt, a, b) for a, b in ys]
        res["a"].append(evaluate(name, per_year, fund, dict(L.LEG)))
        res["b"].append(evaluate(name, per_year, fund, SCEN_B))
        Ra = res["a"][-1]
        print(f"[{n}/{len(keys)}] {name}: {Ra['per_day']:.1f}/gün, Y1 {Ra['years'][0]['sum_pct']:.1f}%, "
              f"OOS {Ra['oos_sum']:.1f}%, PF {Ra['pf']:.2f}  ({time.time() - t_start:.0f}s)", flush=True)

    md = ["# H2 — Sadece-maker kısa vadeli ortalamaya dönüş (pasif likidite) — BTCUSDT 1m", "",
          __doc__.split("Çalıştırma:")[0].strip().replace("\n", "  \n"), "",
          f"Denenen varyant sayısı: **{len(keys)}** (x × N × T × stop × filtre = "
          + " × ".join(str(len(v)) for v in GRID.values()) + "), her biri 2 maliyet senaryosunda.", ""]
    labels = {"a": "(a) BTCUSDT — maker 3 bp, taker 6 bp, stop 8 bp (ANA KARAR)",
              "b": "(b) BTCUSDC benzeri — maker 1 bp (0 + 1 ters seçilim), taker 5 bp, stop 7 bp (DUYARLILIK)"}
    for sc in ("a", "b"):
        R = res[sc]
        y1 = lambda r: r["years"][0]["sum_pct"]
        sel = max(R, key=y1)
        hf = [r for r in R if r["years"][0]["per_day"] >= 10]
        sel10 = max(hf, key=y1) if hf else None
        npass = sum(L.passes(r) for r in R)
        md += [f"## {labels[sc]}", "",
               f"- passes() geçen varyant: **{npass} / {len(R)}**",
               f"- Y1>0 olan varyant: {sum(y1(r) > 0 for r in R)}; 4 yılın hepsi >0: "
               f"{sum(r['ok_years'] == 4 for r in R)}; OOS>0: {sum(r['oos_sum'] > 0 for r in R)}", "",
               "### Y1'e göre seçilen varyant (walk-forward; Y2-Y4 örneklem dışı)", "",
               L.md_table([sel]), "",
               "### Y1'e göre seçilen ≥10 işlem/gün (Y1'de) varyant", "",
               L.md_table([sel10]) if sel10 else "_Y1'de ≥10/gün işlem yapan varyant yok._", "",
               "### Y1 net %'ye göre ilk 10", "",
               L.md_table(sorted(R, key=y1, reverse=True)[:10]), "",
               "### Bilgi: tüm dönem PF'ye göre ilk 5 (seçim için KULLANILMAZ — örneklem dışını görür)", "",
               L.md_table(sorted(R, key=lambda r: r["pf"], reverse=True)[:5]), ""]
    md += ["## Uyarılar", "",
           "- 1m mumla dolum modeli iyimser: mum içi sıra bilinmez; kuyruk önceliği yok (seviyeyi 1 tick "
           "geçmek bizim emrimizin dolduğunu garanti etmez ama dolduysa da genelde ters seçilimlidir). "
           "Albers vd. (2025) canlı ölçümde perakende pasif kotasyonun dolum başına ~-0.5..-1 bp kaybettiğini "
           "buldu; burada maker bacağı başına yalnız 1 bp ceza var.",
           "- Hedef dolumu, girişten sonraki mumdan itibaren aranır; giriş mumu içinde hem dolum hem hedef "
           "olmuşsa bu sayılmaz (temkinli), ama stop giriş mumunda sayılır.",
           "- Senaryo (b) için fonlama BTCUSDT oranlarıyla yaklaşıklanır; USDC defteri daha ince.",
           "- Bilgi amaçlıdır, yatırım tavsiyesi değildir.", ""]
    text = "\n".join(md)
    print(text)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print(f"\nYazıldı: {OUT}  ({time.time() - t_start:.0f}s)")


if __name__ == "__main__":
    main()
