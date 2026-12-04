# Araştırma raporu: günde ≥10 işlem yapan kârlı bir BTCUSDT sistemi var mı? (4 Aralık 2026)

> Bilgi amaçlıdır, yatırım tavsiyesi değildir. Geçmiş sonuç geleceği garanti etmez.

## 1. Karar

**Kârlı aday bulunamadı.** Dört yıllık Binance USDⓈ-M 1m verisinde (Aralık 2022 – Aralık 2026) üç yeni hipotez denendi: aşırı hareketin tersine işlem (tasfiye dalgası vekili), maker emirle kısa vadeli ortalamaya dönüş ve emir akışı momentumu. Toplam 324 kural varyantı test edildi; maker hipotezi ikinci bir maliyet senaryosuyla da çalıştırıldı, böylece 468 değerlendirme yapıldı.

- **Hiçbiri başarı çıtasını geçmedi.** Hiçbir varyant ne 4 yılın hepsinde ne de örneklem dışında (Y2–Y4) net pozitif çıktı.
- **Komisyondan önce de kenar yok.** Günde 10'dan fazla işlem yapan bütün varyantlarda brüt kenar işlem başına yaklaşık 0 ± 1 bp. Buna karşılık işlem başı maliyet 8–12 bp.
- **130 USDT simülasyonu:** günde 10'dan fazla işlem yapan her varyant her yıl hesabı sıfırlıyor.

Beklenen getiri aralığı ve en büyük düşüş verilemiyor, çünkü öyle bir sistem yok.

Ayrıca, bugüne kadar "kârlı" sayılan filtreli 4h/1h swing sistemi de dört yılda istatistiksel olarak sıfırdan ayırt edilemiyor:

- 25 işlem, toplam +3.3R, t ≈ 0.5.
- Kazancın çoğu en iyi iki işlemden geliyor.
- Risk ajanı bu sonucu reddetti.

Önerimiz: gerçek parayla otomatik işlem açmayın. Bölüm 6'da en yakın alternatifler var.

## 2. Hipotez tablosu

Ortak kurallar:
- **Veri:** BTCUSDT perp 1m mumları (2.105.280 mum, boşluk yok) ve gerçek fonlama oranları.
- **Yıllar:**
  - Y1 (2022-12→2023-12): BTC 16.880 → 39.980, yükseliş.
  - Y2 (2023-12→2024-12): 39.980 → 95.913, güçlü yükseliş.
  - Y3 (2024-12→2025-12): 95.913 → 93.377, yatay.
  - Y4 (2025-12→2026-12): 93.377 → 52.825, düşüş.
- **Örneklem içi / dışı:** parametreler yalnız Y1'e bakılarak seçildi; Y2–Y4 bunlara dokunulmadan test edildi.
- **Maliyet (bacak başına):**
  - Piyasa emri: taker %0.05 + 1 bp kayma.
  - Stop: taker %0.05 + 3 bp kayma.
  - Limit emir: maker %0.02 + 1 bp ters seçilim cezası.
- **Limit emir dolumu:** fiyat seviyeyi en az 1 tick geçmeli. Değmesi yetmez.
- Aynı mumda hem stop hem hedef görüldüyse önce stop sayıldı.
- Pozisyon açıkken geçen her fonlama anında gerçek oran uygulandı.
- Dönem sonunda açık pozisyon son fiyattan kapatıldı.
- **130$ simülasyonu:** her yıl 130 USDT ile başlanır; işlem büyüklüğü max(100 USDT, bakiye); likidasyon en kötü ters harekete (MAE) göre kontrol edildi. 💀, hesabın bittiği anlamına gelir.

