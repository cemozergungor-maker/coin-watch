# EMA50 + geri çekilme kırılımı (X videosu) — 2026-12-16

Kaynak: @IamMavion, "BEST Day Trading Strategy Explained in 4 Minutes" (X, 16 Ara 2026). Kurallar, ızgara ve çıta: `btc_ema50_pullback_backtest.py` başındaki açıklama (sonuç görülmeden yazıldı). 10 coin, vadeli, hedef 2R, Chandelier stop (22, 3×ATR), maliyet %0.14/işlem. Eğitim 2020–2023, test 2024–2026.

Videodaki iddia: AUDJPY 2020–2024, 32 işlem, 21 kârlı (%65) → 2R hedefle ≈ +0.95R/işlem (maliyet hariç).

## Karar (eğitimde en iyi ayar)

Seçilen: **4h, W=5** — test 252 işlem, brüt +18R, **net +10R**, ort. +0.038R, t +0.5, isabet %42 → **çıtayı geçmedi**.

Testte çıtayı geçen ayar (seçimden bağımsız, bilgi): 0 / 6. Testte net pozitif: 1 / 6, brüt pozitif: 5 / 6.

## Tüm ayarlar

| Ayar | İşlem/gün (10 coin) | Eğitim n | Eğitim R | Test n | Test brüt R | Test net R | Ort. R | t | İsabet % | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 15m, W=5 | 3.7 | 5107 | -188 | 4194 | +77 | -582 | -0.139 | -6.6 | 36 | -85 | +106 | -47 | -163 | -149 | -251 | -183 |
| 15m, W=20 | 1.4 | 1847 | -29 | 1568 | +20 | -218 | -0.139 | -4.1 | 37 | -23 | +44 | +15 | -65 | -45 | -109 | -65 |
| 1h, W=5 | 0.9 | 1272 | -14 | 1099 | +64 | -20 | -0.018 | -0.5 | 39 | +23 | +64 | -50 | -51 | +13 | -25 | -8 |
| 1h, W=20 | 0.3 | 438 | +8 | 426 | +17 | -13 | -0.030 | -0.5 | 41 | -11 | +44 | -10 | -15 | -1 | -11 | -0 |
| 4h, W=5 • | 0.2 | 328 | +17 | 252 | +18 | +10 | +0.038 | +0.5 | 42 | +33 | -2 | -16 | +1 | +18 | -5 | -3 |
| 4h, W=20 | 0.1 | 109 | -8 | 81 | -8 | -11 | -0.132 | -1.1 | 38 | +8 | -8 | -6 | -3 | +8 | -9 | -10 |

• eğitimde en iyi ayar. Yıl sütunları net R.

## Seçilen ayar, coin bazında test (2024–2026)

| Coin | İşlem | Net R | Ort. R | İsabet % |
|---|---:|---:|---:|---:|
| BTCUSDT | 23 | +1 | +0.023 | 39 |
| ETHUSDT | 22 | +2 | +0.082 | 41 |
| BNBUSDT | 26 | -0 | -0.006 | 42 |
| SOLUSDT | 23 | -4 | -0.189 | 35 |
| XRPUSDT | 25 | +12 | +0.479 | 56 |
| DOGEUSDT | 30 | +11 | +0.382 | 57 |
| ADAUSDT | 31 | -2 | -0.067 | 45 |
| TRXUSDT | 25 | +1 | +0.031 | 48 |
| AVAXUSDT | 23 | +4 | +0.164 | 39 |
| LINKUSDT | 24 | -14 | -0.588 | 17 |

> Bilgi amaçlıdır, yatırım tavsiyesi değildir.
## Yorum (elle eklendi)

- **0/6 ayar çıtayı geçti.** 15m ve 1h'nin hepsi net negatif. Brüt kenar küçük (≈ +0.02–0.07R/işlem) ve maliyet bunu yiyor. 15m'de maliyet işlem başına ~0.16R.
- Eğitimde seçilen 4h W=5 testte +10R, t 0.5 çıktı. Yıllar +18/−5/−3 ve isabet %42. Videodaki %65 isabet ve ≈ +0.95R/işlemin çok altında.
- Tek tek coinlere bakınca XRP (%56) ve DOGE (%57) 25–30 işlemle "videodaki gibi" görünüyor, LINK ise %17. 30 işlemlik tek bir örnek şansla kolayca %55–65 isabet verebilir. Videodaki 32 işlemlik AUDJPY sonucu bu yüzden kanıt değil.
- "Day trading" iddiası: 10 coinde bile 4h'de günde 0.2, 1h'de 0.9 işlem açılıyor. Günde birkaç işlem açan tek ayar 15m ve o da en çok kaybettiren.
- Önceki sonuçlarla tutarlı: trend yönünde kırılımda 4h'de küçük bir pozitif brüt kenar var (iç mum / CHoCH 4h, Donchian), kısa zaman diliminde maliyet her şeyi yiyor.
