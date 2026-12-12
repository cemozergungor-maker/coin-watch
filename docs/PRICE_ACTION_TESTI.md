# Price action kuralları — 2026-12-12

Kurallar, ızgara ve çıta: `btc_price_action_backtest.py` başındaki açıklama (sonuç görülmeden yazıldı). 10 coin, vadeli, 1h ve 4h, hedef 2R, maliyet %0.14/işlem. Eğitim 2020–2023, test 2024–2026. R = stop mesafesi.

## Karar (her kuralda eğitimde en iyi ayar)

| Kural | Seçilen ayar | Eğitim R | Test işlem | Test brüt R | **Test net R** | Ort. R | t | İsabet % | Sonuç |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| A Likidite avı | 4h EMA200 filtreli | -69 | 1158 | -53 | **-215** | -0.186 | -4.6 | 33 | geçmedi |
| B Kırılım + geri test | 4h EMA200 filtreli | -229 | 1266 | +110 | **-74** | -0.058 | -1.5 | 37 | geçmedi |
| C Destekte pin bar | 4h EMA200 filtreli | +11 | 129 | -11 | **-22** | -0.170 | -1.4 | 31 | geçmedi |
| D Yapı kırılımı (CHoCH) | 1h EMA200 filtreli | +161 | 3000 | +222 | **+41** | +0.014 | +0.6 | 43 | geçmedi |
| E İç mum kırılımı | 4h EMA200 filtreli | +48 | 1557 | +193 | **+94** | +0.061 | +1.8 | 41 | geçmedi |

Testte çıtayı geçen ayar (seçimden bağımsız, bilgi): 1 / 20. Testte brüt pozitif: 11 / 20.

## Tüm ayarlar

| Kural | Ayar | Eğitim n | Eğitim R | Test n | Test brüt R | Test net R | Ort. R | t | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A Likidite avı | 4h EMA200 filtreli • | 1466 | -69 | 1158 | -53 | -215 | -0.186 | -4.6 | -17 | -13 | -54 | +15 | -86 | -91 | -38 |
| A Likidite avı | 4h filtresiz | 3289 | -356 | 2630 | -288 | -668 | -0.254 | -9.6 | -45 | -76 | -84 | -152 | -220 | -221 | -227 |
| A Likidite avı | 1h EMA200 filtreli | 5839 | -1491 | 4397 | -257 | -1507 | -0.343 | -16.2 | -202 | -293 | -451 | -544 | -544 | -471 | -492 |
| A Likidite avı | 1h filtresiz | 13116 | -2845 | 10148 | -435 | -3220 | -0.317 | -22.7 | -445 | -508 | -864 | -1028 | -1121 | -1047 | -1052 |
| B Kırılım + geri test | 4h EMA200 filtreli • | 1609 | -229 | 1266 | +110 | -74 | -0.058 | -1.5 | -36 | -13 | -35 | -145 | -7 | -8 | -59 |
| B Kırılım + geri test | 4h filtresiz | 2344 | -395 | 1863 | +75 | -197 | -0.106 | -3.2 | -42 | -62 | -60 | -231 | -11 | -79 | -107 |
| B Kırılım + geri test | 1h EMA200 filtreli | 6777 | -1677 | 5387 | +156 | -1357 | -0.252 | -12.8 | -343 | -315 | -463 | -556 | -422 | -464 | -472 |
| B Kırılım + geri test | 1h filtresiz | 9763 | -2849 | 7633 | -34 | -2250 | -0.295 | -18.0 | -562 | -536 | -784 | -967 | -744 | -754 | -751 |
| C Destekte pin bar | 4h EMA200 filtreli • | 138 | +11 | 129 | -11 | -22 | -0.170 | -1.4 | +15 | +9 | -7 | -6 | -16 | -11 | +5 |
| C Destekte pin bar | 4h filtresiz | 381 | -22 | 303 | -38 | -62 | -0.205 | -2.7 | +13 | +14 | -17 | -31 | -17 | -24 | -22 |
| C Destekte pin bar | 1h EMA200 filtreli | 755 | -131 | 519 | -78 | -175 | -0.336 | -5.7 | -12 | -17 | -42 | -60 | -55 | -62 | -57 |
| C Destekte pin bar | 1h filtresiz | 1698 | -272 | 1382 | -60 | -308 | -0.223 | -5.9 | -21 | -43 | -104 | -105 | -140 | -96 | -72 |
| D Yapı kırılımı (CHoCH) | 1h EMA200 filtreli • | 3961 | +161 | 3000 | +222 | +41 | +0.014 | +0.6 | +81 | +104 | +36 | -59 | +81 | -93 | +54 |
| D Yapı kırılımı (CHoCH) | 4h EMA200 filtreli | 1079 | +100 | 852 | +100 | +78 | +0.091 | +2.5 | +27 | +37 | -1 | +37 | +28 | +22 | +27 |
| D Yapı kırılımı (CHoCH) | 4h filtresiz | 1611 | +55 | 1238 | +95 | +64 | +0.051 | +1.7 | +46 | +1 | -14 | +22 | +61 | +17 | -14 |
| D Yapı kırılımı (CHoCH) | 1h filtresiz | 5355 | -115 | 4063 | +234 | -5 | -0.001 | -0.1 | +2 | +14 | -3 | -128 | +9 | -2 | -12 |
| E İç mum kırılımı | 4h EMA200 filtreli • | 1991 | +48 | 1557 | +193 | +94 | +0.061 | +1.8 | +11 | +19 | +6 | +11 | -9 | +49 | +55 |
| E İç mum kırılımı | 4h filtresiz | 2942 | -27 | 2268 | +226 | +83 | +0.036 | +1.3 | +18 | -13 | -11 | -20 | +22 | +21 | +40 |
| E İç mum kırılımı | 1h EMA200 filtreli | 7290 | -726 | 5512 | +193 | -541 | -0.098 | -5.3 | -91 | -49 | -189 | -397 | -181 | -193 | -167 |
| E İç mum kırılımı | 1h filtresiz | 10460 | -1217 | 8043 | +74 | -990 | -0.123 | -8.1 | -185 | -223 | -346 | -463 | -414 | -257 | -319 |

• kuralın eğitimde en iyi ayarı. Yıl sütunları net R.

> Bilgi amaçlıdır, yatırım tavsiyesi değildir.