| Hipotez (varyant sayısı) | Seçilen varyant | İşlem/gün | İsabet | PF | Ort. net / maliyet (bp) | Y1 / Y2 / Y3 / Y4 net % | Örneklem dışı (Y2–Y4) % | 130$ sim (Y1/Y2/Y3/Y4) | Geçen | Risk ajanı |
|---|---|---:|---:|---:|---:|---|---:|---|---:|---|
| **H1** Aşırı hareketin tersine işlem / tasfiye vekili (120) | Y1'de en iyi: 5m, 6 mum, k5, hacim+akış filtresi, taker, 60 dk | 0.1 | %49 | 0.78 | −6.9 / 12.0 | +9.9 / −4.9 / −11.8 / −6.3 | −22.9 | 143 / 124 / 115 / 122 | 0 | Ret (seyrek; Y1'deki artı tesadüf) |
| H1, ≥10/gün içinde en iyi | 1m, 1 mum, k2, filtresiz, maker, 60 dk | 11.9 | %41 | 0.59 | −9.6 / 9.0 | −400 / −407 / −440 / −415 | −1261 | 💀/💀/💀/💀 | | Ret |
| **H2** Maker ile ortalamaya dönüş, BTCUSDT (144) | Y1'de en iyi: x8, N15, 5 dk, stopsuz, ER<0.3 | 4.4 | %36 | 0.45 | −7.5 / 8.7 | −155 / −79 / −103 / −152 | −334 | 💀/47/23/💀 | 0 | Ret |
| H2, ≥10/gün içinde en iyi | x8, N60, 60 dk, stopsuz | 10.5 | %50 | 0.64 | −7.6 / 7.8 | −283 / −248 / −303 / −330 | −881 | 💀/💀/💀/💀 | | Ret |
| H2b Aynı kural, BTCUSDC maliyetiyle (maker %0) (144) | x8, N60, 60 dk (≥10/gün) | 10.5 | %53 | 0.79 | −4.2 / 4.5 | −143 / −122 / −178 / −201 | −501 | 💀/💀/💀/💀 | 0 | Ret |
| **H3** Emir akışı (taker dengesizliği) momentumu (60) | L1, q0.98, 15 mumluk kırılım, 5 dk | 9.5 | %4 | 0.03 | −12.0 / 12.0 | −443 / −280 / −471 / −461 | −1211 | 💀/💀/💀/💀 | 0 | Ret |
| **H5** Mevcut swing 4h/1h, canlı filtreler (karşılaştırma) | btc_config.json olduğu gibi | 0.017 (yılda ~6) | %40 | 1.27 | R cinsinden | −0.0R / −0.3R / +2.8R / +0.9R | +3.4R | 129.5 (bot kuralıyla 18 işlem atlandı) | — | **Ret: istatistiksel olarak sıfır** |
| H5, filtresiz | | 0.18 | %38 | 1.01 | | +3.7R / +0.3R / +4.0R / −7.2R | −2.9R | | — | Ret |

Tablodaki tüm sayılar aşağıdaki scriptlerin çıktısıdır.
- **Net % sütunları:** işlem getirilerinin bileşiksiz toplamı, notional'e göre. Örneğin −400 %, bakiyenin 1x ile defalarca kaybedilmesi demek.
- **Başarı çıtası:** günde ≥10 işlem; her yıl ve örneklem dışında net pozitif; PF ≥ 1.2; işlem başı ortalama net kâr ≥ işlem başı maliyetin yarısı; batma yok.

**Risk ajanının kontrolleri:**
- Yıl başında alıp yıl sonunda satma testi BTC fiyat değişimiyle birebir tuttu; fonlama işareti doğru.
- Kontrol edilen 10 varyantta net = brüt − maliyet − fonlama eşitliği sağlanıyor.
- İleriye bakma (look-ahead) hatası bulunamadı. H1 girişleri 1 dakika geciktirildiğinde brüt değişmiyor.
- Sentetik rastgele yürüyüş verisinde H1 ve H3 sahte bir kenar üretmedi.
- **Brüt kenar (bp/işlem, parantez içi standart hata):**
  - H1, ≥10/gün: −0.55 (0.44)
  - H2, Y1'de seçilen: +1.20 (0.38). Anlamlı ama maliyetin yalnızca ~1/7'si.
  - H3: +0.04 (0.06)
