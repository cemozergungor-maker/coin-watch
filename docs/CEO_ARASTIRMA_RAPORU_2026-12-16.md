# CEO araştırma raporu: kripto için kazandıran strateji arayışı (16 Aralık 2026)

> **Bilgi amaçlıdır, yatırım tavsiyesi değildir.** Hiçbir hesaba giriş yapılmadı, işlem açılmadı, form gönderilmedi.

## 1. Yönetici özeti

**Maliyet sonrası ve örneklem dışında kazandıran, depodaki çıtayı geçen bir strateji bulunamadı.**

- 5 araştırma ekibi 34 öneri getirdi. Bunlar birleştirilince 15 ayrı fikir kaldı. 3'ü backtest edildi, **3'ü de ön kayıtlı çıtayı geçmedi.**
- İki olay güdümlü fikir ilk kez anlamlı ama kanıtlanmamış bir **ham etki** gösterdi:
  1. **Delist / izleme etiketi duyurusu sonrası short:** test 2024–26'da olay başı +%4.75 net, 3 yılın 3'ü pozitif. Aynı tokenler rastgele bir günde short edildiğinde (kontrol) −%1.5. Ama t 1.58 (<2) ve portföy düşüşü %40 (>%25). **Depodaki en ilginç yeni aday bu.**
  2. **Yeni perp listelemesi sonrası short:** 12 ayarın 12'si testte olay başı pozitif. Ama aylık t 0.64, düşüş %49. Yalnız kripto token'larda 2026 negatif, yani etki eriyor.
- **CTREND (geniş evrende kesitsel trend):** net biçimde elendi. Eğitimde 8 ayarın hiçbiri pozitif değil. 130 USDT ile uygulanabilen sürüm testte yıllık %−40.
- Depodaki tek kıl payı aday hâlâ **Donchian 20/10 long-only günlük portföy** (`docs/PRO_STRATEJI_TESTI.md`).
- Hiçbir aday "günde onlarca işlem" profiline uymuyor. Bulunanların hepsi ayda birkaç ile birkaç düzine olay. Yüksek frekans tarafı depoda zaten kapandı (maliyet > kenar).
- **130 USDT ile pratik engel:** iki olay stratejisinin BTC koruma bacağı, BTCUSDT minimum emrinin (50–100 USDT) altında kalıyor. Korumasız sürüm ise BTC riski taşıyor.

## 2. Ekip ve taranan kaynaklar

| Ekip | Taranan kaynak türü | Kaynak sayısı (yaklaşık) | Öneri |
|---|---|---|---|
| Akademik | Hakemli dergiler (JF, JFQA, RFS), BIS, NY Fed, arXiv q-fin, SSRN, Springer | ~25 | 6 |
| Pratisyen | Concretum, Quantpedia, CXO Advisory, Alpha Architect, Robot Wealth, Keyrock, Deribit Insights, Kaggle/G-Research | ~20 | 7 |
| Sosyal medya | X/Twitter, Reddit r/algotrading, TradingView, YouTube, dev.to, Ekşi Sözlük, Technopat | ~20 | 6 |
| Yapısal kenarlar | Borsa ürünleri (Earn, Dual Investment, Launchpool), vadeli/opsiyon yapısı, FRL/BIS çalışmaları | ~20 | 8 |
| On-chain ve duygu | Coin Metrics, DefiLlama, alternative.me, Glassnode/CryptoQuant (ücretli kısmı okunamadı), BGeometrics, Santiment | ~25 | 7 |
| Backtest uzmanları (3) | data.binance.vision arşivi (1m/1d mum, funding), Binance CMS duyuruları | — | 3 test |

Ücretsiz veri erişimi denendi. Coin Metrics community API, DefiLlama ve alternative.me çalışıyor. Glassnode, CryptoQuant, Santiment, Tokenomist ve opsiyon IV geçmişi ücretli.

Önemli bir dış bulgu: BGeometrics ~6.800 on-chain kuralı dürüst bir örneklem dışı tasarımla test etmiş. Yayımlanan 5 kuralın hiçbiri şans çıtasını geçmemiş ve basit "BTC > MA50" kuralı çoğunu yakalamış. Bu, depodaki "işe yarayan tek şey trend yönünde kırılım" sonucuyla tutarlı.

## 3. Tüm adaylar ve karar

Kredibilite 1–3 arası (3 = en güçlü kanıt). Öneri sayısı, fikri kaç ekibin bağımsız olarak getirdiğini gösterir.

