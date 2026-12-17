# CTREND geniş evren testi (50/100 perp, haftalık kesitsel trend skoru): 16 Aralık 2026

Kod: `btc_ctrend_wide_backtest.py`. Kurallar, ızgara ve çıta dosyanın başındaki açıklamada yazılı ve sonuç görülmeden sabitlendi. Makine çıktısı: `.cache_hist/ctrend_wide.log`.

## Özet

- **Seçilen ayar (N=100, C, LS) çıtayı geçmedi.** Testte yıllık %+7.8, Sharpe 0.45 (çıta 0.5), haftalık t 0.77 (çıta 2). %0.20 stres maliyetinde yıllık %−1.9, yani **kırılgan**.
- **8 ayarın hiçbiri çıtayı geçmedi.** Dört long-only (LO) ayarın dördü de testte zararda: yıllık %−40 ile %−58 arası, en büyük düşüş %85–95.
- **130 USDT ile uygulanabilir sürüm (N=50, C, LO) testte yıllık %−39.9, Sharpe −0.31, düşüş %85.** Yıllar: 2024'te +24, 2025'te −39, 2026'da −70. Aynı evrende eşit ağırlıklı long portföyü (EW) ile neredeyse aynı (%−39.7). LO − EW farkının t değeri −0.07, yani bu ayarın EW'ye bir katkısı yok.
- CTREND, basit 2 haftalık kesitsel momentumdan daha fazlasını vermiyor. LO sürümlerinin momentumla korelasyonu 0.80–0.89 ve 8 ayarın 8'inde testteki haftalık fark negatif (t −1.1 ile −2.8 arası).
- Elastic net için çapraz doğrulama lambda'yı en yüksek değerde (λmax) seçti. Yani eğitim döneminde 28 sinyalin hiçbiri bekletilen bloklarda getiriyi tahmin etmedi. Makaledeki "sinyaller birlikte öğrenildiğinde işe yarar" iddiası bu evrende ve bu dönemde tutmuyor.

## Veri ve uygulama

- **Kaynak:** data.binance.vision, USDⓈ-M aylık 1d mumlar ve aylık fundingRate arşivi. Delist edilenler dahil 910 USDT perp sembolü indirildi. Elemelerden sonra panelde 814 sembol kaldı. Tarih aralığı 2020-01-01 → 2026-11-30: arşiv 2020-01'de başlıyor, Aralık 2026'nın aylık dosyası henüz yok. Önbellek `.cache_hist/um1d/`.
- **Doğrulama:** 10 coinlik `.cache_hist/*_15mv` önbelleği günlüğe çevrildi. Kapanışların medyan farkı 0; XRP'de tek bir günde %4.8 fark var. Funding'i sıfır görünen coin-hafta oranı %0.35.
- **Evren:** 2021'den sonra top 100'e en az bir kez giren 468 sembolden 20'si delist edilmiş. Örnekler: LUNA, MATIC, EOS, BZRX, KEEP. Delist olan coin son kapanış fiyatından uzlaşır; LUNA'nın bir haftası −%99.99.
- **Isınma:** 200 günlük geçmiş, evrende en az 10 coin ve 52 haftalık eğim gerekiyor. Bu yüzden ilk tahmin **2021-08-09**, şartnamede beklenen "2021 başı" değil. Eğitimde ~125 hafta var (2021-08 → 2023-12), testte 152 hafta (2024-01 → 2026-11).
- **Evren büyüklüğü:** 2021-08'deki ilk haftalarda 27 coin vardı (N'den az), sonra N=50 ve N=100 doluyor.

### Şartnameden sapmalar (nedenleriyle)

1. **Kripto olmayan perp'ler çıkarıldı.** Binance 2025–26'da hisse/ETF (TSLA, SPY, EWJ, ...), emtia (XAU, XAG, COPPER, NATGAS, CL, BZ), döviz (USDBRL), halka arz öncesi (OPENAI, ANTHROPIC) ve endeks (BTCDOM, DEFI) perp'leri açtı. Şartname yalnızca stablecoin'i dışlıyordu. Görev kripto olduğu için bunlar da çıkarıldı; listesi kodda (`TRADFI`). Çoğunun geçmişi 200 günden kısa olduğundan etkileri zaten küçük.
2. **ENet yorumu.** Makaledeki CS-C-ENet tek değişkenli tahminleri ENet ile birleştirir. Bunun için 52 + 52 hafta ısınma gerekir ve ilk tahmin 2022'ye kayar, eğitim neredeyse kalmaz. Bu yüzden ENet (alpha 0.5) doğrudan 28 sıralı sinyale uygulandı. Model son 52 haftanın havuzlanmış verisiyle, hafta içinde ortalaması çıkarılmış getiri üzerinde kuruldu (CS-ENet). Lambda eğitimde 5 katlı bloklu çapraz doğrulamayla bir kez seçildi. sklearn kurulu olmadığı için çözücü numpy koordinat inişiyle yazıldı.
3. **Testin sonu.** Test 2026-11-30'da bitiyor (aylık arşivin sonu). 2026 yılı 11 aylık.

