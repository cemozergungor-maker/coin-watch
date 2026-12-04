# Rastgele strateji üreticisi — yavaş vadeler (1h/4h/12h/1d) — 2026-12-04 09:33 UTC

- Veri: Binance futures BTCUSDT 1 saatlik mum + funding, 2020-01-01 → 2026-12-03 (60,696 mum). Eğitim 2020–2023 (4.0 yıl), test 2024-01 → (2.9 yıl).
- Özellikler (23): getiri_1s, getiri_4s, getiri_12s, getiri_24s, getiri_72s, getiri_168s, sma24_uzaklik, sma72_uzaklik, sma168_uzaklik, sma720_uzaklik, kanal24_konum, kanal168_konum, rsi14, rsi56, oynaklik24, oynaklik_orani, hacim_z, akis_1s, akis_24s, funding, funding_3ort, saat_utc, haftanin_gunu.
- Üretilen: 5000 (tohum 11), 4672 farklı kural; eğitimde ≥100 işlem açan aday: 3760.
- Maliyet: işlem başı 12 bp (2 × taker %0.05 + 1 bp kayma) + gerçek funding.
- BTC al-tut (test yılları): 2024: %+120, 2025: %-7, 2026: %-40.

## 1. Genel tablo

- Eğitimde net kârlı: **463 / 3760**; testte net kârlı: **225 / 3760**.
- Eğitimdeki brüt (komisyon öncesi) getiri testtekini ne kadar öngörüyor (sıra korelasyonu): **ρ = +0.55**.
- Eğitimde en iyi 20: ortalama net +49.5 bp → testte +2.5 bp/işlem.

| Tutma | Aday | Eğitimde kârlı | Testte kârlı | Test net ort. (bp) |
|---|---:|---:|---:|---:|
| 1 saat | 1007 | 6 | 11 | -12.3 |
| 4 saat | 1019 | 56 | 53 | -12.0 |
| 12 saat | 901 | 128 | 71 | -11.5 |
| 24 saat | 833 | 273 | 90 | -11.6 |

## 2. Eğitimde en iyi 20 (t-istatistiğine göre) → testte

