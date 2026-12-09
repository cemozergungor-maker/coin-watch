# Günde %1 sorusu: CEO raporu (9 Aralık 2026)

## Karar
**Hayır, bulunamadı.** 10 büyük coinde, 130 USDT ile, her gün işlem yapıp test döneminde (2024–2026) günde ortalama
%1 net kazanan bir sistem yok. Bu tur 2 turda 74 yeni varyant denendi. Projede daha önce ~10.000 kural ve 324
yüksek frekans varyantı denenmişti. Bunların hiçbiri hedefe yaklaşmadı.
- Her gün işlem yapan aileler arasında eğitimde seçilen en iyisi H2 (gün içi ters dönüş). Testte günde **+%0.027**
  kazandı, yani hedefin 37'de biri. Bileşik yıllık getirisi −%0.6, 2026'da −%52.
- Bu sistemle günde %1'e ulaşmak 36x kaldıraç ister. O kaldıraçla 130 USDT 1.25 USDT'ye iniyor ve 53 kez tasfiye oluyor.
- Matematik de aynı sonucu veriyor. Günde ortalama %1'i yılda %50'den büyük düşüş yaşamadan almak için maliyet sonrası yıllık Sharpe **≥4–5** gerekir.
- Hakemli yayınlarda kripto stratejileri maliyet sonrası Sharpe ~1–2 seviyesinde. Bu projede test döneminde görülen en iyi yönlü sonuç ~1 (sonradan seçilmiş).
- Hedefe en yakın sağlam seçenek önceden test edilmiş **BTC spot long + vadeli short fonlama arbitrajı**: yılda **~%+3.4** (günde %0.009),
  test yıllarının üçü de pozitif.
- Bu seçenek hedefin **~110'da biri** ve her gün işlem yapmıyor (yılda 1 aç-kapa). 130 USDT'de 1x short bacak 2024'teki
  2.5 katlık yükselişte teminat eklenmeden tasfiye olurdu (risk ajanı tespiti). Bu yüzden "kanıtlanmış kazanç" değil,
  "küçük ama kırılgan" olarak sınıflandı.
- **Gerçek parayı bu hedefle riske atmayın.**

## Hipotezler (ana çıta: işlemli gün ≥%90, test ort. ≥%1/gün ve medyan > 0, her test yılı +, 130 USDT'de yıllık düşüş ≤%50 ve tasfiye yok, test ≥ eğitim/2, risk onayı)

Maliyet her bacakta %0.07 (taker %0.05 + kayma %0.02), gerçek funding dahil. Eğitim 2020–23, test 2024–2026-12-04.
Seçim yalnız eğitim Sharpe'ıyla yapıldı. Ayrıntılı rakamlar `docs/CEO_GUNLUK_YUZDE1/sonuclar.md` ve `tur2.md` dosyalarında.

| Hipotez (varyant) | Eğitimde seçilen | İşlem/gün | İşlemli gün (test) | Eğitim ort./gün | Test ort. / medyan | Test yılları 2024 / 25 / 26 | 130 USDT 1x (test sonu, yıl içi en büyük düşüş) | %1/gün için kaldıraç | Risk ajanı |
|---|---|---:|---:|---:|---:|---|---|---|---|
| H1 kesitsel momentum/ters dönüş (30) | k=28 n=2 momentum | ≤4 pozisyon | %54 | +%0.208 | −%0.005 / −%0.022 | +39 / −9 / −37 | 112 USDT, %35 | — (test ≤0) | ret |
| H2 gün içi momentum (12) | h=1 ters | 10 | %100 | +%0.115 | +%0.027 / −%0.035 | −22 / +164 / −52 | 140 USDT, %50 | 36x → 1.25 USDT, 53 tasfiye | ret |
| H3 hacim patlaması tersi (8) | X=5, %3, 4 saat | ~0.2 | %18 | +%0.105 | −%0.008 / %0.000 | +7 / −24 / +10 | 122 USDT, %22 | — | ret (ipucu doğrulanmadı) |
| H4 kesitsel funding taşıma (9) | D=3 n=2 | ≤4 pozisyon | %75 | +%0.221 | −%0.031 / +%0.036 | −6 / −35 / +6 | 93 USDT, %36 | — | ret |
| R2a H4 D=7, yeni 10 coin (3) | sabit kural | ≤6 pozisyon | – | −%0.008…+%0.053 | +%0.006…+%0.033 | 3 varyantın hiçbiri her yıl + değil | – | – | ret (doğrulanmadı) |
| R2b 4 saatlik saat bloğu (12) | 04–08 UTC long | 10 | %100 | +%0.002 | −%0.127 / −%0.129 | −10 / −46 / −51 | 50 USDT | — | ret |
| Önceki: BTC fonlama arbitrajı (A, L=1) | önceki test | yılda 1 | – | +%0.020 | +%0.009 | +6.0 / +2.4 / +1.4 | ~+4 USDT/yıl | ~110x (uygulanamaz) | "küçük, kırılgan": 1x short 2024'te tasfiye riski |