## Izgara (maliyet %0.06/değişim + gerçek funding; Sharpe haftalık getiriden yıllıklandırıldı)

| Ayar | Eğitim yıllık | Eğitim Sharpe | **Test yıllık** | **Test Sharpe** | Test düşüş | Test t | Stres %0.20 test | 2021* | 2022 | 2023 | 2024 | 2025 | 2026 | Değişim/hafta |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| N=50 C LO (130 USDT sürümü) | %−55.1 | −0.65 | **%−39.9** | **−0.31** | %85 | −0.53 | %−45.6 | %−0.6 | %−90.2 | %+50.2 | %+24.3 | %−38.5 | %−70.3 | 1.34 |
| N=50 C LS | %−23.1 | −1.31 | **%+11.5** | **0.52** | %31 | 0.89 | %+1.1 | %−7.2 | %−32.5 | %−15.1 | %−6.5 | %+58.8 | %−7.5 | 1.34 |
| N=50 ENet LO | %−49.9 | −0.52 | **%−58.0** | **−0.75** | %95 | −1.28 | %−62.2 | %+21.1 | %−88.8 | %+40.0 | %+10.9 | %−67.2 | %−78.1 | 1.42 |
| N=50 ENet LS | %−24.6 | −1.34 | **%−18.5** | **−0.56** | %58 | −0.95 | %−26.4 | %−9.6 | %−20.2 | %−29.4 | %−2.5 | %+27.2 | %−55.6 | 1.39 |
| N=100 C LO | %−34.1 | −0.12 | **%−45.0** | **−0.39** | %88 | −0.67 | %−50.0 | %+2.8 | %−84.1 | %+125.8 | %+4.0 | %−50.4 | %−66.1 | 1.28 |
| **N=100 C LS ⭐ seçilen** | %−1.8 | −0.05 | **%+7.8** | **0.45** | %30 | 0.77 | %−1.9 | %−11.9 | %−2.5 | %+11.4 | %−16.9 | %+49.3 | %+0.5 | 1.29 |
| N=100 ENet LO | %−43.1 | −0.28 | **%−52.4** | **−0.57** | %91 | −0.97 | %−57.2 | %−14.7 | %−85.0 | %+102.5 | %−2.1 | %−68.4 | %−62.8 | 1.43 |
| N=100 ENet LS | %−18.5 | −1.21 | **%−9.8** | **−0.29** | %39 | −0.50 | %−18.7 | %−30.3 | %−12.4 | %+0.3 | %−30.2 | %+24.2 | %−14.7 | 1.42 |
| *Kıyas:* EW N=50 | %+11.0 | 0.58 | %−39.7 | −0.29 | %86 | −0.49 | – | %+267.7 | %−81.9 | %+105.5 | %+27.0 | %−64.8 | %−48.7 | 0.18 |
| *Kıyas:* EW N=100 | %+13.7 | 0.61 | %−44.6 | −0.40 | %88 | −0.68 | – | %+275.3 | %−80.8 | %+103.8 | %+16.5 | %−69.5 | %−49.7 | 0.18 |
| *Kıyas:* 2h momentum N=50 LO | %+0.4 | 0.51 | %−5.9 | 0.39 | %71 | 0.67 | – | %+250.6 | %−87.2 | %+126.1 | %+59.1 | %−35.0 | %−18.9 | 1.12 |
| *Kıyas:* 2h momentum N=50 LS | %−12.7 | −0.17 | %+63.5 | 1.54 | %24 | 2.64 | – | %−21.7 | %−20.8 | %+7.3 | %+34.2 | %+78.0 | %+75.5 | 1.20 |
| *Kıyas:* 2h momentum N=100 LO | %−5.4 | 0.43 | %−32.4 | −0.09 | %85 | −0.16 | – | %+242.3 | %−85.7 | %+72.6 | %+37.6 | %−58.7 | %−43.9 | 1.10 |
| *Kıyas:* 2h momentum N=100 LS | %−20.4 | −0.51 | %+36.0 | 1.41 | %15 | 2.40 | – | %−25.0 | %−26.6 | %−8.4 | %+19.2 | %+49.2 | %+37.7 | 1.16 |
| *Kıyas:* BTC al-tut | %+8.6 | 0.45 | %+12.7 | 0.49 | %52 | 0.83 | – | %+43.0 | %−64.9 | %+154.7 | %+132.4 | %−7.0 | %−34.4 | 0 |

