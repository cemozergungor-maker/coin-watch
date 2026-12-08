#!/usr/bin/env python3
"""
btc_pattern_target_backtest.py — Grafik formasyonunu kendi klasik hedefiyle işlemek kazandırır mı? 10 coin, 15m.

Önceki testte (docs/FORMASYON_TESTI.md) formasyonlar ATR'ye bağlı stop/hedef ve Supertrend çıkışıyla işlendi.
Burada her formasyon kitaptaki gibi işlenir (sonuç görülmeden sabit):
  Giriş:  kırılım mumunun (kapanış seviyeyi ilk kez geçti) bir sonraki 15m açılışı
  Hedef:  ölçülü hareket — kırılım seviyesi ± formasyon yüksekliği
          (ikili/üçlü dip-tepe ve OBO/TOBO: boyun − dip/baş; üçgen/takoz/dikdörtgen: en geniş yer;
           bayrak/flama: direk boyu; fincan kulp: fincan derinliği)
  Stop:   formasyonun geçersiz olduğu seviye (dip/tepe, sağ omuz, karşı taraftaki son pivot, düzeltmenin ucu);
          stop mesafesi en az 0.5 ATR
  Çıkış:  stop (aynı mumda ikisi birden → önce stop), hedef veya 96 mum (24 saat) sonunda kapanış
  Giriş anında fiyat hedefi veya stopu çoktan geçmişse işlem yok.
Varyantlar: T0 filtresiz, T1 1h Supertrend formasyon yönünde.
Maliyet %0.14/işlem. Eğitim 2020–2023, test 2024–2026. Her olay bağımsız işlenir (formasyon başına istatistik).
Çıta: formasyon "çalışıyor" = eğitimde ort. R > 0 VE testte ≥100 işlem, ort. R > 0, t ≥ 2.
Ayrıca coin başına tek pozisyon kuralıyla (önceki kapanmadan yenisi yok) 10 coin toplamı.

Kullanım: python btc_pattern_target_backtest.py   Çıktı: ekrana ve docs/FORMASYON_HEDEF_TESTI.md
Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import time
from datetime import datetime, timezone

import numpy as np

import btc_ind15 as bi
import btc_multi15_backtest as mb
import btc_patterns as bp
import btc_patterns_backtest as pb
import btc_strategy_gen_slow as gs

REPORT = gs.BASE_DIR / "docs" / "FORMASYON_HEDEF_TESTI.md"
COST, MAX_HOLD, MIN_STOP_ATR = 0.14, 96, 0.5


def trades(D, A, tr1, events, use_trend):
    """Her olay için (giriş_i, çıkış_i, isim, yön, R, hedefe ulaştı mı)."""
    o, h, l, c = D["o"], D["h"], D["l"], D["c"]
    N, out = len(c), []
    for e in events:
        i, d = e["i"], e["dir"]
        if i < bi.WARMUP or i + 1 >= N or (use_trend and tr1[i] != d):
            continue
        E = o[i + 1]
        tgt, stp = e["target"], e["stop"]
        if (tgt - E) * d <= 0 or (E - stp) * d <= 0:
            continue
        dist = max(abs(E - stp), MIN_STOP_ATR * A["atr"][i])
        stp = E - d * dist
        px, why, k = None, None, i + 1
        for k in range(i + 1, min(i + 1 + MAX_HOLD, N)):
            adv, fav = (l[k], h[k]) if d == 1 else (h[k], l[k])
            if (adv - stp) * d <= 0:
                px, why = (min(stp, o[k]) if d == 1 else max(stp, o[k])), "stop"
                break
            if (fav - tgt) * d >= 0:
                px, why = (max(tgt, o[k]) if d == 1 else min(tgt, o[k])), "hedef"
                break
        if px is None:
            px, why = c[k], "süre"
        r = (px - E) * d / dist - COST / 100 * E / dist
        out.append((i, k, e["name"], d, r, why, (tgt - E) * d / dist))
    return out


def summ(R):
    R = np.asarray(R, float)
    if len(R) < 2:
        return dict(n=len(R), mean=float(R.mean()) if len(R) else 0.0, t=0.0, sum=float(R.sum()))
    return dict(n=len(R), mean=float(R.mean()), t=float(R.mean() / R.std(ddof=1) * np.sqrt(len(R))), sum=float(R.sum()))


def main():
    t0 = time.time()
    names = [n for n, _ in bp.CHART_PATTERNS]
    pool = {(v, part, n): [] for v in ("T0", "T1") for part in ("tr", "te") for n in names}
    hits = {(v, part, n): [] for v in ("T0", "T1") for part in ("tr", "te") for n in names}
    rr_t = {(v, n): [] for v in ("T0", "T1") for n in names}
    port = {}
    for sym in pb.COINS:
        D = mb.load(sym)
        A, _ = bi.indicators(D["t"], D["o"], D["h"], D["l"], D["c"], D["v"], D["tb"], patterns=False)
        ev = []
        bp.chart(D["h"], D["l"], D["c"], A["atr"], events=ev)
        tr1 = mb.trend_1h(D)
        TE = int(np.searchsorted(D["t"], gs.TEST_FROM))
        S = int(np.searchsorted(D["t"], gs.START))
        for v, use in (("T0", False), ("T1", True)):
            T = trades(D, A, tr1, ev, use)
            for (i, k, n, d, r, why, rt) in T:
                if i < S:
                    continue
                part = "te" if i >= TE else "tr"
                pool[v, part, n].append(r)
                hits[v, part, n].append(why == "hedef")
                if part == "te":
                    rr_t[v, n].append(rt)
            # coin başına tek pozisyon (sıralı)
            for part, lo, hi in (("tr", S, TE), ("te", TE, len(D["t"]))):
                free, R = -1, []
                for (i, k, n, d, r, why, rt) in sorted(T):
                    if lo <= i < hi and i >= free:
                        R.append(r)
                        free = k + 1
                port[v, sym, part] = summ(R)
        print(f"{sym}: {len(ev)} formasyon olayı; T0 test tek-pozisyon {port['T0', sym, 'te']['sum']:+.0f}R / "
              f"{port['T0', sym, 'te']['n']} işlem ({time.time()-t0:.0f} sn)", flush=True)

    ok = lambda a, b: a["mean"] > 0 and b["n"] >= 100 and b["mean"] > 0 and b["t"] >= 2
    L = [f"# Formasyon + klasik hedef testi — 10 coin, 15m — {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n",
         "- Giriş kırılımdan sonraki mum açılışı; **hedef = ölçülü hareket** (kırılım ± formasyon yüksekliği); "
         "stop = formasyonun geçersiz olduğu seviye (≥0.5 ATR); en fazla 24 saat. Aynı mumda stop+hedef → stop.",
         "- Maliyet %0.14/işlem. Eğitim 2020–2023, test 2024–2026. Kurallar sonuç görülmeden sabitlendi.",
         "- Çıta: eğitimde ort. R > 0 ve testte ≥100 işlem, ort. R > 0, t ≥ 2.\n"]
    good = {}
    for v, desc in (("T0", "filtresiz"), ("T1", "1h Supertrend formasyon yönünde")):
        L += [f"## {v} — {desc} (10 coin birleşik, her olay ayrı)\n",
              "| Formasyon | Eğitim işlem | Eğitim ort. R | **Test işlem** | **Test ort. R** | Test t | Hedefe ulaşma (test) | Hedef/Risk (medyan) |",
              "|---|---:|---:|---:|---:|---:|---:|---:|"]
        rows = []
        for n in names:
            a, b = summ(pool[v, "tr", n]), summ(pool[v, "te", n])
            hr = np.mean(hits[v, "te", n]) * 100 if hits[v, "te", n] else 0
            rt = np.median(rr_t[v, n]) if rr_t[v, n] else 0
            rows.append((b["mean"], f"| {n} | {a['n']} | {a['mean']:+.3f} | {b['n']} | **{b['mean']:+.3f}** | {b['t']:+.1f} | "
                                    f"%{hr:.0f} | {rt:.1f} |", ok(a, b), n))
        L += [r[1] for r in sorted(rows, key=lambda x: -x[0])]
        good[v] = [r[3] for r in rows if r[2]]
        allte = summ([x for n in names for x in pool[v, "te", n]])
        alltr = summ([x for n in names for x in pool[v, "tr", n]])
        L.append(f"\nTüm formasyonlar: eğitim {alltr['n']} işlem ort. {alltr['mean']:+.3f}R; test {allte['n']} işlem "
                 f"ort. **{allte['mean']:+.3f}R** (t {allte['t']:+.1f}). Çıtayı geçen: **{', '.join(good[v]) or 'yok'}**\n")
        L += [f"Coin başına tek pozisyon — test toplam R: " + ", ".join(
            f"{s[:-4]} {port[v, s, 'te']['sum']:+.0f} ({port[v, s, 'te']['n']})" for s in pb.COINS)
            + f" → toplam **{sum(port[v, s, 'te']['sum'] for s in pb.COINS):+.0f}R**, pozitif coin "
            f"{sum(port[v, s, 'te']['sum'] > 0 for s in pb.COINS)}/10.\n"]
    L += ["## Karar\n",
          f"- T0 çıtayı geçen formasyon: {', '.join(good['T0']) or 'yok'}",
          f"- T1 çıtayı geçen formasyon: {', '.join(good['T1']) or 'yok'}",
          "\n> Bilgi amaçlıdır, yatırım tavsiyesi değildir."]
    text = "\n".join(L)
    REPORT.write_text(text, encoding="utf-8")
    print(text)
    print(f"\nsüre {time.time()-t0:.0f} sn")


if __name__ == "__main__":
    main()