- Denenen varyant sayısı: tur 1'de 59, tur 2'de 15. R2a ve R2b ön kayıtlıydı.
- Seçim yanlılığı:
  - Eğitimde en iyi varyantlar (H1 k=3 +%0.32/gün, Sharpe 1.46) testte negatif. Bu, çok denemeden gelen şansın tipik görüntüsü.
  - Testte en iyi görünen H4 D=7 (+%0.07…0.09/gün) sonradan seçildi. Yeni coinlerde tekrarlanmadı.
- Al-tut (10 coin eşit ağırlık) test: günde +%0.048, Sharpe 0.29, yıllar +123 / −26 / −41.

### Günde %1 için gereken Sharpe (`btc_ceo_round2_backtest.py`, 4000 benzetim, 1 yıl)

| Yıllık Sharpe | Günlük oynaklık | Yıl sonu medyan | Yıl içinde >%50 düşüş olasılığı |
|---:|---:|---:|---:|
| 1 | %19.1 | x0.04 (batış) | %100 |
| 2 | %9.6 | x7.4 | %98 |
| 3 | %6.4 | x17.9 | %50 |
| 5 | %3.8 | x29.4 | %0 |

## Kenarın kaynağı, ne zaman kaybolur, araştırma bulguları
- Kesitsel momentum: Liu, Tsyvinski, Wu (2022), [Journal of Finance 77(2)](https://www.nber.org/papers/w25882).
  - Momentum haftalık ufukta, geniş ve küçük coin evreninde, maliyetsiz olarak raporlanmış.
  - 10 büyük coinde ve günlük ufukta bu kenar maliyet sonrası testte kayboldu.
  - Kenar trend dönemlerine (2020–21) bağlı. Yatay ya da düşen piyasada yok oluyor.
- Gün içi momentum: Shen, Urquhart, Wang (2022), [Financial Review 57(2)](https://research.birmingham.ac.uk/en/publications/bitcoin-intraday-time-series-momentum/).
  Kaynak likidite sağlama. Bizde brüt etki ≤%0.25/gün, günlük gidiş-dönüş maliyeti %0.14, sonuç ≈0.
- Taşıma (funding): Schmeling, Schrimpf, Todorov, [BIS WP 1087 (2023, rev. 2025)](https://www.bis.org/publ/work1087.htm).
  - Kenarın kaynağı: kaldıraçlı long talep eden bireysel yatırımcı funding öder, arbitraj sermayesi kıt.
  - Bu kenar spot–vadeli arbitrajda yaşıyor (bizde yılda ~%3).
  - Funding'e göre coinler arası yönlü bahis yaşamıyor.
  - Funding düşük olduğunda kazanç da düşüyor (2025–26'da yılda %1–2).
- Gündelik işlemcilerin sonuçları:
  - Brezilya'da 300+ gün işlem yapanların ~%1'i asgari ücretten fazla kazanmış: Chague, De-Losso, Giovannetti (2019), SSRN 3423101.
  - Tayvan'da kârlı gündelik işlemci az: Barber, Lee, Liu, Odean. Bu rakam yalnızca ikincil kaynaktan; makale okunamadı.
- Projedeki önceki elemeler de aynı yönü gösteriyor:
  - Kısa vadede brüt kenar ≈0, maliyet 8–14 bp.
  - Mevcut yöntemlerle 1%/gün'e giden yol yok.

## Sonraki adım
- Canlı sisteme dokunulmadı: çıtayı geçen aday yok. Trader ve btc_trend aynen duruyor.
- Para riske atılacaksa tek savunulabilir seçenek küçük getirili fonlama arbitrajı. Şartları:
  - Spot ve vadeli aynı hesapta olmalı.
  - Short bacak tasfiye olmamalı: ya teminat ayrılır ya da BTC teminatlı (multi-asset) mod kullanılır.
  - 130 USDT için beklenti ~4 USDT/yıl.
- Günde %1 hedefi yerine yılda %3–15 aralığında, en fazla %40 düşüşü göze alan bir hedef gerçekçi. Kanıtlanmış en iyi seçenek bu aralığın alt ucunda.
- Kodlar:
  - `btc_ceo_daily1_backtest.py` (tur 1)
  - `btc_ceo_round2_backtest.py` (tur 2, Sharpe sınırı, arbitraj serisi)
  - Plan, ilerleme ve sonuçlar `docs/CEO_GUNLUK_YUZDE1/` altında.

> Bilgi amaçlıdır, yatırım tavsiyesi değildir.