| # | Kural | Eğitim işlem/yıl | Eğitim net (bp) / t | Test işlem/yıl | Test brüt / net (bp) | Test t | PF | Test yılları net (bp toplam) | Çıta |
|---:|---|---:|---|---:|---|---:|---:|---|---|
| 1 | LONG eğer getiri_72s < %80 VE akis_24s > %90, 12 saat tut | 81 | +45.9 / +3.6 | 74 | +2.1 / -10.5 | -1.1 | 0.82 | 2024: +720, 2025: -759, 2026: -2236 | hayır |
| 2 | LONG eğer akis_24s > %90, 12 saat tut | 106 | +38.6 / +2.9 | 89 | +4.0 / -8.6 | -1.0 | 0.86 | 2024: +519, 2025: -940, 2026: -1799 | hayır |
| 3 | LONG eğer funding_3ort < %5, 12 saat tut | 43 | +74.8 / +2.8 | 16 | +30.0 / +18.6 | +0.7 | 1.38 | 2024: +679, 2025: -64, 2026: +240 | hayır |
| 4 | LONG eğer funding < %5, 12 saat tut | 48 | +63.4 / +2.6 | 16 | +2.0 / -9.5 | -0.4 | 0.86 | 2024: +361, 2025: +208, 2026: -1003 | hayır |
| 5 | LONG eğer kanal168_konum > %20 VE funding < %70, 24 saat tut | 143 | +33.2 / +2.6 | 237 | +2.1 / -11.0 | -1.3 | 0.87 | 2024: +2007, 2025: -4369, 2026: -5252 | hayır |
| 6 | LONG eğer sma720_uzaklik > %30 VE oynaklik_orani > %30 VE akis_24s > %90, 24 saat tut | 38 | +68.1 / +2.5 | 41 | +21.4 / +8.1 | +0.5 | 1.13 | 2024: +1015, 2025: -707, 2026: +676 | hayır |
| 7 | LONG eğer kanal168_konum < %95 VE funding < %5, 12 saat tut | 48 | +58.7 / +2.4 | 15 | +9.9 / -1.5 | -0.1 | 0.98 | 2024: +482, 2025: +290, 2026: -839 | hayır |
| 8 | LONG eğer sma72_uzaklik < %20 VE oynaklik_orani < %90 VE funding < %10, 12 saat tut | 32 | +74.1 / +2.4 | 19 | +63.7 / +51.7 | +2.0 | 2.23 | 2024: +1618, 2025: +898, 2026: +434 | hayır |
| 9 | LONG eğer rsi56 > %95, 24 saat tut | 36 | +67.6 / +2.4 | 35 | +34.8 / +20.1 | +0.9 | 1.27 | 2024: +3046, 2025: -470, 2026: -531 | hayır |
| 10 | LONG eğer getiri_12s > %5 VE getiri_24s > %20 VE rsi56 > %95, 24 saat tut | 36 | +67.6 / +2.4 | 35 | +34.8 / +20.1 | +0.9 | 1.27 | 2024: +3046, 2025: -470, 2026: -531 | hayır |
| 11 | LONG eğer getiri_12s > %10 VE rsi56 > %95 VE saat_utc > %20, 24 saat tut | 34 | +67.9 / +2.3 | 32 | +36.8 / +21.9 | +0.9 | 1.28 | 2024: +3212, 2025: -549, 2026: -586 | hayır |
| 12 | LONG eğer sma720_uzaklik < %95 VE hacim_z > %30 VE funding < %10, 24 saat tut | 60 | +62.7 / +2.3 | 56 | +36.6 / +24.8 | +1.3 | 1.33 | 2024: +1858, 2025: +1741, 2026: +437 | hayır |
| 13 | LONG eğer rsi14 > %5 VE funding < %70, 24 saat tut | 170 | +27.6 / +2.3 | 276 | -1.2 / -14.3 | -1.7 | 0.85 | 2024: +1266, 2025: -3684, 2026: -9083 | hayır |
| 14 | LONG eğer oynaklik24 < %98 VE funding < %50, 24 saat tut | 168 | +25.1 / +2.2 | 278 | -0.3 / -13.4 | -1.6 | 0.85 | 2024: +1951, 2025: -4004, 2026: -8803 | hayır |
| 15 | LONG eğer getiri_1s < %10 VE funding < %20 VE funding_3ort < %70, 12 saat tut | 76 | +38.2 / +2.1 | 87 | +9.2 / -3.0 | -0.2 | 0.96 | 2024: +340, 2025: +809, 2026: -1913 | hayır |
| 16 | LONG eğer akis_24s > %90, 4 saat tut | 254 | +9.5 / +2.0 | 188 | +1.7 / -10.4 | -2.9 | 0.69 | 2024: -450, 2025: -1325, 2026: -3960 | hayır |
| 17 | LONG eğer akis_24s > %5 VE akis_24s > %90, 4 saat tut | 254 | +9.5 / +2.0 | 188 | +1.7 / -10.4 | -2.9 | 0.69 | 2024: -450, 2025: -1325, 2026: -3960 | hayır |
| 18 | LONG eğer funding < %5, 24 saat tut | 33 | +83.1 / +2.0 | 12 | +10.1 / -1.0 | -0.0 | 0.99 | 2024: +718, 2025: +208, 2026: -961 | hayır |
| 19 | LONG eğer getiri_12s > %95 VE rsi56 > %50 VE hacim_z < %70, 12 saat tut | 44 | +41.9 / +2.0 | 17 | -6.2 / -20.1 | -0.8 | 0.73 | 2024: -675, 2025: -177, 2026: -174 | hayır |
| 20 | LONG eğer kanal24_konum < %70 VE funding < %20, 24 saat tut | 101 | +31.7 / +2.0 | 140 | +11.9 / -0.7 | -0.1 | 0.99 | 2024: +646, 2025: +1484, 2026: -2397 | hayır |

## 3. Sonradan bakış: testte en yüksek t (≥30 işlem; gerçekte seçilemezdi)

| Kural | Eğitim sırası | Eğitim net (bp) / t | Test net (bp) / t | Test işlem/yıl |
|---|---:|---|---|---:|
| LONG eğer getiri_12s < %2, 24 saat tut | 413 / 3760 | +5.2 / +0.1 | +178.5 / +3.5 | 12 |
| LONG eğer getiri_24s < %2 VE sma24_uzaklik < %95, 4 saat tut | 97 / 3760 | +25.5 / +1.1 | +87.2 / +2.5 | 14 |
| LONG eğer getiri_1s < %5 VE oynaklik_orani < %30 VE akis_1s < %90, 24 saat tut | 568 / 3760 | -7.9 / -0.2 | +82.5 / +2.3 | 14 |
| LONG eğer kanal24_konum < %5 VE oynaklik24 > %50, 24 saat tut | 188 / 3760 | +15.6 / +0.6 | +48.1 / +2.1 | 54 |
| LONG eğer sma72_uzaklik < %20 VE oynaklik_orani < %90 VE funding < %10, 12 saat tut | 8 / 3760 | +74.1 / +2.4 | +51.7 / +2.0 | 19 |

## 4. Karar

Çıta (önceden sabit, testte): ≥30 işlem, net > 0, t ≥ 3.0, PF ≥ 1.2, her test yılı net pozitif.

**Eğitimde seçilen 20 stratejiden hiçbiri testte çıtayı geçmedi.**

> Bilgi amaçlıdır, yatırım tavsiyesi değildir.