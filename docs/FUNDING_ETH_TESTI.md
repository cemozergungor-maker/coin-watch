# Funding ipucunun ETH'de bağımsız testi — 2026-12-04 09:38 UTC

Kurallar BTC 2020–2023'te seçildi; ETH bu seçimde hiç kullanılmadı. Kurallar ve başarı ölçütü ETH verisi görülmeden `btc_funding_eth_test.py` başında yazıldı.

- ETH verisi: 2020-01-01 → 2026-12-03, 1 saatlik futures mum + gerçek funding. ETH al-tut bu dönemde %+1153.
- Maliyet: işlem başı 12 bp + funding. 'Taban' = aynı tutma süresiyle koşulsuz sürekli long; kural bundan iyi değilse kazancı sadece ETH'nin genel yükselişidir.

## 1. ETHUSDT (bağımsız test)

| Kural | Tanım | İşlem/yıl | Brüt / net (bp) | t | PF | Taban (sürekli long) net | 2020–23 / 2024–26 net toplam (bp) | Yıllar (bp toplam) |
|---|---|---:|---|---:|---:|---:|---|---|
| R1 (ana) | LONG eğer funding < %5, 12 saat tut | 41 | +10.6 / -0.3 | -0.0 | 1.00 | -4.7 | +901 / -994 | 2020: +781, 2021: +1491, 2022: -878, 2023: -493, 2024: -323, 2025: +1170, 2026: -1842 |
| R2 | LONG eğer funding_3ort < %5, 12 saat tut | 37 | +31.1 / +20.2 | +0.9 | 1.18 | -4.7 | +3872 / +1247 | 2020: -226, 2021: +2149, 2022: +1943, 2023: +5, 2024: -721, 2025: +241, 2026: +1727 |
| R3 | LONG eğer funding < %5, 24 saat tut | 28 | +29.5 / +19.0 | +0.6 | 1.12 | +3.6 | +1950 / +1725 | 2020: +1496, 2021: +1782, 2022: -1305, 2023: -23, 2024: -99, 2025: +1116, 2026: +708 |
| R4 | LONG eğer sma72_uzaklik < %20 VE oynaklik_orani < %90 VE funding < %10, 12 saat tut | 36 | +26.0 / +14.7 | +0.8 | 1.15 | -4.7 | +1835 / +1862 | 2020: +427, 2021: +804, 2022: -36, 2023: +641, 2024: +370, 2025: -575, 2026: +2066 |
| R5 | LONG eğer sma720_uzaklik < %95 VE hacim_z > %30 VE funding < %10, 24 saat tut | 63 | +22.2 / +10.6 | +0.5 | 1.07 | +3.6 | +1910 / +2737 | 2020: +2049, 2021: -141, 2022: -4423, 2023: +4425, 2024: +821, 2025: +227, 2026: +1688 |

## 2. BTCUSDT (karşılaştırma; 2020–2023 seçim verisiydi, bağımsız değil) — 2020-01-01 → 2026-12-03

| Kural | Tanım | İşlem/yıl | Brüt / net (bp) | t | PF | Taban (sürekli long) net | 2020–23 / 2024–26 net toplam (bp) | Yıllar (bp toplam) |
|---|---|---:|---|---:|---:|---:|---|---|
| R1 (ana) | LONG eğer funding < %5, 12 saat tut | 35 | +60.3 / +49.4 | +2.5 | 1.61 | -7.2 | +12303 / -435 | 2020: +3965, 2021: +3533, 2022: +4891, 2023: -87, 2024: +361, 2025: +208, 2026: -1003 |
| R2 | LONG eğer funding_3ort < %5, 12 saat tut | 32 | +73.9 / +63.0 | +2.9 | 1.82 | -7.2 | +12941 / +855 | 2020: +6188, 2021: +4068, 2022: +2374, 2023: +311, 2024: +679, 2025: -64, 2026: +240 |
| R3 | LONG eğer funding < %5, 24 saat tut | 24 | +75.8 / +65.5 | +1.9 | 1.56 | -1.6 | +10966 / -35 | 2020: +5028, 2021: +2207, 2022: +3089, 2023: +642, 2024: +718, 2025: +208, 2026: -961 |
| R4 | LONG eğer sma72_uzaklik < %20 VE oynaklik_orani < %90 VE funding < %10, 12 saat tut | 27 | +78.5 / +67.2 | +2.9 | 1.92 | -7.2 | +9408 / +2949 | 2020: +3412, 2021: +980, 2022: +4957, 2023: +61, 2024: +1618, 2025: +898, 2026: +434 |
| R5 | LONG eğer sma720_uzaklik < %95 VE hacim_z > %30 VE funding < %10, 24 saat tut | 58 | +58.9 / +47.4 | +2.7 | 1.50 | -1.6 | +15100 / +4036 | 2020: +5845, 2021: +4612, 2022: +1092, 2023: +3551, 2024: +1858, 2025: +1741, 2026: +437 |

## 3. Karar

Ölçüt: R1 ETH'de net > 0, t ≥ 2.0, tabandan iyi, iki yarıda da pozitif; ve 5 kuralın ≥3'ü net pozitif.

- R1: net -0.3 bp, t -0.0, taban -4.7 bp, yarılar +901 / -994 → geçmedi.
- Net pozitif kural sayısı (ETH): 4 / 5.

**İpucu ETH’de doğrulanmadı. Diğer kuralların ETH’de pozitif olması zayıf bir yön işareti olabilir, ama t < 1 ile şanstan ayırt edilemiyor; BTC’deki güçlü görünüm büyük ölçüde seçim yanlılığı.**

> Bilgi amaçlıdır, yatırım tavsiyesi değildir.