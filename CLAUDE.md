# CLAUDE.md — coin-watch deposu

Bu depoda çalışan Claude için bağlam. Ayrıntılı konuşma geçmişi ve tüm test sonuçları: **[docs/KONUSMA_OZETI.md](docs/KONUSMA_OZETI.md)** — işe başlamadan önce oku.

## Kullanıcı
- Cem. Türkçe konuşur; cevaplar Türkçe, kısa ve net olmalı.
- İstanbul'da (Europe/Istanbul). Mekatronik/otomasyon mühendisi, Python bilir.
- Sadece **BTCUSDT** ile ilgileniyor. Bakiye **130 USDT**, tamamını kaybetmeyi göze aldığını söyledi.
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
| `tests_btc_trader.py` | Bot için sahte borsa ile 8 senaryo testi (`python tests_btc_trader.py`) | yerel |

Ayarlar: `btc_config.json` (`signals` profilleri, `trader` bölümü). Telegram secret'ları GitHub Secrets'ta (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`; isteğe bağlı `BTC_TELEGRAM_*`, bot komutları için ayrı `TRADER_TELEGRAM_BOT_TOKEN`).

## Kritik kısıtlar (önceden öğrenildi, tekrar keşfetme)
- **Binance ABD'yi engelliyor.** GitHub Actions runner'ları ABD'de: `api.binance.com` ve `fapi.binance.com` 451 / "restricted location" döner. Veri için `https://data-api.binance.vision` çalışıyor (spot klines, taker buy hacmi dahil). **Funding/OI (fapi) GitHub'dan alınamaz.** İşlem botu bu yüzden kullanıcının bilgisayarında çalışır. VPN/proxy ile aşmayı önerme (hesap kapanma riski).
- `data-api.binance.vision` veri şartları canlı işlem yürütmede kullanımı kısıtlıyor; bot verisini doğrudan Binance futures API'sinden alıyor (`btc_trader.py`).
- **Binance koşullu emirler 9 Aralık 2025'ten beri sadece `POST /fapi/v1/algoOrder`** ile (STOP_MARKET vb.). Bot buna göre yazıldı (`reduceOnly` + `quantity`, `workingType=MARK_PRICE`).
- Testnet REST: `https://demo-fapi.binance.com`.
- BTCUSDT futures minimum emir ~100 USDT notional / 0.001 BTC.
- `coin_watch` Telegram `getUpdates` kullanıyor: aynı bot token'ıyla ikinci bir yerde `getUpdates` çağırma (komutları çalar). Bot komutları için ayrı token.
- Kullanıcının Binance API anahtarlarını asla isteme/görme; `.env`'e kendisi yazar. Senin adına işlem açmak yok; botu kullanıcı çalıştırır.
- `main`'e merge'ü kullanıcı yapar (otomatik izin sistemi merge'ü engelledi). Değişiklikleri `btc-trend` branch'ine push edip PR aç. `btc-backtest.yml` ve `btc-scalp-backtest.yml` main dışı branch'lerde push ile kendiliğinden çalışır — sonuçları `gh api .../actions/jobs/<id>/logs` ile oku.

## Şu anki durum (4 Aralık 2026)
- Canlıda: `btc_trend` (izleme + swing sinyalleri). Scalp profili kapalı (`enabled: false`).
- `btc_trader.py` main'de; kullanıcı henüz testnet'te çalıştırmadı (bilinen durum).
- `btc-trend` branch'inde main'de olmayan backtest scriptleri var (scalp/Bollinger testleri) — PR #5 veya sonrası.
- Sıradaki önerilen iş: **tasfiye (likidasyon) dalgası stratejisi backtesti** (bkz. özet dosyası "Sıradaki adımlar").

## Çalışma şekli
- Her yeni strateji fikrini önce **backtest et** (komisyon dahil, aynı mumda stop+hedef = önce stop, açık pozisyon dönem sonunda değerlenir, **en az 2-3 ayrı yıl**), sonra testnet, sonra gerçek.
- Sonuçları dürüst raporla; kullanıcı ısrar etse de kaybettiren bir sistemi "kazandırır" diye sunma. Bilgi amaçlı olduğunu, yatırım tavsiyesi olmadığını belirt.
