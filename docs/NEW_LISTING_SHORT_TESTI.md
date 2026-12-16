# Yeni perp listelemesi sonrası short (BTC korumalı): backtest

16 Aralık 2026 · Script: `btc_new_listing_short_backtest.py` · Veri önbelleği: `.cache_hist/listings/`

> Bilgi amaçlıdır, yatırım tavsiyesi değildir.

## Özet

- **Çıtayı geçmedi (9/11).** Seçilen ayar: korumalı, D=3, H=30. Listelemeden 3 gün sonraki kapanışta token short, aynı notional BTC long; 30 gün tutulur.
- Olay başı ortalama, eğitimde de testte de pozitif ve maliyete dayanıklı. Test sonuçları: ortalama +%3.8, medyan +%10.9, stres maliyetle +%3.65. Bu yüzden "kırılgan" değil.
- Asıl sorun istikrarsızlık. Giriş ayına göre gruplanınca test t'si 0.64 (gereken ≥ 2). Test aylarının sadece 16/34'ü pozitif. Getirinin çoğu birkaç ayda toplanmış (2025-01 +%54, 2025-05 +%34).
- Portföyün en büyük düşüşü %49 (gereken < %30).
- Sol kuyruk çok kalın. Testte 40 olayda gün içi fiyat girişin 2 katını geçti; bu, 1x short'ta tasfiye demek. En kötü olay −%245 (AIAUSDT).
- **Şartnamede öngörülmeyen sorun:** 2025–26'da Binance yüzlerce hisse, emtia ve FX perp'i listeledi ve şartnameye göre bunlar da evrende. 2026 olaylarının ~%80'i bunlar (239 olay).
  - Ek analizde yalnız kripto bırakıldı. Ortalama +%5.4'e çıkıyor ama 2026 negatif (−%2.5), portföy düşüşü %71, sonuç 8/11.
  - Yani ana sonucun 2026'daki pozitifliği bile kripto token'lardan gelmiyor.
- **130 USDT ile uygulanamaz.** Pozisyon başına bacak ~16 USDT ediyor; BTCUSDT perp'in minimum emri ise 50–100 USDT. BTC koruması bu bakiyeyle açılamaz.

## Uygulama ayrıntıları (şartname değişmedi; netleştirmeler)

