# Donchian geliştirme testi — ayar topluluğu + oynaklığa göre büyüklük

Kurallar, seçim yöntemi ve çıta `btc_donchian_plus_backtest.py` başında, sonuç görülmeden yazıldı. Nokta-zamanlı top 10 (delist dahil), Binance spot 1d, kaldıraç yok. Bilgi amaçlıdır; yatırım tavsiyesi değildir.

| varyant | maliyet | dönem | yıllık | Sharpe | t | düşüş | ort. maruziyet | yıllar |
|---|---:|---|---:|---:|---:|---:|---:|---|
| A temel 20/10 | %0.06 | eğitim 2020–23 | %+63.2 | 1.42 | 2.8 | %44 | %36 | 2020: %+109 / 2021: %+201 / 2022: %-29 / 2023: %+58 |
| A temel 20/10 | %0.06 | test 2024– | %+14.5 | 0.64 | 1.1 | %27 | %31 | 2024: %+43 / 2025: %+14 / 2026: %-9 |
| A temel 20/10 | %0.20 | eğitim 2020–23 | %+59.6 | 1.36 | 2.7 | %45 | %36 | 2020: %+103 / 2021: %+195 / 2022: %-30 / 2023: %+55 |
| A temel 20/10 | %0.20 | test 2024– | %+12.2 | 0.56 | 1.0 | %28 | %31 | 2024: %+40 / 2025: %+12 / 2026: %-11 |
| B topluluk 10-80 | %0.06 | eğitim 2020–23 | %+38.5 | 1.04 | 2.1 | %56 | %38 | 2020: %+72 / 2021: %+156 / 2022: %-38 / 2023: %+34 |
| B topluluk 10-80 | %0.06 | test 2024– | %+5.6 | 0.34 | 0.6 | %31 | %34 | 2024: %+35 / 2025: %-3 / 2026: %-10 |
| B topluluk 10-80 | %0.20 | eğitim 2020–23 | %+35.5 | 0.98 | 2.0 | %58 | %38 | 2020: %+68 / 2021: %+150 / 2022: %-39 / 2023: %+31 |
| B topluluk 10-80 | %0.20 | test 2024– | %+3.4 | 0.26 | 0.4 | %32 | %34 | 2024: %+32 / 2025: %-4 / 2026: %-12 |
| C oynaklık | %0.06 | eğitim 2020–23 | %+36.8 | 1.37 | 2.7 | %29 | %25 | 2020: %+70 / 2021: %+81 / 2022: %-18 / 2023: %+39 |
| C oynaklık | %0.06 | test 2024– | %+15.8 | 0.86 | 1.5 | %19 | %24 | 2024: %+41 / 2025: %+14 / 2026: %-4 |
| C oynaklık | %0.20 | eğitim 2020–23 | %+34.4 | 1.30 | 2.6 | %30 | %25 | 2020: %+66 / 2021: %+79 / 2022: %-20 / 2023: %+37 |
| C oynaklık | %0.20 | test 2024– | %+13.8 | 0.77 | 1.3 | %21 | %24 | 2024: %+38 / 2025: %+12 / 2026: %-6 |
| D topluluk+oynaklık | %0.06 | eğitim 2020–23 | %+26.1 | 1.12 | 2.2 | %37 | %25 | 2020: %+56 / 2021: %+67 / 2022: %-25 / 2023: %+29 |
| D topluluk+oynaklık | %0.06 | test 2024– | %+8.5 | 0.54 | 0.9 | %21 | %25 | 2024: %+34 / 2025: %+1 / 2026: %-6 |
| D topluluk+oynaklık | %0.20 | eğitim 2020–23 | %+24.0 | 1.05 | 2.1 | %39 | %25 | 2020: %+53 / 2021: %+65 / 2022: %-26 / 2023: %+27 |
| D topluluk+oynaklık | %0.20 | test 2024– | %+6.7 | 0.45 | 0.8 | %22 | %25 | 2024: %+32 / 2025: %-1 / 2026: %-8 |
| Al-tut EW | %0.06 | eğitim 2020–23 | %+1.5 | 0.48 | 1.0 | %94 | %100 | 2020: %+102 / 2021: %+228 / 2022: %-90 / 2023: %+54 |
| Al-tut EW | %0.06 | test 2024– | %-15.9 | 0.09 | 0.2 | %73 | %100 | 2024: %+69 / 2025: %-40 / 2026: %-40 |

