# Alfa Trade Club SMC kuralları backtesti — 2026-12-13

Kurallar, ızgara ve çıta: `btc_smc_backtest.py` başındaki açıklama (sonuç görülmeden yazıldı); kaynak `docs/ALFA_PRICE_ACTION_OZETI.md`. 10 coin, vadeli, 1h ve 4h, hedef 2R, maliyet %0.14/işlem. Eğitim 2020–2023, test 2024–2026. R = stop mesafesi.

## Karar (her kuralda eğitimde en iyi ayar)

| Kural | Seçilen ayar | Eğitim R | Test işlem | Test brüt R | **Test net R** | Ort. R | t | İsabet % | Testte + coin | Sonuç |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Order block | 4h teyit filtresiz | -41 | 626 | +22 | **-14** | -0.022 | -0.4 | 39 | 4/10 | geçmedi |
| OB + FVG (dragon fruit) | 4h teyit EMA200 | -12 | 160 | +26 | **+16** | +0.102 | +0.9 | 41 | 5/10 | geçmedi |
| Breaker block | 4h teyit EMA200 | +28 | 159 | +7 | **-3** | -0.016 | -0.2 | 39 | 3/10 | geçmedi |
| Mitigation block | 4h teyit filtresiz | -28 | 471 | +1 | **-26** | -0.055 | -0.9 | 37 | 5/10 | geçmedi |
| Quasimodo (QML) | 4h teyit filtresiz | -41 | 212 | +24 | **+13** | +0.063 | +0.8 | 46 | 8/10 | geçmedi |
| Fair value gap | 4h teyit filtresiz | -11 | 437 | +33 | **+13** | +0.030 | +0.5 | 41 | 5/10 | geçmedi |

Testte çıtayı geçen ayar (seçimden bağımsız, bilgi): 0 / 48. Testte net pozitif: 6 / 48. Testte brüt pozitif: 16 / 48.

## Tüm ayarlar