| # | Fikir | Öneren | Kredibilite | Karar | Neden |
|---|---|---|---|---|---|
| 1 | Yeni perp listelemesi sonrası short (BTC korumalı) | 4 ekip | 3 | **Test edildi → geçmedi** | Bkz. bölüm 4.1 |
| 2 | CTREND: 28 göstergeden öğrenilmiş haftalık kesitsel trend, 50/100 coin | 2 | 2–3 | **Test edildi → geçmedi** | Bkz. bölüm 4.2 |
| 3 | Delist / izleme etiketi duyurusu sonrası short | 3 | 2–3 | **Test edildi → geçmedi (aday)** | Bkz. bölüm 4.3 |
| 4 | Token kilit açılımı (unlock) öncesi short | 4 | 2–3 | Elendi (yedek) | Ücretsiz ve eksiksiz geçmiş takvim yok (Tokenomist ücretli). Kanıt satıcı kaynaklı (Keyrock). Tek bağımsız test (MEXC) maliyet sonrası kenar bulmamış. |
| 5 | Donchian topluluğu + oynaklık hedefleme (Zarattini 2025) | 1 | 3 | Ayrı sağlamlık testi önerildi | Yeni mekanizma değil; depodaki tek adayın sağlamlaştırılmış hali. |
| 6 | Çeyreklik vadeli kontratla cash-and-carry | 1 | 3 | Elendi (yedek) | Perp fonlama arbitrajı zaten çıtayı geçmedi (~%3/yıl). 130 USDT'de sadece ETH bacağı mümkün. Getiri USDT faizine yakın. |
| 7 | HODLer Airdrop / Launchpool + perp hedge | 1 | 3 | Elendi | Toplam katılım yayımlanmıyor, getiri yalnız Binance beyanı. Güvenilir backtest yapılamaz. Türkiye'de ürün erişimi belirsiz. |
| 8 | Hyperliquid–Binance funding farkı | 1 | 2 | Elendi | HL verisi 2023'te başlıyor, eğitim dönemi yok. Kaynaklar blog. DEX ve köprü riski var. |
| 9 | Opsiyon fikirleri: RR çarpıklığı, haftalık strangle, covered call / Dual Investment, vade saati | 3 | 2–3 | Elendi | Geçmiş IV/OI verisi ücretli. Min emir 0.01 BTC, yani 130 USDT'yi aşıyor. Vade saati etkisi birkaç bp, HF tuzağıyla aynı. |
| 10 | On-chain: borsa net akışı, MVRV, stablecoin arz büyümesi | 1–2 | 2 | Elendi | BGeometrics testinde MA50'yi ancak geçiyor ya da geçemiyor, yani gizli momentum. Donchian / BTC>MA testleriyle örtüşüyor. |
| 11 | Korku-Açgözlülük uç korkuda long | 2 | 2 | Elendi | RSI ailesine benziyor (o fikir kapandı). 2018'den beri bağımsız epizot 5–8, istatistik gücü yok. |
| 12 | USDT/ETH borsa girişi (saatlik) | 2 | 1–2 | Elendi | Veri ücretli. 1–4 saat ufukta depodaki HF sonucu (maliyet kenarı yiyor) geçerli. |
| 13 | ABD spot ETF akışı | 1 | 1.5 | Elendi | Veri Ocak 2024'te başlıyor, eğitim/test bölmesi imkânsız. Akış fiyatı takip ediyor (DWF: r 0.03–0.09). |
| 14 | Google Trends dikkat şoku; Santiment hype short | 2 | 2 | Elendi | 2018 sonrası doğrulanmamış, veri gürültülü/ücretli, kaynak satıcı. Momentumla örtüşüyor. |
| 15 | Takvim: ay dönümü, tatil öncesi, MAX(10) gece seansı | 3 | 1–2 | Elendi | Depodaki hafta sonu ve saat bloğu testleri gibi şans olma ihtimali yüksek. Kanıt veri madenciliğiyle seçilmiş. |

Ekiplerin kendi taramalarında elediği fikirler (aday yapılmadı): 21–23 UTC saat etkisi (depoda R2b'de zaten negatif), grid botları (H2 maker testiyle aynı mekanizma), max pain, FOMC öncesi sürüklenme, USDT basımı, listeleme duyurusunda long (saniyeler içinde fiyatlanıyor), CME boşluğu (CME Mayıs 2026'dan beri 7/24), stablecoin depeg alımı (yılda 0–1 olay), likidasyon haritası, Kimchi primi, Hash Ribbons, viral TradingView/YouTube stratejileri (yeniden kurulduğunda yazı tura).

## 4. Backtest sonuçları

Ortak kurallar: komisyon %0.05 + kayma %0.01 her bacakta, gerçek funding, delist edilen coinler dahil (hayatta kalma yanlılığı yok), eğitim 2020–23 / test 2024–26, şartname ve çıta sonuç görülmeden betiğin başına yazıldı.

### 4.1 Yeni perp listelemesi sonrası short (`btc_new_listing_short_backtest.py`, `docs/NEW_LISTING_SHORT_TESTI.md`)

