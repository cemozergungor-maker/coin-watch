# BTC bot konuşmasının özeti (3–4 Aralık 2026, Claude sohbeti)

Bu dosya, Claude sohbetinde yapılan işin Claude Code'a aktarımıdır. Kronolojik, kararlar ve sayılarla.

## 1. Başlangıç: anlık analiz
- Kullanıcı BTCUSDT destek/direnç istedi. 3 Aralık 2026'da BTC sert düştü: ~59.800 → dip **50.855** (Binance), 24s ~%-14, günlük hacim normalin ~5 katı. 4 Aralık sabahı ~54.000 civarı tepki.
- O anki seviyeler (artık eski, sadece bağlam): 4h Supertrend ~58.140 (trend dönüş teyidi), günlük SMA200 ~71.240, RSI günlük ~17.
- Yerel izleme scripti yazıldı (`btc_yon_takip.py`, depoda değil; işlevi `btc_trend.py`'ye taşındı).

## 2. 7/24 sistem (GitHub Actions)
- `coin-watch` deposundaki mevcut desen (Actions'da uzun döngü + kendini yeniden başlatma + Telegram + cache'te state) BTC için kopyalandı → `btc_trend.py`, `btc-trend.yml`. coin_watch'a dokunulmadı.
- PR #1, #2, #3, #4 merge edildi (kullanıcı tarafından).

## 3. Sinyal kuralı (swing 4h/1h) — şu an canlı olan
- LONG: 4h Supertrend(10,3) yukarı + 1h Supertrend kapanışla yukarı döner + kapanış > 1h EMA20 + RSI < 70 + **ADX ≥ 20** + son 3 mumda **alıcı payı ≥ %55** + stop mesafesi ≥ maliyet × 4. SHORT simetrik.
- Stop: 1h Supertrend (1–3 ATR arası). TP1 1.5R (yarısı kapat, stop girişe), TP2 3R. Ters 1h dönüş veya 4h trend dönüşünde çık.
- Filtreler bir araştırma sonrası eklendi (ADX, order-flow/taker, maliyet koruması).

## 4. Backtest sonuçları (gerçek Binance verisi, komisyon dahil)
### Swing / scalp profilleri (`btc_backtest.py`, 365 gün, maliyet %0.1, BTC al-tut -%42.7)
| Profil | İşlem | İsabet | Toplam R | PF | 1./2. yarı |
|---|---:|---:|---:|---:|---|
| swing filtresiz | 70 | %37 | -4.7 | 0.87 | -0.7 / -3.9 |
| **swing tüm filtreler** | **13** | %54 | **+5.3** | 1.99 | +3.6 / +1.8 |
| scalp 1h/15m filtresiz | 311 | %36 | -45.7 | 0.76 | |
| scalp tüm filtreler | 77 | %34 | -14.0 | 0.70 | |
- Swing: long/short dengeli (13 işlemin ~yarısı long). Örneklem küçük (yılda 13 işlem ≈ %1 riskle ~%5/yıl). Spot maliyetle (%0.2) +2.4R.

### Kullanıcının kısa vadeli fikirleri — HEPSİ zararda
| Fikir | Script | Sonuç |
|---|---|---|
| "+5$ kârla çık, tekrar gir" (130 USDT tüm bakiye, 5x/10x, stop -3/-5/-10/yok, rastgele/1h/4h trend yönü, piyasa/limit) | `btc_scalp_backtest.py` | 48/48 varyant zarar. En iyi: 1h trend, 5x, -10$ stop → 130 → 42. 10x hepsi battı. |
| Bollinger v1: alt banda 2. temas long, alttan orta banda short, ortadan üste short, üstten ortaya long (5m/15m/1h, ADX filtresi, 5$ hedef/ters sinyal) | `btc_bb_backtest.py` | 3/108 kâr. Öne çıkan "15m ADX<20 5$ hedef **stopsuz** 5x" (130→860, %100 isabet) stres testinde (`btc_bb_deep.py`): açık zarar bakiyenin %72'sine indi, 43 gün beklendi; **1-2 ve 2-3 yıl önceki dönemlerde likide oldu**. Şans. |
| Bollinger v2: alt bantta long, üstte kapat+short, altta kapat+long (5m/15m/1h/4h, stop yok/%2/%4, limit/piyasa, 1x/3x/5x, **3 ayrı yıl**) | `btc_bb2_backtest.py` | 144 kombinasyon, **hiçbiri 3 yılın hepsinde kârlı değil**. 2-3 yıl önce (BTC +%129) 0/144 kârlı. 1x: 5m her yıl -%90 (yılda 2-3.7 bin işlem, komisyon), 4h sadece düşen/yatay yılda kâr. Banda limit emir piyasa emrinden kötü (ters seçilim). |
| Bollinger + **1$ net hedef** (1m/5m/15m, stop -1/-2/-5$, 5x/10x, piyasa/limit, 2 yıl) | `btc_bb_1usd.py` | **72/72 hesap battı.** 1$ hedef komisyonun ~1.5 katı; başa baş için %62–85 isabet gerekir, gerçekleşen %23–80. |

Ders: BTC'de bireysel komisyonla kısa vadeli (1m–15m) yön tahmini ~400+ kombinasyonda ayakta kalmadı. Kârlı çıkan tek şey trend yönünde, az işlemli swing.

## 5. Araştırma bulguları (kaynaklı, sohbette atıflarla verildi)
- 2.160 scalp stratejisi (Binance 1m, 2024–2026) retail komisyonu yenemedi; 5m'de kusursuz öngörü bile işlem başı ~%0.146 < %0.22 maliyet. Tek pozitif fikir nadir "çöküş alımı" (kanıtlanmamış).
- Akademik: BTC'de >1 gün vadede tahmin edilebilirlik yok, ≤6 saatte var ama zamanla değişiyor; 1–4 saatte hafif ortalamaya dönüş. Order-flow imbalance en sağlam kısa vade belirleyici ama çoğunlukla eş zamanlı.
- Market making: kazanç spread + rebate (borsalar MM'lere yılda ~1.2 milyar $ ödüyor); retail pasif kotalama ters seçilimle ~1.2 bps kaybediyor.
- Funding arbitrajı: teorik ~%11/yıl, gerçekçi ~%5.4 (Mart 2026, iki bacak sermayesi).
- Pairs/stat-arb: maliyet sonrası çoğu kayıp; başa baş ~5.1 bps → maker (2 bps) ile belki.
- Çok coinli Donchian ensemble (Zarattini/Pagani/Barbon 2025) bağımsız örneklem-dışı testi geçen tek strateji (kullanıcı sadece BTC istediği için uygulanmadı).
- **Hyperliquid cüzdan analizi (en önemli):** 825k adresin %23.4'ü kârda; kâr çok yoğun (ilk 1000 cüzdan %81.7). Net pozitif sadece iki grup: HFT firmaları (top 50 +1.64 milyar $, kalan ~6.750 HFT -1.3 milyar) ve pasif makerlar. Kazanan yönlü trader'lar: az işlem, haftalarca tutma, işlem başı ~385 bps, kısa vade zamanlama avantajı yok; kâr = pozisyon büyüklüğü + funding + **tasfiye dalgası diplerinde short kapatma (kârın %20–40'ı)**. Pure taker'ların %10'u kârda; kaybeden hesapların zararının %46'sı son günlerinde. Eylül top 100 Ekim'de -94 milyon $ (kalıcılık yok). Kazanma oranı yanıltıcı: 28% isabetle 4.48 milyon $, %100 isabetle 746 $.
- Day trading literatürü: Tayvan'da <%1 öngörülebilir kârlı; Brezilya'da 300+ gün devam edenlerin %97'si zararda.

## 6. Otonom bot (`btc_trader.py`) — PR #4 ile main'de
- Binance USDⓈ-M futures, BTCUSDT, one-way mode, ISOLATED. Swing sinyali (aynı `btc_signals.py`).
- Boyut: bakiye × %1 / stop mesafesi, max 3x. Stop borsada (algoOrder). TP1 yarı kapat + stop girişe, TP2 kalan.
- Korumalar: günlük %3 zarar limiti, günde max 3 işlem, botun bilmediği pozisyonda dur, stop konamazsa pozisyonu anında kapat, `TRADER_STOP` dosyası, ayrı Telegram botuyla `/durum /dur /devam /kapat`.
- `mode: testnet` varsayılan; live için config + `.env` `BINANCE_LIVE_CONFIRM=EVET`.
- Sadece sahte borsayla test edildi (`tests_btc_trader.py`, 8 senaryo geçti). **Gerçek Binance API ile test edilmedi.**
- 130 USDT ile %1 risk ~1.3$ → min emir şartına takılabilir (bot "bakiye çok küçük" der).

## 7. Kullanıcının tutumu ve konuşulan kavramlar
- Yılda 13 işlemi yetersiz buluyor; "günde onlarca işlem" istiyor, sadece BTC.
- "130 sabit, kârı çek, sıfırlanırsa zararım yok" fikri: işlem başı beklenen değer negatifse toplam sonuç değişmez (en iyi varyantta işlem başı ~-0.95$). Pozitif beklentili sistemde (swing) mantıklı. Gerçek veride simülasyon teklif edildi, yapılmadı.
- Sunulan seçenekler: (A) istediği hızlı sistemi testnet'te canlı göstermek, (B) BTC'de çoklu strateji (swing + pullback) ile işlem sayısını kârlı artırmak, (C) market making deneyi (testnet).

## 8. Sıradaki adımlar (son önerilen)
1. **Tasfiye dalgası stratejisi backtesti** (Hyperliquid kazananlarının kârının %20–40'ı): ani düşüş/yükseliş + hacim patlaması sonrası ters yönde/kapanış. Sadece fiyat+hacim gerekir (`data-api.binance.vision` yeterli). 3 ayrı yıl.
2. **Kazananı koşturma**: sabit TP2 yerine trailing stop (Supertrend/ATR) — swing'in ortalama R'sini artırmak.
3. **Funding filtresi** (sadece botta, kullanıcının bilgisayarında fapi erişimi var): aşırı pozitif funding'de long açma.
4. (İsteğe bağlı) "130 sabit + kâr çek" kuralının 3 yıllık simülasyonu.
5. (İsteğe bağlı) BTC pullback (4h/1d trend yönünde 1h Bollinger) — 3 yıl testi.
6. Kullanıcı testnet'i kurunca `btc_trader.py`'nin gerçek API ile ilk çalışmasında hataları ayıkla.

PR durumu: #1–#4 merge edildi. `btc-trend` branch'inde main'de olmayan backtest scriptleri var.

## 9. Yüksek frekans araştırması (4 Aralık 2026, Claude Code çok ajanlı tur)
- Soru: 130 USDT ile günde ≥10 işlem yapan, komisyon + kayma sonrası kârlı bir BTCUSDT sistemi var mı?
- Altyapı: `btc_hf_lib.py`. 4 yıllık futures 1m verisi (fapi, Türkiye'den), gerçek fonlama, taker/maker maliyeti, 1 tick geçme dolum kuralı, Y1'de seçim ve Y2–Y4 örneklem dışı test, 130$ simülasyonu.
- Denenenler: 324 kural, 468 değerlendirme.
  - H1: aşırı hareketin tersine işlem / tasfiye vekili, 120 varyant (`btc_hf_fade.py`).
  - H2: maker ile ortalamaya dönüş, 144 varyant; BTCUSDT ve %0 maker'lı BTCUSDC maliyetiyle (`btc_hf_maker.py`).
  - H3: emir akışı momentumu, 60 varyant (`btc_hf_flow.py`).
- Sonuç: **hiçbiri geçmedi.**
  - Brüt kenar işlem başına ~0 ± 1 bp, maliyet 8–12 bp.
  - Günde ≥10 işlem yapan her varyant 130 USDT'yi her yıl sıfırlıyor.
- Swing 4h/1h, 4 yıl (`btc_swing_multiyear.py`):
  - Canlı filtrelerle 25 işlem, +3.3R, t ≈ 0.5. Risk ajanı "kârlı" sayılmasını reddetti.
  - Filtresiz 263 işlem, +0.7R.
  - Önceki "+5.3R" sonucu futures verisi ve 4 yılda tutmadı.
- Not: canlı `exchangeInfo`'da BTCUSDT MIN_NOTIONAL 50 USDT okundu; doğrulanmalı.
- Rapor: `docs/ARASTIRMA_RAPORU_2026-12.md`. Öneri: gerçek parayla otomatik işlem yok; botları testnet'te tut.

## 10. Veri kaydı araştırması (4 Aralık 2026, başladı)
- Kullanıcı yine "çok işlem + kazanç" istedi; mum verisinde kenar olmadığı için yeni veri yolu kuruldu.
- `btc_recorder.py`: Binance emir defteri/işlemler/tasfiyeler/mark-funding/OI + Bybit ve Coinbase fiyatı, 7/24, `data_rec/`.
- `btc_rec_analyze.py`: 13 özellik + OLS birleşimi; ilk yarı gün eğitim, ikinci yarı test; çıta önceden sabit (`docs/VERI_ARASTIRMA_PLANI.md`). Yapay veriyle doğrulandı (geleceği gören sinyali buluyor, gürültü/sızıntıda brüt ≈ 0).
- 20 dk deneme kaydı: tüm akışlar geldi, kopma yok, ~0.5 GB/gün. Karar için ≥20 gün kayıt gerekiyor.

## 11. Arşivle aynı test (4 Aralık 2026)
- Kullanıcı 20 gün kayıt beklemek istemedi, kaydediciyi kapattı. Aynı analiz Binance arşiviyle yapıldı (`btc_hist_build.py`, `btc_hist_analyze.py`): 3 yılın her birinden 20 gün, yıl 1 eğitim, yıl 2-3 test, ~5 milyon saniye.
- Sonuç: **çıtayı geçen yok.** Emir defteri (±%1-5), taker akışı, momentum, OI ve birleşimleri; uçlardaki brüt hareket <1 bp, maliyet ~10 bp. Testte 12 adayın hepsi net −9…−10.5 bp/işlem.
- Test edilemeyen: tasfiye emirleri ve saniye altı defter (arşivde yok, sadece canlı kayıtla), Bybit (yavaş internet).
- Rapor: `docs/ARSIV_ANALIZ_RAPORU.md`.

## 12. Rastgele strateji üreticisi (4 Aralık 2026)
- Kullanıcı "bağımsız strateji üretemez misin, her şey matematik" dedi. `btc_strategy_gen.py`: 15 özellikten 1-3 koşullu, rastgele yön ve tutma süreli (10 sn–15 dk) 5.000 kural (4.695 farklı), yıl 1'de seçim, yıl 2-3'te test.
- Günde ≥10 işlem açan 3.758 kuralın **hiçbiri eğitimde de testte de net kârlı değil**. En iyi brüt: eğitim +5.6 bp, test +3.4 bp; maliyet ~10 bp. Eğitimde en iyi 20: brüt +2.9 → testte +0.5 bp (seçim yanlılığı). Eğitim/test brüt sıra korelasyonu ρ≈0.46: örüntü kısmen tekrarlanıyor ama büyüklüğü maliyetin ~1/20'si.
- Rapor: `docs/STRATEJI_URETICI_RAPORU.md`.

## 13. Yavaş vadeler: 1h / 4h / 12h / 1d (4 Aralık 2026)
- `btc_strategy_gen_slow.py`: 1 saatlik futures mum + gerçek funding (2020-01 → 2026-12), 23 özellik, 5.000 rastgele kural (4.672 farklı), eğitim 2020–2023, test 2024-01 sonrası. Maliyet 12 bp + funding.
- Sonuç: **eğitimde en iyi 20'nin hiçbiri çıtayı geçmedi** (t ≥ 3, PF ≥ 1.2, her test yılı pozitif). En iyi 20: eğitim net +49.5 bp → test +2.5 bp/işlem. Seçilenlerin hepsi LONG: eğitim dönemindeki yükseliş eğilimini öğrenmişler; 2024'te (+%120) kazanıp 2025–26'da kaybediyorlar.
- İpucu (kanıt değil): "funding düşükken long" temalı 2 kural her test yılında pozitif (net +52 bp t=2.0, 19 işlem/yıl; +25 bp t=1.3, 56 işlem/yıl). 20 aday arasında birinin t≈2 çıkması şansla da beklenir.

## 14. Funding ipucunun ETH testi (4 Aralık 2026, ön kayıtlı)
- `btc_funding_eth_test.py`: BTC'de bulunan 5 "funding düşükken long" kuralı hiç değiştirilmeden ETHUSDT 2020–2026'da test edildi; ölçüt veri görülmeden yazıldı.
- **Doğrulanmadı.** Ana kural (funding < %5 → 12 saat long) ETH'de net −0.3 bp, t ≈ 0. Diğer 4 kural ETH'de +10…+20 bp, t 0.5–0.9 (anlamsız). BTC'de t 2–3 görünen sonuçlar seçim verisini içeriyor; 2024–26'da zayıflıyor.
- Rapor: `docs/FUNDING_ETH_TESTI.md`. Bu tema kapandı; aynı kuralları başka isimle yeniden "keşfetme".


## 15. RSI stopsuz giriş fikri (4 Aralık 2026)
- Kullanıcının kuralı: RSI(14) <10 long, >70/80 short (15m/1h/4h/1d), başta stop yok, kâr gelince stop girişe, sonra iz süren kâr stopu. `btc_rsi_backtest.py`, rapor `docs/RSI_TESTI.md`.
- 15m mumla yürütme, 1x kaldıraç, maliyet + funding, tasfiye modeli; A/T 2020–23'te seçildi, 2024–26 test, ayrıca her yıl ayrı hesap.
- Sonuç: 24 varyantın 20'si en az bir yıl tasfiye. Testte çıtayı geçen 2 varyant (1h RSI<10/20 long, >80 short, %0.5/%0.5) 2020 ve 2023'te tasfiye; testte en kötü ara zarar −%39. En sık varyant günde 0.07 işlem. Kullanılamaz.
- Stoplu ve kâr al'lı sürüm (`btc_rsi_stop_backtest.py`, `docs/RSI_STOPLU_TESTI.md`): K = stop %1/2/3/5 + kâr al %1/2/3/5/10, İ = stop + girişe stop + iz süren stop; parametre 2020–23'te seçildi. 48 varyant: eğitimde 8, testte 2 pozitif, medyan test −%39, yıllık ayrı hesaplarda en iyisi 4/7 pozitif yıl. Çıtayı geçen 0; günde en fazla 0.43 işlem.

## 16. 15m durum mesajı ve 15 indikatörlü 15m sinyal (4 Aralık 2026)
- Sinyal mesajına giriş/stop/TP çizgili grafik (PR #6) ve 15 dakikalık ⏱ durum mesajı (`status_interval_min`, PR #7) canlıda. Mesajlar coin_watch ile aynı bot/sohbete gidiyor (BTC_TELEGRAM_* boş).
- Kullanıcı 'tüm indikatörlerle 15m long/short' istedi: `btc_ind15.py` (15 oy) + `btc_multi15_backtest.py`. 2020–2026, maliyet %0.14/işlem: 12 ayarın hepsi her yıl zararda; ort. net ≈ −maliyet (brüt kenar ~0). Canlı profil `multi 15m` eklendi ama kapalı; açılırsa mesajda backtest uyarısı çıkar.

## 17. Formasyonlar + top 10 coin (5 Aralık 2026)
- Kullanıcı formasyon listesi verdi (dönüş/devam/kararsız); hepsi `btc_patterns.py`'de (8 mum + 21 grafik). `btc_ind15.indicators(patterns=True)` 2 oy ekler (17 oy).
- 10 coin backtest (`docs/FORMASYON_TESTI.md`): hiçbir varyant hiçbir coinde testte pozitif değil; formasyon eklemek kaybı azalttı (−3042R → −1799R, daha az işlem) ama kâra çevirmedi. Tek başına çalışan formasyon yok.
- Canlı: 10 coin, `multi 15m` formasyonlu eşik 13, uyarılı; uyarılar/özet sadece BTC; 15 dk durum tek mesajda + BTC grafiği (kullanıcı seçti).

## 18. Karne, Telegram komutları, testnet multi, filtre testi (6 Aralık 2026)
- Durum mesajı eksik görünüyordu: tablo foto açıklamasındaydı, Telegram telefonda daraltıyordu. Artık ayrı metin + ayrı grafik (PR #13).
- Kapanan her sinyal `state[coin]["sig"][profil]["hist"]`'e yazılır; Pazar 21:00 (İstanbul) haftalık karne Telegram'a gider (`karne_hour`).
- Komutlar aynı botta (kullanıcı ikinci botu reddetti): `/btc`, `/coin SOL`, `/karne`; coin_watch'la çakışmayan isimler. btc_trend getUpdates'i offset vermeden okur (mesajları onaylamaz, coin_watch 2 dk'da bir kendi offset'iyle onaylar), 5 sn'de bir bakar; cevaplanan son id `_cmd_seen`. Sadece `TELEGRAM_CHAT_ID` sohbetinden.
- `btc_trader.py` `type: multi` profilini destekliyor; `trader.profile` = `multi 15m` (sadece testnet).
- Filtre testi (`btc_filter_backtest.py`, `docs/FILTRE_TESTI.md`): 4h trend, ADX≥25, ikisi birden — kayıp azaldı (−1799R → −478R, işlem 17457 → 6522) ama 10 coinin 0'ı çıtayı geçti. Canlı ayar değiştirilmedi.

## 19. Pozisyon hesabı, TP payı, filtre canlıda, /alarm, gün sonu, fonlama arbitrajı (6 Aralık 2026)
- Kullanıcı "tüm önerilerini uygula" dedi. Sinyal mesajına 130 USDT / %1 risk pozisyon satırı (en küçük emre takılırsa en küçük geçerli emir ve riski), TP ancak seviye %0.05 geçilince, `multi 15m`'e 4h trend + ADX≥25 filtresi (trader'da da), `/alarm BTC 47000` (1m iğneleriyle kontrol), her gün 23:55 gün sonu özeti.
- Fonlama arbitrajı (`docs/FUNDING_ARB_TESTI.md`): hep açık L=1 test medyan %+2.9/yıl, 6/10 coin her test yılı pozitif; çıta (%3, 7/10) geçilmedi. 2021'de %+11–24, 2022'de SOL −%21 (baz). Funding filtreli sürüm %+1.8. 130 USDT ile yılda ~2 USDT.

## 20. Formasyon + klasik hedef testi (8 Aralık 2026)
- Kullanıcı: "aktif formasyonu bulup hedeflerini paylaşalım, şu an çok hata yapıyor, önceki hali daha isabetliydi".
- `btc_patterns.chart(..., events=[])` artık her kırılımda kırılım seviyesi, ölçülü hareket hedefi ve geçersizlik (stop) seviyesini verir (oylar değişmedi, doğrulandı).
- Backtest (`docs/FORMASYON_HEDEF_TESTI.md`): 21 formasyonun hiçbiri çıtayı geçmedi. Test 2024–26: filtresiz ort. −0.173R/işlem (50.163 işlem), 1h trend yönünde −0.153R; coin başına tek pozisyonla 10 coinin 0'ı pozitif. Fincan kulp +0.075R ama 145 işlem, t 0.5. İkili/üçlü dip-tepe hedefe %58–60 ulaşıyor (isabetli görünür) ama hedef stopa göre yakın (0.8R) → net zarar.
- Kullanıcı "Formasyon bilgisi ekle" dedi: `/coin` ve sinyal mesajlarında son 24 saatte kırılan formasyonlar, durum (🟡 aktif / ✅ hedef geldi / ❌ bozuldu), kırılım, hedef, bozulma (% uzaklık) + backtest uyarısı; aktif formasyonun seviyeleri /coin grafiğinde. Sinyal kuralı değişmedi.

## 21. Günlük trend portföyü + karnede backtest karşılaştırması (8 Aralık 2026)
- Kullanıcı "4 ve 2 hariç tüm önerilerini uygula" dedi (testnet ve fonlama hariç): günlük trend portföyü backtesti + canlıyı ölçmek.
- `docs/TREND_PORTFOY_TESTI.md`: 6 varyant (L 20/60/120 × LO/LS). Seçilen L=20 LO: test yıllık %+12.4, Sharpe 0.51, düşüş %42; al-tut test %−0.6, düşüş %66. Çıta (Sharpe ≥0.5, getiri >0, düşüş < al-tut, ≥2/3 test yılı pozitif) yıl şartından kaldı (1/3). Test kazancı çoğunlukla 2024'ten.
- Karne artık profil başına canlı R/işlem ile backtest beklentisini (`backtest_r`, multi 15m: −0.073) yan yana gösteriyor.

## 22. Çok zincirli coin tarayıcı + Binance Alpha (9 Aralık 2026)
- Kullanıcı: tarayıcı pump.fun dolandırıcı coinleri buluyor, "DEX'te yeni çıkan sağlam coin" istiyor. Açıklandı: sorun platformdan çok aralık (MC 15–100K); her zincirde yeni coinlerin çoğu çöp, tuzak türü değişiyor (BSC honeypot/vergi, Base/ETH sahip yetkileri).
- `coin_watch.run_scanner` yeniden yazıldı: Solana, Base, BSC, ETH trend havuzları (1h + 6h), havuz yaşı 24 sa–14 gün, MC $100K–$20M, Liq ≥ $50K ve ≥ MC'nin %5'i, bot hacmi filtreleri. Güvenlik: EVM'de GoPlus (honeypot, vergi > %5, kapalı kod, gizli/geri alınabilir sahip, basılabilir/proxy ve sahip bırakılmamış, LP kilidi < %90, yaratıcıda > %5), Solana'da RugCheck. top10 ≤ %30, holder ≥ 300. Zincirler sırayla kontrol edilir (12 kontrol hakkı).
- Binance Alpha listesi (688 coin, ~380 aktif; yeni listeleme ayda birkaç tane) 15 dakikada bir okunur, yenisi gelince güvenlik özetiyle bildirilir; taramadaki adaylar Alpha'daysa 🅰️.
- İlk deneme: 107 havuzdan 1 aday (Solana). EVM trend listeleri çoğunlukla eski/büyük coin; yeni olanlar ilk gün çıkıyor ve likidite/MC oranı düşük. Çoğu taramada aday çıkmaması normal.
- Backtest yok (geçmiş GoPlus/Alpha verisi yok); sadece bilgi. 1–2 hafta sonra bildirilen adayların kaçı ayakta kaldı kontrol edilecek.

## 23. Balina emirleri (9 Aralık 2026)
- Kullanıcı on-chain balina birikim/satış bildirimi istedi. Açıklandı: DEX coinlerinde ücretsiz mümkün; Binance'teki ~400 coin için zincir verisi + adres etiketi ücretli (Whale Alert, Arkham, CryptoQuant), borsa iç transferleri sahte alarm üretir. Kullanıcı "Binance'teki balina emirleri" seçeneğini seçti.
- `btc_whale.py`: Binance spot aggTrade akışı, 536 USDT çifti (stabil/sarılı hariç ~520), saniyede ~100 işlem; GitHub runner'dan erişim test edildi (vadeli `fstream` 451). Gece 5 dk'da ≥100K $ emir 10 tane, çoğu BTC.
- Bildirim: anlık (eşiğin 4 katı tek emir, coin başı 10 dk bekleme, saatte en fazla 8), 15 dk özet (net akış ≥ 2× eşik), `/balina`, `/balina SOL`, `/balina 240`. coin_watch `/balina`'yı yok sayar.
- Backtest yok. Önceki arşiv testinde taker akışı kısa vadede kenar vermemişti; balina büyüklüğündeki emirlerin saatlik/günlük etkisi ayrıca test edilmedi (istenirse Binance arşiv aggTrades ile yapılabilir).

## 24. Piyasa eklentileri + balina backtesti (9 Aralık 2026)
- Kullanıcı "tüm önerilerini uygula" dedi. `btc_market.py`: Binance yeni listeleme/delist duyuruları + yeni spot çiftleri, Coinbase primi (±%0.1), korku endeksi/dominans/stablecoin (gün sonu + `/piyasa`), ABD yüksek etkili veri takvimi (60 dk önce). `btc_whale.py`'ye: 5 dk hacim patlaması, BTC/ETH/SOL emir defteri duvarları, bildirim karnesi (`/balina karne`, haftalık karne).
- Balina backtesti (`btc_whale_backtest.py`, GitHub `whale-backtest.yml`, `docs/BALINA_TESTI.md`): 10 coin, 2022–25, yıl başına 10 gün, ~30 bin olay. **Hiçbiri çıtayı geçmedi.** Balina emri/net akış yönü yazı tura (isabet %47, ort ≈ −%0.02). Hacim patlamasından sonra fiyat geri dönüyor (4s −%0.6/−%0.8, t ≈ −2.7/−2.9, 126 olay) — sonradan görülen ters yön, ayrı testle doğrulanmadan kullanılmaz.


## 25. CEO testi: "günde %1" (9 Aralık 2026, gece)
- Soru: 10 coin, 130 USDT, her gün işlem, test döneminde günde ≥%1 net. Plan + çıtalar testten önce `docs/CEO_GUNLUK_YUZDE1/plan.md`'ye yazıldı.
- 2 tur, 74 varyant (`btc_ceo_daily1_backtest.py`, `btc_ceo_round2_backtest.py`): kesitsel momentum/ters dönüş, gün içi momentum, hacim patlaması tersi (balina ipucu), kesitsel funding taşıma (+ yeni 10 coinde doğrulama), 4 saatlik saat blokları. Eğitimde seçilenlerin hepsi testte ≈0 ya da negatif; en iyisi +%0.027/gün (hedefin 1/37'si), %1 için 36x kaldıraç → 130 USDT 1.25'e iner. Eğitimde bile en iyi +%0.32/gün.
- %1/gün için maliyet sonrası yıllık Sharpe ≥4–5 gerekiyor; literatür ~1–2. **Bulunamadı.** En yakın sağlam seçenek BTC fonlama arbitrajı (~%+3.4/yıl, hedefin ~1/110'u; 1x short bacak 2024'te tasfiye riski). Canlı sisteme dokunulmadı. Rapor: `docs/CEO_GUNLUK_YUZDE1_RAPORU.md`.

## 25. Hyperliquid büyük pozisyon takibi (10 Aralık 2026)
- Kullanıcı coinlerde anlık büyük long/short açılışlarını sordu. Binance'te açılış/kapanış ayrımı yok (büyük emir + OI değişimiyle tahmin, fapi GitHub'dan 451 → sadece yerel). Hyperliquid'de cüzdan pozisyonları herkese açık; kullanıcı onu seçti.
- `btc_hyperliquid.py`: trades akışında taker cüzdanı + 2 sn birleştirme; eşiği geçen emirde `clearinghouseState` ile önceki/sonraki pozisyon → açtı/büyüttü/çevirdi/azalttı/kapattı, kaldıraç, tasfiye fiyatı, hesap değeri, explorer linki. Coin başı/cüzdan 10 dk bekleme, saatte ≤10 mesaj. `/hl` son 60 dk özet. Açılışlar `_whale_log`'a (`hl`) → 1s/4s isabet karnesi.
- Hyperliquid hacmi (o gün): BTC 3.2B $, ETH 0.86B, HYPE 0.36B, SOL 0.18B; diğer 10 coin 2–32M $. GitHub runner'dan erişim test edildi. Kuru çalıştırmada ör. 151K $ hesapla 40x 5.9M $ BTC short açılışı yakalandı.
- Backtest yok (geçmiş cüzdan verisi yok); karne canlıda ölçecek.

