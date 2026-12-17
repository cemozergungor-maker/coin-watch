# Delist / izleme etiketi duyurusu sonrası SHORT: backtest (16 Aralık 2026)

Script: `btc_delist_monitoring_short_backtest.py`. Kurallar, ızgara ve çıta, sonuçlar görülmeden scriptin başındaki docstring'e yazıldı. Ham çıktı `.cache_hist/delist_short.log` dosyasında.
**Bilgi amaçlıdır; yatırım tavsiyesi değildir.**

## Özet

- **Çıtayı geçmedi (6 şartın 4'ü geçti, 2'si kaldı).** Ana ayarda (giriş T+5 dk, çıkış 24 s, BTC korumalı) test dönemi 2024–26'da 227 olay var. Olay başı ortalama net **+%4.75**, medyan **+%5.04**, isabet %67. Üç test yılının üçü de pozitif. Kalan iki şart şunlar:
  - **t = 1.58 < 2.** t, 81 duyuru üzerinden hesaplandı.
  - **Portföyde en büyük düşüş %39.9 > %25.** Kaynağı birkaç short squeeze: ALPACA −%114, SLERF −%82.
- **Asıl sorunun cevabı: hareket ilk dakikada bitmiyor.** Testte [T, T+5 dk] aralığında token ortalama −%6.1 (BTC'ye göre). [T+5 dk, T+24 s] aralığında BTC'ye göre ortalama −%5.2, medyan −%4.8. Olayların %68'inde bu ikinci aralık negatif.
- **Kontrol grubu (sonradan eklendi, çıtaya girmez):** Aynı tokenler aynı kuralla duyurudan 28 gün önce short edildi. Testte sonuç ortalama −%1.5, medyan −%0.7. Yani kazanç "zayıf altcoin short'u"ndan gelmiyor, duyuruya bağlı görünüyor. Eşleşmiş fark +%6.5/olay, t 4.8; ama bu t duyuru kümelenmesi için düzeltilmedi.
- **Uzun vadeler ikincil ızgarada daha güçlü:** 72 s'de t 2.47, 7 günde t 2.73. Ama ana ayar önceden sabitlendi ve eğitim dönemi seçime izin vermiyor (10 olay, hepsi negatif). Bu yüzden bunlar **seçilemez**; sonradan bakıp seçmek çoklu deneme olur.
- **Eğitim dönemi işe yaramaz:** 2020–23'te sadece 10 olay var (bilgi amaçlı, ortalama −%6.3). İzleme etiketi 2023-08'de başladı, futures delist duyurularının çoğu 2024 sonrası. Yani bu fikir neredeyse sadece 2024–26 verisiyle görülüyor.
- **Sonuç: güçlü ama kanıtlanmamış bir aday.** Şimdiye kadarki testlerde kontrol grubuna karşı en net fark burada çıktı. Kuyruk riski ise çok büyük: delist haberinden sonra bazı tokenler %100+ squeeze yapıyor. Gerçek parayla değil, ancak sanal hesapta ileri test edilebilir.

## Veri ve olaylar

- **Duyurular:** btc_market.py'deki bapi cms uç noktası sayfalanarak alındı ve `.cache_hist/announcements.json` dosyasına kaydedildi.
  - Catalog 161 (Delisting) en fazla **2022-02-17**'ye kadar geri gidiyor (455 duyuru).
  - 2020–21 boşluğu, catalog 49 ("Latest Binance News") içindeki "Binance Will Delist" başlıklarıyla dolduruldu. O dönemin tokenlerinin hiçbirinin perp'i yoktu, bu yüzden olay çıkmadı.
  - İzleme etiketi duyuruları da catalog 49'da (2023-10 → 2026-11, 28 duyuru).
- **Fiyat ve funding:** data.binance.vision futures/um günlük 1m mumlar (T−1 g … T+8 g) ve aylık fundingRate. Arşivde olmayan Aralık 2026 funding'i fapi'den alındı. BTC bacağı da aynı arşivin 1m verisi. Veri sonu 2026-12-16 00:00 UTC.
- **Olaylar:** 144 ilgili duyurudan 255 token olayı çıktı. 154 token düştü (USDT perp'i yok), 10 olay tekrar sayıldı (aynı token 7 gün içinde). Ana ayarda 18 olay işlenemedi: perp girişten 1 saat sonrasından önce kapanıyor (ör. PORT3, AIA).

| Tür | Eğitim 2020–23 | Test 2024–26 |
|---|---|---|
| (i) spot delist | 4 | 62 |
| (ii) izleme etiketi | 1 | 100 |
| (iii) futures delist | 8 | 80 |

### Şartnameden sapmalar ve uygulama ayrıntıları

1. **Perp kapanış tespiti.** Arşiv, delist edilen kontrat için kapanıştan sonra da düz mumlar (o=h=l=c) üretiyor. Bu yüzden kapanış zamanı, son hareketli mumdan sonra ≥ 6 saat düz veya eksik veri olmasıyla tespit edildi. İlk çalıştırmada bu yoktu ve "perp kapandı" 0 çıkmıştı; düzeltildi.
2. **Başlığında "Perpetual" geçmeyen 2022 duyuruları dahil edilmedi.** Örnekler: "Futures Will Delist LUNA / 1000BTTC-YFII / AKRO-DODO / TLM-ICP USDT-Margined Contract(s)". Şartnamede başlık "... Perpetual" olarak tanımlı. Bu sadece eğitimi etkiliyor, test etkilenmiyor.
3. **Bazı duyurular türlere şöyle işlendi:**
   - FTT (2022-11-13, "Binance Will Delist FTT Margin Pairs, USDⓈ-M Futures Contracts") (iii) sayıldı.
   - UTK (marka değişimi + Alpha) ve USDP (stablecoin) hariç tutuldu.
   - BUSD ve COIN-M kontrat delistleri hariç tutuldu, çünkü tokenin USDT perp'i işlemde kalıyor.
   - Başlığında sembol olmayan "Multiple ..." duyurularında semboller duyuru gövdesindeki ...USDT sembollerinden alındı. Bir sembol (MEMEFI, başlıkta USDT eki yok) kaçırıldı.
4. **Felaket stopu saatlik kapanışla çalışıyor**, bu yüzden saat içi squeeze'lerde zarar %30'u çok aşabiliyor (ALPACA −%114). Gerçekte 1x teminatla tasfiye olay başı zararı yaklaşık −%100'de keserdi; backtest bu açıdan biraz kötümser.
5. **2026-12-15 tarihli 3 olay sadece ~13 saat veriyle** veri sonunda değerlendi. Aralarında GUA +%75.8 ve LYN +%40.2 var. "En büyük olay çıkınca" şartı GUA'yı çıkarıyor.
6. **Kontrol grubu** (aynı token, T−28 gün) sonuçlar görüldükten sonra teşhis amacıyla eklendi. Çıtaya girmiyor.

## Izgara (BTC korumalı, türler birleşik)

Net değerler olay başına, token notional'ına oranla verildi. Maliyet bacak başına her değişimde %0.06. Stres senaryosunda token bacağının kayması %0.15.

| Gecikme | H | Eğitim n | Eğitim ort. | Eğitim t | Test n | Test ort. | Test medyan | Test t (duyuru) | Test isabet | Stres test ort. |
|---|---|---|---|---|---|---|---|---|---|---|
| **5 dk** | **24 s** | 10 | −6.33% | −0.47 | 227 | **+4.75%** | +5.04% | **+1.58** (81) | 67% | +4.47% |
| 5 dk | 72 s | 10 | −5.46% | −0.25 | 227 | +7.27% | +7.58% | +2.47 (81) | 69% | +6.99% |
| 5 dk | 7 g | 10 | −6.31% | −0.40 | 227 | +9.25% | +10.45% | +2.73 (81) | 70% | +8.97% |
| 60 dk | 24 s | 9 | −4.03% | −0.14 | 227 | +2.62% | +2.87% | +1.46 (81) | 63% | +2.34% |
| 60 dk | 72 s | 9 | −2.93% | +0.11 | 227 | +5.09% | +5.62% | +2.03 (81) | 68% | +4.81% |
| 60 dk | 7 g | 9 | −3.97% | −0.10 | 227 | +7.36% | +7.41% | +2.44 (81) | 69% | +7.08% |

**Seçilen ayar:** Ana ayar (5 dk, 24 s, korumalı, birleşik). Önceden sabitlendi; eğitimde seçim yapılmadı. Eğitimde zaten 15'ten az olay var ve 6 ayarın hepsi negatif. Eğitimle seçim yapılsaydı hiçbir ayar seçilmezdi.

## Ana ayar: eğitim / test / yıllar / türler

| Dönem | n | Ort. net | Medyan | t (duyuru) | İsabet | Korumasız ort. | Stres ort. |
|---|---|---|---|---|---|---|---|
| Eğitim 2020–23 (bilgi, n<15) | 10 | −6.33% | −1.59% | −0.47 (9) | 40% | −6.15% | −6.61% |
| Test 2024–26 | 227 | +4.75% | +5.04% | +1.58 (81) | 67% | +5.32% | +4.47% |

| Yıl | n | Ort. net | Medyan | Korumasız ort. |
|---|---|---|---|---|
| 2022 | 8 | −8.90% | −3.09% | −7.90% |
| 2023 | 2 | +3.99% | +3.99% | +0.88% |
| 2024 | 43 | +2.66% | +0.79% | +2.52% |
| 2025 | 63 | +6.73% | +10.26% | +6.18% |
| 2026 | 121 | +4.47% | +2.93% | +5.87% |

| Tür | Test n | Test ort. | Test medyan | Test t |
|---|---|---|---|---|
| (i) spot delist | 57 | +5.42% | +7.77% | +0.56 |
| (ii) izleme etiketi | 92 | +3.57% | +3.04% | +1.23 |
| (iii) futures delist | 78 | +5.65% | +4.39% | +1.29 |

Tek başına t ≥ 2 olan tür yok. Spot delistte ortalama ile medyan farklı (+5.4 / +7.8) ve t düşük (0.56); sebebi birkaç büyük squeeze (ALPACA, HFT).

## Teşhis: hareket ilk dakikada bitiyor mu?

Tablodaki değerler token getirisi (short için negatif iyi) ve testteki tüm olayları kapsıyor (n 242; perp'i erken kapananlar dahil).

| Tür | [T, T+5dk] ort. (BTC'ye göre) | [T+5dk, T+24s] ort. (BTC'ye göre) | medyan (BTC'ye göre) | <0 oranı |
|---|---|---|---|---|
| hepsi | −6.08% | −5.18% | −4.80% | 68% |
| spot delist | −11.56% | −3.96% | −7.43% | 69% |
| izleme etiketi | −5.65% | −4.35% | −3.18% | 71% |
| futures delist | −2.37% | −7.18% | −4.80% | 62% |

Cevap: **hayır, bitmiyor.** Spot delistte ilk 5 dakika en büyük payı alıyor (−%11.6), ama sonrasında da medyan −%7.4. Eğitimdeki 13 olayda (2022) tablo tersine dönüyor (ikinci aralık +%14, futures delistlerde squeeze), fakat örneklem çok küçük.

## Kontrol: aynı token, 28 gün önce

| Dönem | Olay ort. | Olay medyan | Kontrol ort. | Kontrol medyan | Kontrol t |
|---|---|---|---|---|---|
| Test 2024–26 | +4.75% | +5.04% | −1.51% | −0.66% | −1.35 |
| 2024 | +2.66% | +0.79% | −0.14% | −0.81% | +0.21 |
| 2025 | +6.73% | +10.26% | −0.55% | −0.01% | +0.41 |
| 2026 | +4.47% | +2.93% | −2.50% | −0.88% | −1.69 |

Bu tokenleri rastgele bir günde BTC'ye karşı short etmek kazandırmıyor. Kazanç duyuru anına bağlı. Eşleşmiş fark testte +%6.5/olay, t 4.8. Aynı duyurudaki tokenler birbirine bağlı olduğu için bu t şişkindir.

## Portföy (130 USDT, olay başı bakiyenin 1/5'i, ≤5 eşzamanlı, saatlik piyasa değeri)

| Dönem | Alınan | Atlanan | Son bakiye | Yıllık getiri | En büyük düşüş |
|---|---|---|---|---|---|
| Eğitim | 10 | 0 | 112.7 | −3.5% | 19.9% |
| Test | 207 | 20 | 703.8 | +77.0% | **39.9%** |

## Çıta (ana ayar, test)

| Şart | Sonuç | Değer |
|---|---|---|
| Ortalama net > 0 ve medyan > 0 | GEÇTİ | +4.75% / +5.04% |
| t ≥ 2 (duyurular üzerinden) | **KALDI** | +1.58 (81 duyuru) |
| 2024, 2025, 2026 her biri > 0 | GEÇTİ | +2.66% / +6.73% / +4.47% |
| Test olay ≥ 25 | GEÇTİ | 227 |
| Portföy yıllık > 0 ve düşüş < %25 | **KALDI** | +77.0% / 39.9% |
| En büyük olay çıkınca ortalama > 0 | GEÇTİ | +4.44% (GUA çıktı) |
| Stres maliyet | kırılgan değil | +4.47% |

**Sonuç: ÇITAYI GEÇMEDİ.**

En kötü test olayları: ALPACA −%114 (2025-04, delist sonrası squeeze), SLERF −%82, HFT −%41, TANSSI −%40, LEVER −%40. Hepsi stopla kapandı.
En iyi test olayları: GUA +%76 ve LYN +%40 (ikisi de veri sonu, ~13 saat), NEIROETH +%56, LINA +%48, TROY +%41.

## Zayıf yanlar

- **Eğitim yok denecek kadar az:** 10 olay. Etki pratikte sadece 2024–26'da görülüyor, ki izleme etiketinin var olduğu ve delist sıklığının arttığı dönem bu. Bu dönem rejimi değişirse (ör. Binance duyuru akışını değiştirirse) etki kaybolabilir.
- **Kuyruk riski:** Delist haberinden sonra bazı tokenlerde %100'ü aşan squeeze'ler var. Saatlik stop bunları yakalayamıyor; düşüşün %40'a çıkmasının sebebi bu. Olay başı 1/5 bakiye bile fazla geliyor.
- **Uygulanabilirlik:**
  - 130 USDT ile olay başı ~26 USDT oluyor. BTCUSDT bacağı Binance'in en küçük emrinin (50–100 USDT) altında kalıyor, yani koruma pratikte açılamıyor. Korumasız sürüm de benzer çıktı: test +%5.3, ama BTC riski taşıyor.
  - Delist edilen perp'lerde Binance yeni pozisyonu kısıtlayabiliyor ("reduce-only"), kaldıracı düşürebiliyor ve funding çok uç değerlere çıkabiliyor (funding dahil edildi, kısıtlar edilmedi).
  - Duyurudan 5 dakika sonra işlem için duyuruyu saniyeler içinde yakalayan bir bot gerekir. btc_market.py şu an duyuruları dakikalar seviyesinde kontrol ediyor.
- **Kümelenme:** İzleme etiketi duyuruları 5–10 tokeni aynı anda kapsıyor. 227 olay aslında 81 bağımsız duyuru; t bu yüzden düşük.
- **Zaman damgası:** releaseDate'in gerçek yayın anı olduğu varsayıldı. Teşhisteki ilk 5 dakikadaki sert düşüş bu varsayımı destekliyor.
- **İkincil ızgaradaki daha iyi sonuçlar (72 s / 7 g, t 2.5–2.7) sonradan seçilemez.** Daha uzun tutma, squeeze kuyruğuna daha uzun süre açık kalmak da demek.
- **Kontrol grubu sonradan eklendi:** Tek bir kontrol penceresi (T−28 g) kullanıldı.

## Öneri

Gerçek parayla kullanılmamalı. İstenirse bu kural (5 dk / 24 s, korumasız veya korumalı) **sanal hesapta ileri test** edilebilir ve önceden sabit bir çıtayla 6–12 ay izlenebilir. Ön kayıt için olası çıta: ≥ 30 yeni olay, ortalama > 0, duyuru t ≥ 1.5. Olay başı boyut 1/10 bakiyeye düşürülmeli. Kanıt değil, aday.

**Bilgi amaçlıdır; yatırım tavsiyesi değildir.**
