# CLAUDE.md — coin-watch deposu

Bu depoda çalışan Claude için bağlam. Ayrıntılı konuşma geçmişi ve tüm test sonuçları: **[docs/KONUSMA_OZETI.md](docs/KONUSMA_OZETI.md)** — işe başlamadan önce oku.

## Kullanıcı
- Cem. Türkçe konuşur; cevaplar Türkçe, kısa ve net olmalı.
- İstanbul'da (Europe/Istanbul). Mekatronik/otomasyon mühendisi, Python bilir.
- Önce sadece BTCUSDT idi; 5 Aralık 2026'da **top 10 coin** (BTC ETH BNB SOL XRP DOGE ADA TRX AVAX LINK) eklendi: `btc_trend`'de sinyaller 10 coinde, uyarılar/2s özet sadece BTC (`alert_symbols`, `summary_symbols`), 15 dk durum tek mesaj + BTC grafiği. Bakiye **130 USDT**, tamamını kaybetmeyi göze aldığını söyledi.
- İstediği: **günde onlarca işlem açan, otonom bir BTC long/short botu**.

## Depodaki sistemler
| Dosya | Ne | Nerede çalışır |
|---|---|---|
| `coin_watch.py` + `.github/workflows/watch.yml` | Solana memecoin izleyici (kullanıcının eski projesi). **Dokunma.** | GitHub Actions |
| `btc_trend.py` + `btc-trend.yml` | BTC trend/yön izleyici + long/short **sinyal** bildirimi (Telegram). İşlem açmaz. | GitHub Actions, 7/24, ~5s45dk döngü + kendini yeniden başlatır |
| `btc_signals.py` | Ortak kural kodu (Supertrend, EMA, RSI, ADX, taker oranı, giriş kuralı, stop/hedef). Canlı sistem, bot ve backtest aynı kodu kullanır. | — |
| `btc_trader.py` | **Otonom işlem botu**: Binance USDⓈ-M futures. Varsayılan **testnet**. Kurulum: `TRADER_KURULUM.md`. | Kullanıcının **kendi bilgisayarı** (Türkiye). GitHub'da ÇALIŞMAZ. |
| `btc_backtest.py` + `btc-backtest.yml` | Sinyal profillerinin backtesti (filtre varyantları) | GitHub Actions |
| `btc_scalp_backtest.py`, `btc_bb_backtest.py`, `btc_bb_deep.py`, `btc_bb2_backtest.py`, `btc_bb_1usd.py` + `btc-scalp-backtest.yml` | Kullanıcının kısa vadeli fikirlerinin testleri (hepsi zararda çıktı) | GitHub Actions |
| `btc_hf_lib.py`, `btc_hf_fade.py`, `btc_hf_maker.py`, `btc_hf_flow.py`, `btc_swing_multiyear.py` | Günde ≥10 işlem araştırması (H1 aşırı hareket tersi, H2 maker ortalamaya dönüş, H3 emir akışı) + swing 4 yıl testi. Veri fapi'den `.cache_hf/`'e iner. Rapor: `docs/ARASTIRMA_RAPORU_2026-12.md` | yerel (fapi → sadece Türkiye'den) |
| `btc_recorder.py` + `kaydedici_baslat.bat` | 7/24 veri kaydedici: Binance futures emir defteri (10 kademe, 100 ms; `/public/stream`), aggTrade + forceOrder + markPrice (`/market/stream` — Binance akışları ikiye böldü, eski `/stream` sadece defteri veriyor), OI (REST 15 sn), Bybit ve Coinbase en iyi fiyat. `data_rec/` (git dışı, ~0.5 GB/gün) | yerel |
| `btc_rec_analyze.py` | Kayıtta kısa vadeli kenar analizi; önceden yazılmış çıta (`PASS_*`), eğitim/test gün bölmesi. Plan: `docs/VERI_ARASTIRMA_PLANI.md` | yerel |
| `btc_hist_build.py` + `btc_hist_analyze.py` | Aynı kısa vade analizi Binance arşiviyle (aggTrades, bookDepth ±%1-5, metrics/OI): 3 yılın her birinden 20 örnek gün, yıl 1 eğitim / yıl 2-3 test. Saniyelik özet `.cache_hist/sec/`. Ev interneti ~1.5-2 MB/s: Bybit varsayılan kapalı. Rapor: `docs/ARSIV_ANALIZ_RAPORU.md` | yerel |
| `tests_btc_trader.py` | Bot için sahte borsa ile 8 senaryo testi (`python tests_btc_trader.py`) | yerel |

Ayarlar: `btc_config.json` (`signals` profilleri, `trader` bölümü). Telegram secret'ları GitHub Secrets'ta (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`; isteğe bağlı `BTC_TELEGRAM_*`, bot komutları için ayrı `TRADER_TELEGRAM_BOT_TOKEN`).

## Kritik kısıtlar (önceden öğrenildi, tekrar keşfetme)
- **Binance ABD'yi engelliyor.** GitHub Actions runner'ları ABD'de: `api.binance.com` ve `fapi.binance.com` 451 / "restricted location" döner. Veri için `https://data-api.binance.vision` çalışıyor (spot klines, taker buy hacmi dahil). **Funding/OI (fapi) GitHub'dan alınamaz.** İşlem botu bu yüzden kullanıcının bilgisayarında çalışır. VPN/proxy ile aşmayı önerme (hesap kapanma riski).
- `data-api.binance.vision` veri şartları canlı işlem yürütmede kullanımı kısıtlıyor; bot verisini doğrudan Binance futures API'sinden alıyor (`btc_trader.py`).
- **Binance koşullu emirler 9 Aralık 2025'ten beri sadece `POST /fapi/v1/algoOrder`** ile (STOP_MARKET vb.). Bot buna göre yazıldı (`reduceOnly` + `quantity`, `workingType=MARK_PRICE`).
- Testnet REST: `https://demo-fapi.binance.com`.
- BTCUSDT futures minimum emir ~100 USDT notional / 0.001 BTC (Aralık 2026'da canlı `exchangeInfo`'da 50 USDT okundu; kullanıcının hesabında doğrulanmadı).
- `coin_watch` Telegram `getUpdates` kullanıyor: aynı bot token'ıyla ikinci bir yerde `getUpdates` çağırma (komutları çalar). Bot komutları için ayrı token.
- Kullanıcının Binance API anahtarlarını asla isteme/görme; `.env`'e kendisi yazar. Senin adına işlem açmak yok; botu kullanıcı çalıştırır.
- `main`'e merge'ü kullanıcı yapar (otomatik izin sistemi merge'ü engelledi). Değişiklikleri `btc-trend` branch'ine push edip PR aç. `btc-backtest.yml` ve `btc-scalp-backtest.yml` main dışı branch'lerde push ile kendiliğinden çalışır — sonuçları `gh api .../actions/jobs/<id>/logs` ile oku.

## Şu anki durum (4 Aralık 2026)
- Canlıda: `btc_trend` (izleme + swing sinyalleri). Scalp profili kapalı (`enabled: false`).
- `btc_trader.py` main'de; kullanıcı henüz testnet'te çalıştırmadı (bilinen durum).
- **Yüksek frekans araştırması (PR #6) sonucu: kârlı aday yok.** 4 yıllık futures 1m verisinde 324 varyant (tasfiye dalgası vekili dahil); günde ≥10 işlemde komisyon öncesi kenar ~0 bp, maliyet 8–12 bp, 130 USDT her yıl sıfırlanıyor. Bu fikirleri yeniden deneme.
- **Swing sistemi artık "kârlı" sayılmıyor:** 4 yıl futures verisinde 25 işlem, +3.3R, t≈0.5; en iyi 2 işlem çıkınca −1.0R. Önceki 365 günlük +5.3R tutmadı. 130 USDT'de 25 işlemin 18'i min emir yüzünden açılamıyor. Bot gerçek paraya değil, sadece testnet'e (API doğrulaması için).
- **Arşiv testi (4 Aralık 2026): kârlı aday yok.** 60 gün / 3 yıl, ~5 milyon saniye: emir defteri dengesizliği, taker akışı, momentum, OI ve birleşimi — en güçlü sinyalde bile uçlardaki brüt hareket <1 bp, maliyet ~10 bp. Maker maliyeti (~4 bp) bile karşılanmıyor.
- **Rastgele strateji üreticisi (`btc_strategy_gen.py`, 4 Aralık 2026): 4.695 farklı kural, günde ≥10 işlem açan 3.758'inin hiçbiri ne eğitimde ne testte net kârlı.** Eğitimde en iyi 20'nin brüt ortalaması +2.9 bp → testte +0.5 bp (maliyet ~10 bp). Kullanıcı "kendi stratejini üret" derse bu sonucu göster. Rapor: `docs/STRATEJI_URETICI_RAPORU.md`.
- **Yavaş vade üreticisi (`btc_strategy_gen_slow.py`, 1h/4h/12h/1d tutma, 1h mum + funding 2020–2026; eğitim 2020–23, test 2024–26): 4.672 kural, eğitimde en iyi 20'nin hiçbiri çıtayı geçmedi.** Eğitimde en iyi 20: net +49.5 → testte +2.5 bp/işlem; hepsi LONG (2020–23 yükseliş eğilimi). Düşük funding'de long ipucu ETH'de ön kayıtlı testte doğrulanmadı (`btc_funding_eth_test.py`, `docs/FUNDING_ETH_TESTI.md`). Rapor: `docs/STRATEJI_URETICI_YAVAS_RAPORU.md`.
- **RSI stopsuz giriş + kademeli kâr stopu (`btc_rsi_backtest.py`, 15m/1h/4h/1d, RSI<10/20/30 long, >70/80 short, 2020–2026):** 24 varyantın 20'si en az bir yılda 1x'te bile tasfiye (stopsuz short boğa yıllarında hesabı sıfırlıyor). Testte (2024–26) geçen 2 varyant (1h, >80 short) aynı kuralla 2020'de tasfiye. Günde en fazla ~0.07 işlem. Rapor: `docs/RSI_TESTI.md`.
  Stoplu/kâr al'lı sürüm (`btc_rsi_stop_backtest.py`; stop %1–5 + sabit kâr al %1–10 veya girişe stop + iz süren stop): 48 varyant, eğitimde 8, testte 2 pozitif, medyan test −%39; çıtayı geçen 0. Rapor: `docs/RSI_STOPLU_TESTI.md`. RSI fikri kapandı.
- **15 indikatörlü 15m sinyal (`btc_ind15.py` + `btc_multi15_backtest.py`, 4 Aralık 2026):** Supertrend, EMA20/50/200, MACD, RSI, StochRSI, Bollinger, ADX/DI, Ichimoku, VWAP, OBV, taker, CCI, MFI, Williams %R oylaması + 1h trend; canlı takip kurallarıyla aynı backtest. 12 ayarın hepsi 7 yılın 7'sinde zararda (seçilen: test 2024–26 2128 işlem, −499R, ort. net −%0.13/işlem ≈ maliyet). `btc_trend`'de `multi 15m` profili; kullanıcı zararda olduğunu bilerek **uyarıyla açtırdı** (mesajda backtest uyarısı). Rapor: `docs/MULTI15_TESTI.md`.
- **Formasyonlar (`btc_patterns.py` + `btc_patterns_backtest.py`, 5 Aralık 2026):** 8 mum + 21 grafik formasyonu (ikili/üçlü tepe-dip, OBO/TOBO, takozlar, üçgenler, dikdörtgen, bayrak/flama, fincan kulp), pivotlar 5 mum sonra kesinleşir. 10 coin, test 2024–26: formasyonsuz −3042R, formasyonlu (17 oy, eşik 13) −1799R, sadece grafik −2456R, sadece mum −8653R; 29 formasyonun hiçbiri tek başına pozitif değil (fincan kulp +0.08R, 49 işlem, t 0.5). Canlı `multi 15m` artık formasyonlu (eşik 13), uyarılı. Rapor: `docs/FORMASYON_TESTI.md`.
- **Formasyon + klasik hedef (`btc_pattern_target_backtest.py`, `docs/FORMASYON_HEDEF_TESTI.md`, 8 Aralık 2026):** her formasyon kitaptaki gibi (giriş kırılım sonrası, hedef = ölçülü hareket, stop = geçersizlik, en fazla 24s). 21 formasyonun hiçbiri çıtayı geçmedi; test 50.163 işlem ort. −0.17R, 1h trend filtresiyle −0.15R, 10 coinin 0'ı pozitif. İkili/üçlü dip-tepe hedefe %58–60 ulaşıyor ama hedef/risk 0.8 → zarar. `btc_patterns.chart(events=[])` hedef/stop bilgisini verir. Kullanıcı isteğiyle canlıda **bilgi olarak** gösteriliyor: `/coin` ve multi sinyal mesajında son 24 saatte kırılan formasyonlar (aktif / hedef geldi / bozuldu), kırılım–hedef–bozulma seviyeleri; aktif olanın hedef/bozulma çizgisi /coin grafiğinde (`active_patterns`, `pattern_lines`).
- **Günlük trend portföyü (`btc_trend_portfolio_backtest.py`, `docs/TREND_PORTFOY_TESTI.md`, 8 Aralık 2026):** 10 coin, son L gün getirisi > 0 → long (LO: değilse nakit, LS: short), L 20/60/120, coin başı 1/10, funding + %0.06 maliyet. Eğitimde seçilen L=20 LO: test 2024–26 yıllık %+12.4, Sharpe 0.51, düşüş %42 (al-tut: %−0.6, %66) ama test yıllarının sadece 1/3'ü pozitif (2024 +69, 2025 −13, 2026 −5) → **çıtayı geçmedi**. Testteki tüm varyantlar Sharpe'ta al-tut'u geçti; şimdiye kadarki en iyi sonuç ama kanıt değil. Ayda ~29 pozisyon değişimi (günde onlarca değil).
- **Karne + komutlar + filtre (6 Aralık 2026):** kapanan sinyaller state'te `hist`, Pazar 21:00 haftalık karne. Komutlar `/btc /coin SOL /karne` **aynı botta** (kullanıcı ikinci bot istemedi): btc_trend getUpdates'i offset vermeden okur (onaylamaz, coin_watch komutlarını çalmaz), cevaplananlar `_cmd_seen`'de. coin_watch.py bu 3 komutu yok sayar (kullanıcı onayıyla eklenen tek değişiklik, 6 Aralık 2026). Trader `multi 15m` destekliyor (testnet). 4h trend / ADX≥25 filtreleri kaybı azalttı ama hiçbir coinde pozitif değil (`docs/FILTRE_TESTI.md`); canlıya eklenmedi.
- **Canlı eklemeler (6 Aralık 2026, akşam):** sinyal mesajında pozisyon hesabı (`account_usdt` 130, `risk_pct`, `min_order` = vadeli exchangeInfo), TP ancak fiyat seviyeyi `tp_touch_pct` (%0.05) geçince sayılır (backtest bu payı içermiyor), `multi 15m`'e 4h trend + ADX≥25 filtresi (kullanıcı istedi; backtestte yine zararda, −478R; trader da aynı filtreyi kullanır), `/alarm` komutu, her gün 23:55 gün sonu özeti. coin_watch.py `/alarm`'ı da yok sayar.
- **Veri kaydı (isteğe bağlı, kullanıcı kapattı):** sadece arşivde olmayan tasfiye + saniye altı defter için anlamlı.
- **Fonlama arbitrajı backtest edildi (`btc_funding_arb_backtest.py`, `docs/FUNDING_ARB_TESTI.md`, 6 Aralık 2026):** spot long + perp short, gerçek funding + baz + %0.3 gidiş-dönüş, 10 coin 2020–2026. Hep açık (L=1): eğitim yılları iyi (2021 %+11–24), test 2024–26 medyan **%+2.9/yıl**, 6/10 coinde her test yılı pozitif → önceden sabit çıtayı (medyan >%3, ≥7/10) kıl payı geçmedi. Funding filtreli sürüm daha kötü (%+1.8). 130 USDT ile ≈ +2 USDT/yıl; USDT faizinden iyi değil.

## Çalışma şekli
- Her yeni strateji fikrini önce **backtest et** (komisyon dahil, aynı mumda stop+hedef = önce stop, açık pozisyon dönem sonunda değerlenir, **en az 2-3 ayrı yıl**), sonra testnet, sonra gerçek.
- Sonuçları dürüst raporla; kullanıcı ısrar etse de kaybettiren bir sistemi "kazandırır" diye sunma. Bilgi amaçlı olduğunu, yatırım tavsiyesi olmadığını belirt.