- **Evren:** S3'te 1018 USDT/BUSD/USDC perp klasörü var. USDT perp'lerden 900 olay çıktı. Hariç tutulanlar:
  - 3'ü 2020-01-01'den önce vardı (BTC, ETH, BCH; arşiv 2020-01'de başlıyor).
  - 11'i 2026-11-15'ten sonra listelendi.
  - 1'i stablecoin.
  - 20'si daha önce aynı bazla perp'i olan semboller (1000X/X ve USDT/BUSD/USDC eşlemesi).
  - Elle eşlenen ad değişiklikleri: POL←MATIC, S←FTM, RENDER←RNDR, DODOX←DODO, A←EOS, BTTC←BTT, VIC←TOMO, BEAMX←MC, SKY←MKR, LUNC←LUNA.
  - İlk 3 günde mumu eksik olan sembol çıkmadı.
  - 2 sembolün aylık dosyalarında boşluk vardı. Bunlarda sadece ilk listeleme parçası kullanıldı.
- **2020 olayları:** Binance USDT perp'leri Ocak 2020'de başladı. Bu yüzden 2020'nin 78 olayının çoğu XRP, LTC, LINK, ADA gibi eski coinlerin ilk perp'i. Bunlar "yeni token" değil ama şartnameye göre eğitimde kaldı.
- **Veri sonu:** 2026-12-03, yerel BTC önbelleğinin son tam günü. Çıkışı bu tarihten sonraya düşen olaylar son kapanışta değerlendi.
- **Funding:** Arşivdeki gerçek funding zamanları kullanıldı, yani 8s/4s/1s aralık kendiliğinden uygulandı. Kasım 2026 sonrası canlı semboller için fapi'den (yerel) alındı.
- **Maliyet:** Kapanış maliyeti çıkıştaki notional üzerinden hesaplandı. Fiyatı yükselen short'ta bu biraz daha pahalı.
- **Portföy:** Her bacak bakiyenin 1/8'i. Korumalı pozisyonlarda brüt kaldıraç 8 pozisyon doluyken en fazla 2x. Olaylar kapanışla günlük değerlendi. 8 yer doluysa yeni olay atlandı.

## Izgara

Net değer, short notional'ının yüzdesi olarak verildi; maliyet ve funding dahil. Kısaltmalar: K = korumalı, Y = korumasız, t(ay) = giriş ayı bazında hesaplanan t, stop% = test olaylarında felaket stopu oranı.

| Ayar | Eğitim n | Eğitim ort | Eğitim t | Test n | Test ort | Test medyan | t(olay) | t(ay) | 2024 | 2025 | 2026 | Stres | stop% |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| K D1 H14 | 249 | +3.38% | 1.59 | 651 | +1.93% | +7.80% | 1.21 | 0.08 | +1.59% | +3.28% | +0.98% | +1.75% | 10.6 |
| K D1 H30 | 249 | +7.75% | 2.93 | 651 | +2.19% | +13.09% | 1.14 | 0.06 | +6.60% | +1.86% | +0.48% | +2.01% | 16.3 |
| K D3 H14 | 249 | +4.62% | 2.45 | 651 | +1.89% | +6.14% | 1.35 | 0.21 | +2.31% | +3.40% | +0.46% | +1.71% | 8.6 |
| **K D3 H30** | 249 | **+10.63%** | **4.41** | 651 | +3.83% | +10.91% | 2.25 | **0.64** | +8.06% | +5.78% | +0.36% | +3.65% | 14.6 |
| K D7 H14 | 247 | +1.88% | 0.98 | 653 | +0.52% | +4.65% | 0.33 | −0.03 | −0.48% | +4.33% | −2.15% | +0.34% | 8.3 |
| K D7 H30 | 247 | +8.94% | 3.74 | 653 | +2.19% | +11.00% | 1.16 | 0.25 | +4.40% | +4.60% | −0.78% | +2.01% | 14.5 |
| Y D1 H14 | 249 | +1.18% | 0.54 | 651 | +1.88% | +7.04% | 1.18 | 0.15 | −1.68% | +3.72% | +1.98% | +1.71% | 10.6 |
| Y D1 H30 | 249 | +3.36% | 1.20 | 651 | +1.59% | +8.22% | 0.82 | −0.20 | −1.20% | +2.89% | +1.77% | +1.41% | 16.3 |
| Y D3 H14 | 249 | +1.84% | 0.94 | 651 | +2.10% | +5.32% | 1.50 | 0.27 | −0.10% | +3.87% | +1.63% | +1.93% | 8.6 |
| Y D3 H30 | 249 | +5.43% | 2.08 | 651 | +3.03% | +6.47% | 1.74 | 0.11 | +0.48% | +6.20% | +1.55% | +2.85% | 14.6 |
| Y D7 H14 | 247 | −0.67% | −0.32 | 653 | +1.09% | +4.53% | 0.68 | 0.19 | −3.29% | +4.73% | +0.07% | +0.91% | 8.3 |
| Y D7 H30 | 247 | +3.95% | 1.53 | 653 | +1.92% | +6.65% | 1.00 | −0.02 | −2.72% | +5.20% | +1.32% | +1.75% | 14.5 |

12 ayarın 12'si testte olay başı ortalamada pozitif. Ancak giriş ayı bazında t'si 1'i geçen tek bir ayar bile yok.

## Seçilen ayar: korumalı D3 H30 (eğitim t'si en yüksek)

| Giriş yılı | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|
| n | 78 | 58 | 21 | 92 | 127 | 236 | 288 |
| Ortalama net | +15.8% | +1.5% | +8.0% | +12.6% | +8.1% | +5.8% | +0.4% |

Ortalama net, test yıllarında her yıl düşüyor.

| | Eğitim 2020–23 | Test 2024–26 |
|---|---|---|
| Ortalama / medyan net | +10.6% / +18.8% | +3.8% / +10.9% |
| Kazanan oranı | %73 | %63 |
| Token bacağı / BTC bacağı / funding | +4.4% / +6.8% / −0.3% | +3.6% / +1.4% / −0.9% |
| Felaket stopu | %17.7 | %14.6 |
| Gün içi en kötü yükselme (medyan / maks) | +22% / +132% | +19% / +508% |
| Gün içi ≥ +%100 (1x short tasfiyesi) | 5 | 40 |
| Portföy (130 USDT, 8 yer) | 509 USDT, yıllık +%41, Sharpe 0.97, düşüş %52 | 323 USDT, yıllık +%37, Sharpe 0.81, **düşüş %49** |
| Portföy yılları | 2020 +62, 2021 −29, 2022 +31, 2023 +159 | 2024 +78, 2025 +34, 2026 +4 |

- **Eğitimde getirinin büyük kısmı BTC bacağından geliyor:** +%6.8'e karşı token bacağı +%4.4. Yani "korumalı" sürüm eğitimde aslında BTC long rüzgârından yararlanmış.
- **En büyük 3 olay çıkınca:** testte ortalama +%3.4, t(olay) 2.02, t(ay) 0.59. Çıkan olaylar KORUUSDT (bir hisse perp'i), ZEREBRO ve AIOT. Sonuç pozitif kalıyor ama aylık bazda yine anlamsız.
- **Testte en kötü 5 olay:** AIA −%245, EVAA −%145, H −%135, Q −%123, AIO −%112. Kapanış bazlı stop, gap'li yükselişlerde %60'ın çok ötesinde kaybettiriyor.
- **Aylık dağılım (test):** 34 ayın 16'sı pozitif.
  - En kötü aylar: 2024-05 −%33, 2026-05 −%24, 2026-11 −%20, 2025-09 −%18.
  - En iyi aylar: 2025-01 +%54, 2025-05 +%34.

## Çıta sonucu

| Kriter | Sonuç |
|---|---|
| Eğitim ortalaması > 0 | + (+%10.6) |
| Test ortalaması > 0 ve medyanı > 0 | + / + |
| **Test t (giriş ayı bazında) ≥ 2** | **− (0.64)** |
| 2024 / 2025 / 2026 ortalaması > 0 | + / + / + (2026: +%0.36, sınırda) |
| Test olay sayısı ≥ 60 | + (651) |
| Portföy Sharpe ≥ 0.5 / yıllık > 0 | + (0.81) / + (+%37) |
| **Portföy en büyük düşüş < %30** | **− (%49)** |
| Stres maliyet | +%3.65 → kırılgan değil |

**SONUÇ: çıtayı GEÇMEDİ (9/11).**

## Ek analiz (şartname dışı): yalnız kripto

Binance exchangeInfo'da `underlyingType` değeri COIN olmayan 239 sembol çıkarıldı: hisse, ETF, emtia, FX, endeks ve pre-IPO. Çıkarılanların çoğu 2026 listelemesi. Eğitimde seçim yine korumalı D3 H30.

- **Test (417 olay):** ortalama +%5.4, medyan +%20.4. t(olay) 2.15 ama t(ay) yalnızca 1.09.
- **Yıllar:** 2024 +%8.1, 2025 +%5.8, **2026 −%2.5** (56 olay).
- **Portföy:** yıllık +%18, Sharpe 0.61, **düşüş %71**. 2026'da −%31.
- **Çıta:** 8/11, geçmedi.

Ana sonuçtaki 2026 pozitifliği, kripto token'lardan değil hisse/emtia perp'lerinden geliyor. Kripto listelemelerinde 2026'da etki tersine dönmüş görünüyor.

## Zayıf yanlar

1. **Rejim bağımlılığı.** Olay başı getiri test yıllarında azalıyor: 2024 +%8.1, 2025 +%5.8, 2026 +%0.4 (yalnız kriptoda −%2.5). Getiri birkaç güçlü aya yığılmış: 2025-01 ve 2025-05 meme/AI token düşüşleri.
2. **Kalın sol kuyruk.** Testte olayların ~%6'sında gün içi +%100'ü aşan yükselme var. 1x izole short bu olaylarda tasfiye olur. Olayları −%100'de kesmek ortalamayı biraz iyileştiriyor (+%4.3) ama portföy düşüşü kalıyor.
3. **Kümelenme.** Aynı aya düşen listelemeler birlikte hareket ediyor. Olay sayısı (651) çok görünse de bağımsız gözlem sayısı ~34 ay.
4. **Evren kayması.** 2026'da evrenin çoğu TradFi perp'lerinden oluşuyor. Arz ve satış mekanizması bunlar için geçerli değil.
5. **Uygulanabilirlik.** 130 USDT ile bacak ~16 USDT ediyor; BTCUSDT minimum emri 50–100 USDT olduğu için koruma bacağı açılamaz. Ayrıca yeni listelenen token'larda kaldıraç ve emir sınırları düşük, ilk günlerde spread ve kayma %0.01'den çok daha büyük olabilir. Stres %0.10 bunu sadece kısmen ölçüyor.
6. **Funding.** Testte short bacağı ortalama −%0.9 funding ödedi (yalnız kriptoda −%1.35). Etkisi küçük ama giderek artıyor.

## Sonuç

Mekanizma hissedilir bir eğilim gösteriyor: listelemeden sonraki 30 günde yeni token'lar ortalamada BTC'nin altında kalıyor. 12 ayarın hepsi testte olay başında pozitif; bu, depoda şimdiye kadar görülen en tutarlı ham etkilerden biri. Ancak ön kayıtlı çıtanın iki kritik maddesi açıkça geçilmedi: aylık bazda istatistiksel anlamlılık ve düşüş sınırı. Yalnız kripto evreninde de 2026 negatif.

Gerçek parayla uygulanmamalı. İstenirse sanal hesapta ileri test edilebilir, ama 130 USDT ile korumalı sürüm zaten açılamaz.