## Seçilen (eğitim Sharpe'ı en yüksek): **C oynaklık**

- Sharpe ≥ 0.5: GEÇTİ
- yıllık > 0: GEÇTİ
- düşüş < al-tut: GEÇTİ
- test yıllarının ≥ 2'si pozitif: GEÇTİ
- Sharpe ≥ temel (0.64): GEÇTİ
- düşüş ≤ temel (%27): GEÇTİ
- %0.20 maliyette Sharpe ≥ 0.5: GEÇTİ

**Sonuç: geliştirme KABUL.**

## Sağlamlık (karar sonrası, bilgi): C'nin komşu ayarları (%0.06)

Oynaklık penceresi 20/30/60 gün × hedef %40/60/80/100. Hiçbiri seçimde kullanılmadı; %60/30 gün önceden sabitti.

| pencere | hedef | eğitim Sharpe | eğitim düşüş | test Sharpe | test yıllık | test düşüş |
|---|---:|---:|---:|---:|---:|---:|
| 20 | %40 | 1.40 | %21 | 0.85 | %+11.8 | %14 |
| 20 | %60 | 1.40 | %29 | 0.76 | %+13.6 | %19 |
| 20 | %80 | 1.39 | %35 | 0.74 | %+15.1 | %22 |
| 20 | %100 | 1.41 | %38 | 0.71 | %+15.4 | %23 |
| 30 | %40 | 1.37 | %21 | 0.96 | %+13.5 | %14 |
| 30 | %60 | 1.37 | %29 | 0.86 | %+15.8 | %19 |
| 30 | %80 | 1.37 | %34 | 0.80 | %+16.8 | %23 |
| 30 | %100 | 1.39 | %38 | 0.75 | %+16.7 | %24 |
| 60 | %40 | 1.42 | %18 | 1.05 | %+14.4 | %13 |
| 60 | %60 | 1.38 | %25 | 0.96 | %+17.6 | %18 |
| 60 | %80 | 1.36 | %31 | 0.87 | %+18.4 | %20 |
| 60 | %100 | 1.35 | %34 | 0.83 | %+18.6 | %22 |

Temel 20/10: eğitim Sharpe 1.42 düşüş %44, test Sharpe 0.64 düşüş %27.

## Yorum

- **Oynaklığa göre büyüklük işe yarıyor, ama asıl kazanç risk azalması.** Eğitimde Sharpe temelle aynı (1.35–1.42
  vs 1.42), düşüş %44 → %18–38. Testte 12 komşunun hepsi temelden iyi (Sharpe 0.71–1.05 vs 0.64, düşüş %13–24 vs
  %27). Mekanizma basit: oynak coin (DOGE, yeni listelenen) daha küçük, ortalama maruziyet %31 → %24.
- **Ayar topluluğu (B) işe yaramadı:** eğitimde ve testte temelden kötü. 10 günlük hızlı kanal ve 80 günlük yavaş
  kanal gürültü/gecikme ekliyor; 20/10 bu evrende zaten iyi bir orta nokta. D de bu yüzden C'den kötü.
- **Kanıt hâlâ zayıf:** test t 1.5 (<2), 3 test yılı. Kenarın kendisi büyümedi; aynı kenar daha az riskle alındı.
- 130 USDT'de: ağırlıklar küçüldüğü için emirler daha da küçülür (coin başı ≤ 13 USDT). Spotta sorun değil,
  vadelide minimum emir yüzünden uygulanamaz.