- **Seçilen ayar:** korumalı, D=3, H=30 (eğitimde t en yüksek, 4.41). Listelemeden 3 gün sonraki kapanışta token short ve aynı notional BTC long, 30 gün tutulur.
- **Eğitim:** 249 olay, ortalama +%10.6, medyan +%18.8.
- **Test:** 651 olay, ortalama +%3.83, medyan +%10.9, olay bazlı t 2.25, **aylık t 0.64**. Test aylarının 16/34'ü pozitif.
- **Yıllar:** 2024 +%8.1, 2025 +%5.8, 2026 +%0.4. Her yıl azalıyor.
- **Portföy (130 USDT, 8 yer):** yıllık +%37, Sharpe 0.81, **düşüş %49**.
- **Kuyruk:** testte 40 olayda gün içi +%100 yükseliş oldu (1x short tasfiyesi). En kötü olay −%245.
- **Yalnız kripto (şartname dışı):** 2026 −%2.5, düşüş %71. 2026'daki pozitiflik hisse/emtia perp'lerinden geliyor.
- **Çıta: 9/11, geçmedi** (aylık t ve düşüş).

### 4.2 CTREND geniş evren (`btc_ctrend_wide_backtest.py`, `docs/CTREND_WIDE_TESTI.md`)

- **Seçilen ayar:** N=100, C, long-short. Eğitimde 8 ayarın en az kötüsüydü (Sharpe −0.05); hiçbiri pozitif değildi.
- **Test:** yıllık %+7.8, Sharpe 0.45, haftalık t 0.77. %0.20 maliyetle %−1.9, yani kırılgan.
- **Yıllar:** 2024 %−16.9, 2025 %+49.3, 2026 %+0.5.
- **130 USDT sürümü (N=50 LO):** yıllık %−39.9, eşit ağırlıklı al-tuttan farkı yok.
- Elastic net lambda'yı en yüksek değerde seçti, yani 28 sinyal ayrılmış bloklarda hiçbir şey tahmin etmedi. CTREND, 2 haftalık momentumun gerisinde kaldı (korelasyon 0.80–0.89).
- **Çıta: 0/8 ayar geçti. Fikir kapandı.**

### 4.3 Delist / izleme etiketi duyurusu sonrası short (`btc_delist_monitoring_short_backtest.py`, `docs/DELIST_MONITORING_SHORT_TESTI.md`)

