# CEO görevi — "günde ≥%1 net" planı (testten ÖNCE yazıldı, 9 Aralık 2026)

Soru: 10 büyük coinde (BTC ETH BNB SOL XRP DOGE ADA TRX AVAX LINK), 130 USDT ile, her gün ≥1 işlem yapan ve
test döneminde günde ortalama ≥%1 net kazanan sistem var mı?

## Ortak kurallar
- Veri: Binance USDⓈ-M perp 15m mumları (`.cache_hist/*_15mv_*`, 2020-01 → 2026-12-04) + gerçek funding (8 saatlik).
- Maliyet: vadeli taker %0.05 + kayma %0.02 her bacakta → gidiş-dönüş %0.14. Funding pozisyon açıkken ödenir/alınır.
- Eğitim 2020-01-01 → 2023-12-31, test 2024-01-01 → 2026-12-04. Parametre yalnız eğitimde seçilir
  (seçim ölçütü: eğitim günlük ort. net / std, yani Sharpe). Testte dokunulmaz.
- Aynı mumda stop + hedef → önce stop. Dönem sonu açık pozisyon son fiyattan.
- 130 USDT bileşik simülasyon: borsa en küçük emri (canlı `exchangeInfo` MIN_NOTIONAL) altındaki bacak açılmaz;
  kaldıraçlı sürümlerde izole marj tasfiyesi gün içi yüksek/düşükle kontrol edilir.

## Ana çıta (gevşetilmez) — `success_bar`
1. Test günlerinin ≥%90'ında işlem.
2. Test günlük net getiri ort. ≥ %1 ve medyan > 0; 2024, 2025, 2026 ayrı ayrı pozitif.
3. 130 USDT bileşik: hiçbir yılda tepeden düşüş > %50 yok, tasfiye yok.
4. Test ort. ≥ eğitim ort. / 2.
5. Risk ajanı onayı.

## İkinci çıta
Test yıllarının hepsi pozitif, maliyet sonrası test yıllık getiri > 0, test Sharpe > aynı dönem eşit ağırlık al-tut Sharpe'ı.

## Hipotezler ve parametre aralıkları (toplam 59 varyant)
Önceki elenen fikirlerden farkları rapor tablosunda yazılı.

### H1 — Kesitsel (coinler arası) momentum / ters dönüş, günlük yeniden dengeleme (30 varyant)
- Her gün 00:00 UTC: 10 coin son k günün getirisine göre sıralanır. k ∈ {1, 3, 7, 14, 28}.
- Yön ∈ {momentum: en iyi n long / en kötü n short, ters dönüş: tersi}, n ∈ {1, 2, 3}.
- Brüt maruziyet 1x (long %50, short %50), 1 gün tutulur, ertesi gün yeniden sıralanır (her gün işlem).
- Fark: önceki trend portföyü her coini kendi geçmişine göre (zaman serisi) yönlendiriyordu; bu,
  coinlerin birbirine göre göreceli gücü — piyasa yönünden bağımsız (market-neutral).

### H2 — Gün içi zaman serisi momentumu (12 varyant)
- Her coin, her gün: sinyal = 00:00 UTC → h:00 getirisi, işlem h:00 → 24:00 (sinyal yönünde = mom,
  ters = rev). h ∈ {1, 6, 12, 18, 22, 23}, yön ∈ {mom, rev}. 10 coin eşit ağırlık, 1x.
- Kaynak: Gao, Han, Li, Zhou (2018, JFE) "Market intraday momentum"; kripto: Shen, Urquhart, Wang (2022).
- Fark: önceki kısa vade testleri (1m–1h kurallar, 4.695 rastgele kural) gün içi saat yapısını kullanmıyordu.

### H3 — Hacim patlaması sonrası ters işlem (8 varyant) — `docs/BALINA_TESTI.md` ipucunun ön kayıtlı testi
- 15m mum hacmi ≥ X × son 7 günün medyan 15m hacmi VE |mum getirisi| ≥ m. Bir sonraki mum açılışında ters yönde gir,
  H saat tut. X ∈ {5, 10}, m ∈ {%1.5, %3}, H ∈ {1, 4}. Stop yok (ipucu stopsuz ölçüldü). Coin başına aynı anda 1 pozisyon.
  Her işlem sermayenin 1/10'u (1x).
- Fark: balina testi yıl başına 10 gün, 126 olaydı; burada 7 yılın tamamı, 10 coin, vadeli fiyatla, maliyetli.

### H4 — Kesitsel funding taşıma (9 varyant)
- Her gün 00:00 UTC: son D günün ortalama funding'i en düşük n coin long, en yüksek n coin short, 1 gün tut.
  D ∈ {1, 3, 7}, n ∈ {1, 2, 3}. 1x brüt. Funding gerçek.
- Kaynak: Schmeling, Schrimpf, Todorov (BIS WP 1087, 2023) "Crypto carry". Fark: önceki fonlama arbitrajı
  spot–perp (yönsüz, tek coin); bu coinler arası yönlü taşıma.

### H5 — Kaldıraç sınırı (analitik + simülasyon, varyant değil)
- Her ailenin eğitimde seçilen en iyisi, test ortalaması %1/gün olacak kaldıraçla (L = 0.01 / test ort.) 130 USDT'de
  bileşik çalıştırılır: düşüş, tasfiye. Ayrıca gerekli Sharpe: ort. μ=%1, std σ ile geometrik büyüme μ − σ²/2.

## Çok deneme düzeltmesi
59 varyant. Rastgele (kenarsız) varyantlar arasında en iyisinin test t-değeri ~2.5'e kadar şans eseri çıkabilir;
bu yüzden seçim yalnız eğitimde yapılır ve tek seçilen varyant testte raporlanır (aile başına 1 test).

---
# Tur 2 planı (tur 1 sonuçlarından SONRA, tur 2 verisine bakmadan yazıldı — 9 Aralık 2026 ~01:40 UTC)

Tur 1: 4 ailenin eğitimde seçilen varyantlarının 4'ü de testte negatif. Eğitimde bile en iyi varyant günde %0.32
(hedefin 1/3'ü). Tur 2'de iki farklı şey:

### R2a — H4 funding taşımanın coin evreni dışı doğrulaması (yeni 10 coin)
Tur 1'de D=7'nin üç varyantı hem eğitimde hem testte pozitifti, ama bu bilgi test görülerek elde edildi (seçim kuralı D=3'ü
seçti). Bu yüzden aynı 10 coinde tekrar test edilemez. Yeni evren (hiç bakılmamış): DOT LTC BCH ATOM ETC XLM FIL NEAR UNI XMR
(USDⓈ-M perp, günlük mum + funding, fapi). Kural tur 1 ile aynı, D=7, n ∈ {1,2,3} (3 varyant, değiştirilmez).
Çıta (ikinci çıta tipi): 2024, 2025, 2026 her biri pozitif, test yıllık > 0, test Sharpe > yeni evrenin eşit ağırlık al-tut
Sharpe'ı; 3 varyantın en az 2'si. Ana çıta (%1/gün) burada da ayrıca kontrol edilir.

### R2b — Gün içi saat mevsimselliği (farklı kenar kaynağı: ABD/Asya seans akışları)
10 ana coin, eşit ağırlık. Gün 6 adet 4 saatlik bloğa bölünür (00–04 … 20–24 UTC); her gün tek blok boyunca long ya da short
(12 varyant). Eğitimde Sharpe'ı en iyi blok+yön seçilir, testte dokunulmaz. Maliyet gidiş-dönüş %0.14 + funding.
Çıta: tur 1'deki ana ve ikinci çıta.