| Kural | Ayar | Eğitim n | Eğitim R | Test n | Test brüt R | Test net R | Ort. R | t | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Order block | 4h teyit filtresiz • | 835 | -41 | 626 | +22 | -14 | -0.022 | -0.4 | -6 | -14 | -15 | -6 | +31 | -28 | -16 |
| Order block | 4h teyit EMA200 | 531 | -58 | 400 | +28 | +4 | +0.010 | +0.2 | -17 | -5 | -27 | -9 | +20 | -19 | +3 |
| Order block | 4h limit EMA200 | 880 | -110 | 693 | -17 | -74 | -0.107 | -2.1 | -9 | -26 | -43 | -32 | -20 | -47 | -8 |
| Order block | 4h limit filtresiz | 1449 | -178 | 1145 | -22 | -112 | -0.097 | -2.4 | -20 | -65 | -58 | -35 | +8 | -74 | -45 |
| Order block | 1h teyit EMA200 | 2079 | -187 | 1473 | -69 | -261 | -0.177 | -5.1 | -51 | -15 | -19 | -103 | -75 | -126 | -60 |
| Order block | 1h teyit filtresiz | 3221 | -378 | 2385 | -194 | -494 | -0.207 | -7.7 | -82 | -96 | -33 | -167 | -206 | -166 | -121 |
| Order block | 1h limit EMA200 | 3631 | -451 | 2686 | -108 | -596 | -0.222 | -8.3 | -80 | -116 | -57 | -198 | -140 | -253 | -203 |
| Order block | 1h limit filtresiz | 5620 | -744 | 4241 | -229 | -968 | -0.228 | -10.8 | -117 | -195 | -113 | -319 | -309 | -304 | -355 |
| OB + FVG (dragon fruit) | 4h teyit EMA200 • | 192 | -12 | 160 | +26 | +16 | +0.102 | +0.9 | -6 | -6 | -2 | +2 | +15 | -6 | +8 |
| OB + FVG (dragon fruit) | 4h teyit filtresiz | 335 | -19 | 250 | +24 | +10 | +0.039 | +0.4 | -6 | -22 | +10 | -1 | +11 | -3 | +1 |
| OB + FVG (dragon fruit) | 4h limit EMA200 | 333 | -42 | 275 | -9 | -32 | -0.116 | -1.4 | +1 | -22 | -13 | -7 | +1 | -24 | -10 |
| OB + FVG (dragon fruit) | 4h limit filtresiz | 577 | -79 | 486 | -5 | -44 | -0.091 | -1.5 | +0 | -44 | -15 | -19 | +14 | -20 | -38 |
| OB + FVG (dragon fruit) | 1h teyit EMA200 | 821 | -164 | 565 | -39 | -115 | -0.203 | -3.7 | -28 | -19 | -26 | -91 | -37 | -58 | -20 |
| OB + FVG (dragon fruit) | 1h limit EMA200 | 1384 | -232 | 1081 | -108 | -320 | -0.296 | -7.2 | -10 | -61 | -34 | -127 | -78 | -120 | -122 |
| OB + FVG (dragon fruit) | 1h teyit filtresiz | 1330 | -234 | 946 | -65 | -189 | -0.199 | -4.7 | -27 | -71 | +1 | -136 | -96 | -50 | -43 |
| OB + FVG (dragon fruit) | 1h limit filtresiz | 2255 | -419 | 1752 | -139 | -465 | -0.266 | -8.2 | -20 | -157 | -23 | -218 | -155 | -122 | -188 |
| Breaker block | 4h teyit EMA200 • | 197 | +28 | 159 | +7 | -3 | -0.016 | -0.2 | +4 | +21 | -1 | +4 | +1 | -11 | +7 |
| Breaker block | 4h teyit filtresiz | 372 | +24 | 295 | +15 | -2 | -0.006 | -0.1 | +8 | +1 | +16 | +1 | +26 | -25 | -3 |
| Breaker block | 4h limit EMA200 | 369 | +8 | 299 | +3 | -21 | -0.071 | -0.9 | +12 | +13 | -3 | -14 | +1 | -23 | +1 |
| Breaker block | 4h limit filtresiz | 701 | -32 | 560 | +22 | -24 | -0.042 | -0.7 | +18 | -16 | -1 | -33 | +27 | -42 | -9 |
| Breaker block | 1h teyit EMA200 | 854 | -37 | 661 | -1 | -90 | -0.136 | -2.5 | +5 | -5 | -18 | -19 | -46 | -43 | -1 |
| Breaker block | 1h teyit filtresiz | 1434 | -108 | 1146 | -67 | -218 | -0.190 | -4.8 | -12 | -5 | -22 | -69 | -85 | -102 | -31 |
| Breaker block | 1h limit EMA200 | 1551 | -161 | 1243 | -15 | -252 | -0.203 | -5.1 | -30 | -21 | -47 | -63 | -59 | -131 | -63 |
| Breaker block | 1h limit filtresiz | 2681 | -373 | 2192 | -58 | -462 | -0.211 | -7.0 | -83 | -33 | -77 | -179 | -123 | -199 | -140 |
| Mitigation block | 4h teyit filtresiz • | 583 | -28 | 471 | +1 | -26 | -0.055 | -0.9 | -1 | -6 | -8 | -13 | +3 | -11 | -18 |
| Mitigation block | 4h teyit EMA200 | 384 | -33 | 290 | +14 | -3 | -0.011 | -0.1 | -1 | -4 | -13 | -16 | +1 | -4 | -0 |
| Mitigation block | 4h limit EMA200 | 725 | -78 | 550 | +0 | -45 | -0.081 | -1.4 | -27 | +3 | -7 | -47 | -31 | -8 | -5 |
| Mitigation block | 4h limit filtresiz | 1131 | -122 | 887 | -25 | -94 | -0.106 | -2.3 | -30 | -6 | -25 | -60 | -27 | -13 | -55 |
| Mitigation block | 1h teyit EMA200 | 1561 | -215 | 1079 | -10 | -156 | -0.144 | -3.5 | -73 | +23 | -73 | -92 | +18 | -140 | -34 |
| Mitigation block | 1h teyit filtresiz | 2383 | -316 | 1705 | -10 | -238 | -0.139 | -4.2 | -94 | -23 | -78 | -120 | -11 | -159 | -67 |
| Mitigation block | 1h limit EMA200 | 2909 | -373 | 2070 | -26 | -402 | -0.194 | -6.3 | -115 | +9 | -101 | -166 | -59 | -247 | -97 |
| Mitigation block | 1h limit filtresiz | 4466 | -655 | 3266 | -51 | -634 | -0.194 | -7.9 | -150 | -66 | -174 | -265 | -140 | -311 | -183 |
| Quasimodo (QML) | 4h teyit filtresiz • | 279 | -41 | 212 | +24 | +13 | +0.063 | +0.8 | -11 | -21 | -15 | +6 | +7 | +14 | -8 |
| Quasimodo (QML) | 4h teyit EMA200 | 151 | -42 | 125 | +14 | +8 | +0.064 | +0.6 | -18 | -8 | -12 | -4 | +6 | +1 | +1 |
| Quasimodo (QML) | 4h limit EMA200 | 259 | -58 | 208 | -7 | -26 | -0.126 | -1.4 | -9 | -17 | -21 | -11 | +8 | -12 | -22 |
| Quasimodo (QML) | 1h teyit EMA200 | 668 | -93 | 488 | -2 | -68 | -0.139 | -2.3 | +2 | -48 | -41 | -6 | -21 | -30 | -17 |
| Quasimodo (QML) | 4h limit filtresiz | 480 | -102 | 377 | -29 | -64 | -0.169 | -2.6 | -9 | -55 | -27 | -12 | +6 | -22 | -47 |
| Quasimodo (QML) | 1h teyit filtresiz | 1063 | -146 | 810 | -14 | -120 | -0.148 | -3.2 | -5 | -60 | -63 | -17 | -65 | -9 | -46 |
| Quasimodo (QML) | 1h limit EMA200 | 1115 | -286 | 871 | -70 | -262 | -0.301 | -6.6 | -58 | -96 | -78 | -53 | -62 | -99 | -101 |
| Quasimodo (QML) | 1h limit filtresiz | 1865 | -470 | 1448 | -121 | -432 | -0.298 | -8.4 | -82 | -134 | -143 | -112 | -146 | -102 | -184 |
| Fair value gap | 4h teyit filtresiz • | 530 | -11 | 437 | +33 | +13 | +0.030 | +0.5 | +1 | -20 | +2 | +6 | +3 | +21 | -11 |
| Fair value gap | 4h teyit EMA200 | 330 | -24 | 287 | +13 | -0 | -0.000 | -0.0 | -1 | -2 | -15 | -6 | +1 | +3 | -4 |
| Fair value gap | 4h limit EMA200 | 562 | -32 | 447 | -2 | -29 | -0.064 | -1.0 | +22 | -9 | -27 | -19 | -2 | -6 | -20 |
| Fair value gap | 4h limit filtresiz | 931 | -55 | 721 | +22 | -19 | -0.027 | -0.5 | +27 | -57 | -14 | -11 | +25 | -1 | -43 |
| Fair value gap | 1h teyit EMA200 | 1386 | -108 | 971 | -52 | -150 | -0.154 | -3.7 | -17 | -6 | -24 | -61 | -51 | -71 | -28 |
| Fair value gap | 1h teyit filtresiz | 2103 | -249 | 1518 | -48 | -198 | -0.130 | -3.9 | -55 | -57 | -55 | -82 | -73 | -55 | -70 |
| Fair value gap | 1h limit EMA200 | 2316 | -289 | 1775 | -65 | -308 | -0.174 | -5.4 | -23 | -57 | -41 | -169 | -61 | -159 | -88 |
| Fair value gap | 1h limit filtresiz | 3556 | -509 | 2721 | -30 | -388 | -0.143 | -5.5 | -83 | -134 | -81 | -211 | -103 | -118 | -167 |

• kuralın eğitimde en iyi ayarı. Yıl sütunları net R.

> Bilgi amaçlıdır, yatırım tavsiyesi değildir.