\* CTREND ayarlarında 2021 yalnızca 2021-08'den sonrası (ısınma). Kıyas ayarlarında 2021'in tamamı, bu yüzden 2021 sütunu doğrudan karşılaştırılamaz. "Değişim/hafta" haftalık toplam |Δağırlık| değeridir (1 = portföyün tamamı değişti).

## Seçilen ayar ve çıta

Seçim eğitim Sharpe'ına göre yapıldı: **N=100, C, LS**. Eğitimdeki Sharpe −0.05; bu, sekiz ayarın en az kötüsü demek. Eğitimde de pozitif ayar yok.

| Çıta | Sonuç |
|---|---|
| Test Sharpe ≥ 0.5 | ✗ (0.45) |
| Yıllık getiri > 0 | ✓ (%+7.8) |
| Düşüş < EW (%88) | ✓ (%30) |
| 2024/25/26'nın ≥ 2'si pozitif | ✓ (−16.9 / +49.3 / +0.5) |
| LS: haftalık net t ≥ 2 | ✗ (0.77) |
| Stres %0.20'de pozitif | ✗ (%−1.9) → **kırılgan** |

**Sonuç: çıtayı geçmedi.** Getirinin neredeyse tamamı 2025 yılından geliyor. 2026'daki +0.5 ancak sıfırın üstünde olduğu için "pozitif yıl" sayıldı.

Diğer ayarlar (bilgi için, seçimden bağımsız):
- N=50 C LS testte Sharpe 0.52 verdi. Ama yalnızca 1 test yılı pozitif, t 0.89 ve eğitim Sharpe'ı −1.31. Bu yüzden seçilemez, büyük olasılıkla şans.
- LO ayarlarından hiçbiri EW'den anlamlı biçimde ayrışmıyor. LO − EW t değerleri: −0.07, −2.10, −0.02, −0.91.

## Zayıf yanlar ve dikkat

- **Momentumdan fazlası yok.** CTREND LO, 2 haftalık momentum LO ile 0.80–0.89 korelasyonlu ve testte her ayarda momentumun gerisinde kaldı.
- **2 haftalık momentum LS testte güçlü görünüyor ama aday değil.** Sharpe 1.54 / 1.41, t 2.64 / 2.40. Ancak bu bir kıyas, ızgarada değildi ve eğitimde zarardaydı (Sharpe −0.17 / −0.51). Testteki iyi sonucu sonradan görülüyor. Getiri büyük ölçüde 2024–26'daki altcoin düşüşünde kaybedenleri shortlamaktan geliyor olabilir. Önceki 10 coinlik kesitsel momentum testi de (`docs/CEO_GUNLUK_YUZDE1_RAPORU.md`) tutmamıştı. Denenecekse yeni bir ön kayıtla ve ileri testle denenmeli; şu haliyle kanıt değil.
- **Dönem tek yönlü.** Test dönemi altcoinler için çok kötüydü (EW %−40/yıl). Long-only bir altcoin portföyünün buradan sağ çıkması zaten zordu. Bu, LO sonucunu kısmen açıklıyor ama çıtayı değiştirmiyor: EW'yi de geçemedi.
- **Getiriler kırpılmadı.** Regresyonlar ham haftalık getiriyle kuruldu (+%440'a varan haftalar var), bu yüzden eğimler aykırı değerlere duyarlı. Makale de ham getiri kullanıyor; şartnameye dokunulmadı.
- **Kaymış ağırlık.** Hafta içinde al-tut uygulandığı için ağırlıklar kayıyor. Funding haftanın başındaki ağırlıkla yaklaşık hesaplandı.
- **Gün içi düşüş görülmüyor.** Düşüş haftalık seriden ölçüldü, gün içi daha derin olabilir. Aynı ölçü EW için de kullanıldığından karşılaştırma adil.
- **Uygulanabilirlik.** 130 USDT ile N=50 LO 10 coin × ~13 USDT eder. Çoğu perp'te en küçük emir ~5 USDT, ama BTC/ETH gibi coinler min emrin altında kalır. Bu ayar zaten zararda olduğundan bunun pratik önemi yok.
- **Replikasyon uyarısı doğrulandı.** arXiv 2611.01951 sonucun evrene ve döneme bağlı olduğunu söylüyordu. Bu evrende eğitimde bile pozitif ayar yok; 2023–26 gerçek örneklem dışında da kenar görünmüyor.

## Karar

CTREND fikri bu ön kayıtlı şartnameyle **elendi**. Canlıya veya sanal hesaba eklenmesi önerilmez. Depodaki tek kıl payı aday hâlâ Donchian 20/10 LO.

> Bilgi amaçlıdır, yatırım tavsiyesi değildir.