- **Ana ayar önceden sabit:** duyurudan 5 dk sonra token short, 24 saat tut, BTC korumalı, üç olay türü birleşik.
- **Eğitim:** sadece 10 olay (izleme etiketi 2023-08'de başladı). Bilgi amaçlı: ortalama −%6.3.
- **Test:** 227 olay / 81 duyuru, ortalama +%4.75, medyan +%5.04, isabet %67, **t 1.58**.
- **Yıllar:** 2024 +%2.7, 2025 +%6.7, 2026 +%4.5. Stres maliyetle +%4.47.
- **Teşhis:** hareket ilk 5 dakikada bitmiyor. [T+5dk, T+24s] aralığında BTC'ye göre ortalama −%5.2 ve olayların %68'i negatif.
- **Kontrol (sonradan eklendi):** aynı token 28 gün önce short edildiğinde −%1.5. Eşleşmiş fark +%6.5/olay.
- **Portföy (130 USDT, olay başı 1/5):** yıllık +%77, **düşüş %39.9** (ALPACA −%114, SLERF −%82 squeeze'leri).
- İkincil ızgarada 72 s (t 2.47) ve 7 g (t 2.73) daha güçlü, ama sonradan seçilemez.
- **Çıta: 4/6, geçmedi** (t ve düşüş).

## 5. CEO denetimi: betik ve raporlarda gözüme çarpanlar

Üç betiğin başı ve raporları okundu. **Açık bir ileriye bakma ya da test verisiyle seçim görmedim.** Seçimler eğitimde ya da önceden sabit ana ayarla yapılmış; maliyet ve funding dahil. Yine de şu noktalar sonuçları etkileyebilir:

**Yeni listeleme short'u**
- **Eğitimi şişiren evren:** 2020'deki 78 olayın çoğu XRP, LTC, LINK, ADA gibi eski coinlerin ilk perp'i, yani "yeni token" değil. Eğitimin +%15.8'lik 2020 yılı mekanizmayla ilgisiz.
- **Eğitim getirisinin çoğu BTC bacağından:** +%6.8, token bacağı ise +%4.4. "Korumalı" ayarın seçilmesi kısmen 2020–23 BTC yükselişinin ürünü.
- **Kripto-dışı perp ayrımı bugünkü bilgiyle yapıldı:** exchangeInfo `underlyingType`. Bu ayrım şartname dışı ve sonuçlar görüldükten sonra yapıldı. Ana sonuç değişmiyor, ama ek analiz de kanıt sayılmamalı.
- **Kapanış bazlı stop:** gap'lerde −%100'ün altına kaybettiriyor. Gerçekte izole 1x pozisyon −%100'de tasfiye olurdu. Bu, sonucu biraz kötümser yapar.

**CTREND**
- **Evren nokta-zamanlı kuruldu:** önceki 30 günün medyan hacmi kullanılıyor, ileriye bakma yok. Raporda geçen "2021 sonrası top 100'e giren 468 sembol" sadece betimleyici bir sayı.
- **ENet sürümü fiilen sinyalsiz:** lambda=λmax seçildi, yani bu sürüm aslında bir test değil. Elemeyi C sürümü taşıyor.
- **Seçim kaybedenler arasından yapıldı:** eğitimde hiçbir ayar pozitif değildi, seçilen en az kötüsü. Testteki +%7.8 bu yüzden zaten anlamlı bir kanıt değil.
- **2 haftalık momentum LS (test Sharpe 1.5):** bu bir kıyastı. Sonuç sonradan görüldü ve eğitimde zarardaydı. Bundan aday çıkarılmamalı.

**Delist / izleme etiketi short'u**
- **Perp kapanış tespiti ilk çalıştırmadan sonra eklendi:** düz-mum kuralı. Teknik bir düzeltme ama sonuç görüldükten sonra yapıldı.
- **18 olay "perp girişten <1 saat sonra kapanıyor" diye işlenmedi:** kapanış zamanı arşivden sonradan tespit edildi. Futures delist duyuruları kapanış saatini önceden verdiği için çoğunlukla bilinebilir, ama spot delist / izleme etiketi olaylarında bu bir ileriye bakma kaynağı olabilir. Etkisi büyük olasılıkla küçük (227 olayın yanında 18), yine de bir sonraki sürümde duyuru metnindeki saatle değiştirilmeli.
- **Kontrol grubu ve uzun ufuklar sonradan bakıldı:** destekleyici kanıt olarak değerli, ama çıtaya girmiyor.
- **Etkinin neredeyse tamamı 2024–26'da:** eğitim fiilen yok (10 olay). Yani bu, tek dönemde görülmüş bir etki.
- **Zaman damgası varsayımı:** `releaseDate` gerçek yayın anı kabul edildi. İlk 5 dakikadaki sert hareket bu varsayımı destekliyor.
- **Squeeze riski eksik ölçülüyor:** saatlik stop yüzünden olay başı −%114'e kadar zarar görülüyor. Delist edilen perp'lerdeki reduce-only ve kaldıraç kısıtları modellenmedi.

## 6. Öneri

1. **Gerçek parayla hiçbirini uygulama.** Çıtayı geçen yok.
2. **Delist / izleme etiketi short'unu sanal hesapta ileri test et** (`btc_paper.py` altyapısıyla). Kural ve çıta şimdiden sabitlenmeli:
   - Kural: duyurudan 5 dk sonra token short, 24 s tut, felaket stopu %30.
   - Boyut: olay başı bakiyenin 1/10'u. Korumasız, çünkü BTC bacağı 130 USDT'de açılamıyor; bu ayrıca not edilmeli.
   - Çıta: en az 30 yeni olay, ortalama > 0, duyuru bazlı t ≥ 1.5, 6–12 ay izleme.
   - Gereksinim: `btc_market.py` duyuruları dakikalar seviyesinde okuyor. Giriş zamanı ölçülmeli; gecikme 5 dakikayı aşarsa sonuç ana ayarla karşılaştırılamaz.
3. **Yeni listeleme short'u:** isteğe bağlı olarak yalnız kripto token'larda korumasız ve küçük boyutla sanal teste alınabilir. Ancak 2026'da etkinin tersine döndüğü görülüyor, öncelik düşük.
4. **Donchian 20/10 LO:** depodaki tek kıl payı aday olarak sanal hesapta ileri teste devam etsin. İsteğe bağlı olarak Zarattini tarzı topluluk/oynaklık sürümüyle ön kayıtlı bir sağlamlık testi yapılabilir.
5. **Kapanan fikirler (yeniden denenmemeli):** CTREND, F&G, on-chain değerleme filtreleri, takvim anomalileri, opsiyon satışı (130 USDT ile uygulanamaz).
6. **Beklenti:** 130 USDT ile, maliyet sonrası güvenilir biçimde kazandıran ve günde onlarca işlem açan bir sistem bu araştırmada da bulunamadı. Bulunan kenarlar olay güdümlü, seyrek ve kuyruk riski yüksek.

> **Bilgi amaçlıdır, yatırım tavsiyesi değildir.** Geçmiş backtest sonuçları gelecekteki getiriyi garanti etmez; kaldıraçlı short pozisyonlarda bakiyenin tamamı kaybedilebilir.