- **H5:**
  - Bootstrap'te 4 yıllık toplamın ≤0 olma olasılığı 0.31; %95 aralık −8.8R … +16.4R.
  - En iyi işlem çıkarılınca +1.1R, en iyi iki işlem çıkarılınca −1.0R kalıyor.
  - Filtreler tek tek düz. Eşikler oynatılınca sonuç kırılıyor: taker 0.5 → −0.05R, taker 0.6 → 1 işlem.
  - Önceki spot verili testte "son 365 gün +5.3R, 13 işlem" çıkmıştı. Futures verisiyle Y4'te 6 işlem ve +0.9R. Pencere de biraz farklı, ama sonuç veri kaynağına duyarlı.
  - Filtreler Y4'e bakılarak seçildi; Y4 örneklem içi.

**Deneme sayısı ve şans:**
- 324 kural ve 468 değerlendirmede Y1'de pozitif çıkan az sayıda varyant vardı: H1'de 120'de 7, hepsi günde 0.1–0.4 işlemli. Bunların hiçbiri Y2–Y4'te tutmadı. Bu kadar çok denemede birkaçının şansla pozitif çıkması beklenir.
- Hiçbir yeni varyant 4 yılın hepsinde pozitif değil.

## 3. Kenar nereden gelebilirdi ve neden yok?

- **H1, tasfiye dalgası:** zorunlu satışlar fiyatı aşırı iter, sonra kısmi geri dönüş olur; para kaybeden taraf likide olanlardır. Gerçekte:
  - Volatiliteye göre ölçeklenmiş aşırı hareketlerden sonra 15–240 dakikada maliyeti karşılayacak bir geri dönüş yok.
  - Büyük, gerçek tasfiye dalgaları yılda birkaç kez olur, günde 10 kez değil.
  - Literatür sıçramaların devam da edebildiğini ve dalgada likiditenin bozulduğunu (kaymanın arttığını) gösteriyor.
- **H2, maker:** kenar yön tahmininden değil, sabırsız taker'lara likidite sağlamaktan gelir. Gerçekte:
  - Dolan limit emirler sistematik olarak ters seçilir: fiyat dolumdan sonra aleyhe gider.
  - Brüt +1 bp ancak var. Bu, BTCUSDT maker maliyetinin (2+2 bp + ters seçilim) altında.
  - %0 maker'lı BTCUSDC'de bile net negatif.
  - 1m mumla dolum modeli iyimser, çünkü kuyruk önceliği bilinmiyor. Gerçek sonuç muhtemelen daha kötü.
- **H3, emir akışı:** taker dengesizliği fiyatla eş zamanlı hareket ediyor, ileriye dönük tahmin gücü yok (±0.2 bp).
- **Genel kural:** taker ile gidiş-dönüş ~12 bp, maker ile ~6–9 bp. Bu eşik ancak dakikalar-saatler ölçeğinde güvenilir bir yön kenarıyla aşılabilir. Bu veride, bu 3 aile içinde böyle bir kenar bulunamadı.

## 4. Araştırma bulguları (kaynaklı)

