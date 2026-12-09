# Balina bildirimleri backtesti

10 coin, yıl başına 10 rastgele gün (2022–2025), Binance spot aggTrades. Getiri = bildirilen yönde fiyat değişimi (%), maliyet hariç; spot gidiş-dönüş maliyeti ~%0.2.

Çıta (önceden): TEST (2024–25) ort. > %0.2, coin-gün kümelenmiş t > 2, iki test yılında da ort. > 0.

| Tür | Ufuk | Dönem | Olay | İsabet | Ort. % | t (coin-gün) | 2024 | 2025 | Çıta |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| anlik | 1s | eğitim | 4140 | %44 | -0.080 | -1.70 |  |  |  |
| anlik | 1s | test | 8942 | %47 | -0.019 | -2.04 | -0.011 | -0.028 | ❌ |
| anlik | 4s | eğitim | 4140 | %47 | -0.067 | -1.26 |  |  |  |
| anlik | 4s | test | 8942 | %47 | -0.028 | -1.43 | +0.007 | -0.063 | ❌ |
| ozet | 1s | eğitim | 6856 | %47 | -0.015 | -1.01 |  |  |  |
| ozet | 1s | test | 9984 | %47 | -0.019 | -2.67 | -0.019 | -0.020 | ❌ |
| ozet | 4s | eğitim | 6856 | %49 | -0.010 | -0.34 |  |  |  |
| ozet | 4s | test | 9984 | %48 | -0.004 | -0.40 | +0.031 | -0.040 | ❌ |
| hacim | 1s | eğitim | 82 | %40 | -0.085 | -0.78 |  |  |  |
| hacim | 1s | test | 44 | %50 | -0.796 | -2.68 | -1.004 | -0.171 | ❌ |
| hacim | 4s | eğitim | 82 | %35 | -0.628 | -2.93 |  |  |  |
| hacim | 4s | test | 44 | %43 | -0.799 | -2.65 | -1.013 | -0.158 | ❌ |

## Coin bazında (test, 4s)

| Coin | anlik | ozet | hacim |
|---|---:|---:|---:|
| BTC | -0.03 (1115) | +0.01 (1062) | -0.98 (2) |
| ETH | +0.01 (693) | -0.02 (922) | +0.07 (5) |
| BNB | -0.05 (1642) | -0.03 (1221) | -2.50 (2) |
| SOL | -0.06 (900) | -0.02 (1026) | -1.86 (3) |
| XRP | -0.03 (859) | -0.08 (1096) | -1.24 (5) |
| DOGE | -0.13 (1060) | +0.04 (1012) | -1.06 (7) |
| ADA | +0.15 (624) | +0.04 (880) | -0.80 (8) |
| TRX | +0.03 (1134) | +0.00 (1151) | — |
| AVAX | -0.10 (485) | -0.00 (793) | -0.81 (6) |
| LINK | -0.02 (430) | +0.05 (821) | +0.31 (6) |

**Sonuç:** Hiçbir olay türü çıtayı geçmedi; bildirimler yön sinyali olarak kullanılamaz, sadece bilgi.

## Yorum (9 Aralık 2026)
- **Anlık balina emri** (tek emir ≥ 4× eşik) ve **15 dk net akış**: isabet %44–49, ortalama 0'a yakın veya hafif negatif (test 1s t ≈ −2). Balinanın yönüne gitmek yazı turadan iyi değil; hafif ters etki bile var ama maliyeti (%0.2) karşılamaktan çok uzak (≈ %0.02).
- **Hacim patlaması**: bildirilen yönde 4s ortalama eğitimde −%0.63 (t −2.9), testte −%0.80 (t −2.7), iki test yılında da negatif → fiyat **geri dönme** eğiliminde. Ama sadece 126 olay ve bu ters yön önceden yazılmış çıtada yoktu (sonradan fark edildi). Ayrı, önceden çıtası yazılmış bir testle (daha çok gün) doğrulanmadan sinyal yapılmaz.
- Canlı bildirim mesajlarına bu sonuçlar eklendi. Bildirimler bilgi olarak kalıyor; canlı karne (`/balina karne`) 1s/4s isabeti ayrıca ölçüyor.
- Sınırlar: sadece spot (vadeli akış yok), yıl başına 10 gün, olaylar birbirine yakın (t coin-gün ortalamasından).