- **Ücretler.** Binance USDⓈ-M VIP0: maker %0.02, taker %0.05; BNB ile ödemede %10 indirim. Kaynak: [Binance SSS](https://www.binance.com/en/support/faq/360033544231), "Updated 2026-05-01".
  - **USDC-M (BTCUSDC):** maker %0, taker %0.04; 2025-12-10'dan "until further notice". Kaynak: [duyuru](https://www.binance.com/en/support/announcement/03180947641b414ebcb9a6c407fe80e2), son güncelleme 2026-03-29. Bugün hâlâ geçerli olduğu doğrulanmadı.
  - **Likidite sağlayıcı (rebate) programı:** haftalık maker hacminde tüm USDⓈ-M hacminin ≥%0.10'u gerekiyor. Bu, 130 USDT için erişilemez. Kaynak: [duyuru](https://www.binance.com/en/support/announcement/a0268fbc13fd487a9ec9744a1a42480c).
- **BTCUSDT kuralları (canlı `exchangeInfo`, 2026-12-04, araştırma ajanının okuması):**
  - tick 0.10, min miktar 0.001.
  - **MIN_NOTIONAL 50 USDT.** CLAUDE.md'de ~100 yazıyor; kullanıcı doğrulayabilir. Simülasyonlarda temkinli olarak 100 kullanıldı.
  - Fonlama 8 saatte bir (00/08/16 UTC).
  - Spread 1 tick (~0.2 bp); 100–500 USDT'lik piyasa emri tepede dolar.
- **Albers vd., "The Market Maker's Dilemma"** ([arXiv 2502.18625](https://arxiv.org/html/2502.18625v2), Kasım 2025). Binance BTC perp'te canlı ~400 bin emir:
  - Dengesizlik yönünde işlem brüt ~+1 bp, net −1.96 bp. Bu, en iyi ücret kademesinde bile böyle.
  - Pasif varyantlar ~−0.45 bp.
  - Tepede sade kotasyon 3.3 günde ~%60 kaybetti.
  - Dolum olasılığı ile dolum sonrası getiri ters ilişkili.
- **Kim & Hansen, "The Quarter-Hour Effect"** ([arXiv 2607.09426](https://arxiv.org/abs/2607.09426), Temmuz 2026): çeyrek saat başı patlamaları gerçek, ama işlem başı ~0.5 bp brüt. Fonlama saatleri çıkarıldığında da etki sürüyor.
- **De Nicola, "On the Intraday Behavior of Bitcoin"** ([Ledger, 2021](https://ledger.pitt.edu/ojs/ledger/article/view/213)): 1–4 saatte negatif otokorelasyon var, büyük hareketler daha çok geri döner. Maliyet ve bp verilmemiş. Bu çalışmanın H1 testi bunun ücret sonrası işe yaramadığını gösterdi.
- **Saef vd.** ([arXiv 2110.09429](https://arxiv.org/abs/2110.09429), 2021): gün içi sıçramalar kümelenir ve gün sonu getiriyi etkiler. Körlemesine sıçramanın tersine işlem açmaya karşı kanıt.
- **Lim** ([JFDA 2026](https://journals.lincoln.ac.nz/index.php/JFDA/article/download/1395/965/3881)): 10 Ekim 2025 tasfiye dalgasında likidite bozulması spread'in gösterdiğinden büyük.
- Ücret sonrası, yıl yıl pozitif sonuç veren, günde ≥10 işlemli bağımsız bir BTC backtesti bulunamadı.
- **Fonlama:**
  - BTCUSDT ortalaması 2026-06 → 12 arasında ~+%0.005 / 8 saat (yıllık ~%5.5, araştırma ajanının tahmini).
  - 2026 başında 67 gün negatif seyretti ([The Block / Sygnum, 2026-11-19](https://theblock.co/news/markets/2026-11-19-sygnum-bitcoin-carry-trades-beating-treasury-bills-2027-443547)).

## 5. Önceki başarısız denemelerden farkı

Önceki ~400 kombinasyon şunlardı: sabit $ hedefli scalp, Bollinger v1/v2, 1$ net hedef, 1h/15m scalp. Bunlar fiyatın banda değmesine ya da sabit dolar hedefe dayanıyordu ve değmeyi dolum sayıyordu. Bu turda farklı olanlar:

- **(a)** Volatiliteye göre ölçeklenmiş eşikler; hacim ve taker akışı teyidi; zamanla çıkış.
- **(b)** Maker ile giriş ve çıkış, ayrıca %0 maker'lı BTCUSDC senaryosu. Dolum için seviyenin 1 tick geçilmesi şartı ve ters seçilim cezası.
- **(c)** Emir akışı sinyali. Daha önce sadece filtre olarak kullanılmıştı.
- **(d)** Gerçek fonlama, 4 ayrı rejim yılı ve Y1'de seçip Y2–Y4'te test.
- **(e)** Swing sistemi ilk kez 4 yılda test edildi ve önceki "kârlı" sonucu tutmadı.

Sonuç önceki dersi güçlendiriyor: brüt kenar ~0 olduğu için emir türü, filtre ve eşikle oynamak sonucu değiştirmiyor.

## 6. Sonraki adım: alternatif öneri

Çıtayı geçen aday olmadığı için `btc_signals.py` / `btc_trader.py` entegrasyon planı yazılmadı. Hedefe en yakın, dürüst seçenekler:

1. **Gerçek parayla otomatik yüksek frekanslı işlem yok.** Kanıt, günde 10'dan fazla işlemin 130 USDT'yi aylar içinde sıfırlayacağını gösteriyor. 💀 hücrelerinin hepsi aynı yılın içinde.
2. **Swing botu da şimdilik sadece testnet'te kalsın.** 4 yıllık sonuç sıfırdan ayırt edilemiyor; yılda ~6 işlem var. 130 USDT'de %1 risk ve min emir şartı yüzünden 4 yıldaki 25 işlemin 18'i açılamazdı. Bu, `btc_trader.py`'nin "bakiye çok küçük" uyarısıyla tutarlı. Testnet, botun gerçek API'yle çalıştığını doğrulamak için hâlâ değerli; para kazandırdığına dair kanıt değil.
3. **"Çok işlem" isteği için öneri:** testnet'te (sahte para) yüksek frekanslı bir varyantı canlı çalıştırıp ücretlerin bakiyeyi nasıl erittiğini görmek. Tablodaki 💀 sonuçların canlı gösterimi olur, gerçek risk olmaz.
4. **Kanıtlanmış pozitif tek getiri kaynağı:** düşük frekanslı fonlama (cash-and-carry).
   - Spot BTC al + aynı miktar perp short. Yıllık ~%5 civarı, fonlamanın işaretine bağlı.
   - 2026 başında 67 gün negatifti; o dönem zarar yazar.
   - İki bacak sermaye ister ve işlem sayısı çok düşüktür. 130 USDT ile min emir şartı yüzünden pratik değil.
   - Bu raporda backtest edilmedi.
5. Kullanıcı isterse araştırılabilecek ama bu çalışmada kanıt bulunmayanlar:
   - Haftalarca tutan trend takibi (çok coinli Donchian; kullanıcı sadece BTC istiyor).
   - Büyük tasfiye günlerinde (yılda birkaç kez) manuel karar.

## 7. Yeniden üretim

```
python btc_hf_lib.py           # veriyi indirir (.cache_hf/, ~8 dk, fapi -> sadece Türkiye'den)
python btc_hf_fade.py          # H1, 120 varyant (~20 sn)
python btc_hf_maker.py         # H2, 144 varyant x 2 maliyet (~5 dk)
python btc_hf_flow.py          # H3, 60 varyant
python btc_swing_multiyear.py  # H5, swing 4 yıl + 130$ simülasyonu
```

Windows konsolunda `PYTHONIOENCODING=utf-8` gerekebilir.

**Ekip:** 2 araştırma ajanı (literatür; ücret ve piyasa yapısı), 3 backtest mühendisi (H1, H2, H3+H5) ve 1 risk ajanı. CEO ortak altyapıyı (`btc_hf_lib.py`) yazdı ve hipotezleri seçti.

**Doğrulanamayanlar:**
- BTCUSDC %0 maker promosyonunun bugün hâlâ geçerli olup olmadığı.
- En düşük kademe bakım teminatı oranı. Simülasyonda %0.4 varsayıldı.
- MIN_NOTIONAL'ın 50 mü 100 mü olduğu. Kullanıcının hesabında kontrol edilmeli.
- Gerçek kuyruk önceliği ve dolum oranı. 1m mumla modellenemez; maker sonuçları iyimser.

> Bilgi amaçlıdır, yatırım tavsiyesi değildir.
