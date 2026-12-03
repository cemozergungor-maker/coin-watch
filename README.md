# coin_watch — Solana memecoin izleyici + Telegram bildirimi

GitHub Actions üzerinde kendiliğinden çalışır (private depoda 30 dakikada bir). Uyarıları ve raporları Telegram'a gönderir.

## Özellikler
| Özellik | Ne yapar |
|---|---|
| Durum raporu | ~30 dakikada bir: fiyat, MC, likidite, hacim, alıcı/satıcı (5dk/1s/6s/24s), holder'lar, kontrat, pozisyon |
| Grafik | 2 saatte bir ve her `/durum` komutunda: son 24 saatin MC grafiği; maliyet çizgisi ve seviyeler işaretli |
| Cüzdan takibi | Bakiyeyi Solana RPC'den okur. Alım/satım algılar, maliyeti, gerçekleşen ve gerçekleşmemiş K/Z'yi (yaklaşık) günceller |
| Takip eden stop | Pozisyon açıkken görülen zirveden %X düşünce uyarır (varsayılan %25) |
| Kâr planı | Maliyetin 2x / 3x / 5x katında "şu kadar token sat" der |
| Büyük işlemler | $300 üzeri alım ve satışları cüzdan ve tx linkiyle bildirir |
| Burn doğrulama | Toplam arzı izler. Yakımı on-chain doğrular, arz artarsa kritik uyarı verir |
| Kontrat güvenliği | Mint/freeze yetkisi, LP kilidi, RugCheck riskleri, insider ağı |
| Balina takibi | Arzın %1'inden fazlasını tutan cüzdanların satışları |
| Coin tarayıcı | 3 saatte bir ve `/tara` komutunda: MC ≤ $100K, LP kilitli, mint/freeze yok, top10 ≤ %30, bot hacmi olmayan coinler |

## Telegram komutları
| Komut | Açıklama |
|---|---|
| `/durum` | Tüm coinler için rapor ve grafik |
| `/durum XORA` | Tek coin raporu |
| `/liste` | İzlenen coinler |
| `/ekle <kontrat> [isim]` | Yeni coin izlemeye alır |
| `/sil <isim>` | İzlemeden çıkarır |
| `/tara` | Coin tarayıcıyı hemen çalıştırır |
| `/stop 20` | Takip eden stop yüzdesini ayarlar (0 = kapalı) |
| `/maliyet 1150` | Maliyetini (USD) düzeltir |
| `/yardim` | Komut listesi |

Bot komutları bir sonraki çalışmada okur, yani cevap en geç ~30 dakika içinde gelir. Hemen cevap istersen GitHub'da **Run workflow**'a bas.

## Ayarlar (`config.json`)
- `scanner`: Tarayıcı filtreleri. `enabled: false` yaparak kapatabilirsin.
- `big_trade_usd`: Büyük işlem eşiği.
- `chart_interval_hours`: Grafiğin ne sıklıkla gönderileceği.
- `tokens[].thresholds`: `mc_targets_up`, `mc_levels_down`, `mc_critical`, `trailing_stop_pct`, `take_profit_plan`.
- `tokens[].my_cost_usd`: Maliyetin. Burayı değiştirirsen script yeni değeri kullanır.

## Notlar
- Cüzdandan okunan alım/satımların maliyeti, işlemin algılandığı andaki fiyattan **yaklaşık** hesaplanır. Gerektiğinde `/maliyet` ile düzeltebilirsin.
- Varsayılan Solana RPC herkese açık ve ücretsiz, ama arada yavaşlayabilir. İstersen ücretsiz bir Helius RPC adresi alıp `SOLANA_RPC_URL` secret'ı olarak ekleyebilirsin.
- X (Twitter) aktivitesi kontrol edilmiyor, X ücretli API olmadan erişim vermiyor.
- `state.json` GitHub Actions cache'inde saklanır.
- Bu araç sadece bilgi verir, alım veya satım yapmaz. Yatırım tavsiyesi değildir.

## Yerelde çalıştırma
```bash
pip install -r requirements.txt
cp .env.example .env   # token'ı yaz
python coin_watch.py --dry-run --once   # test
python coin_watch.py                    # sürekli
```

---

# btc_trend — BTC 7/24 trend/yön izleyici

`btc_trend.py`, coin_watch'tan bağımsız olarak kendi workflow'unda (`btc-trend.yml`) çalışır. Binance spot verisini (API anahtarı gerekmez) dakikada bir kontrol eder ve Telegram'a gönderir.

**Göstergeler (1h ve 4h):** Supertrend(10,3), EMA20/50, Ichimoku Tenkan/Kijun, MACD histogramı, RSI(14), günlük VWAP. Bunlardan bir yön skoru çıkar: 🟢 YUKARI / 🔴 AŞAĞI / 🟡 KARARSIZ.

| Bildirim | Ne zaman |
|---|---|
| ⚡ Supertrend döndü | 1h veya 4h mum Supertrend'i ters yöne kırarak **kapandığında** |
| 🔄 Yön değişti | Kapanmış mumla yön skoru değiştiğinde (mum içi titreme bildirim yaratmaz) |
| 📍 Seviye kesişimi | Canlı fiyat 4h Supertrend'i veya günlük VWAP'ı kestiğinde (60 dk bekleme) |
| 🚀/💥 Sert hareket | ~15-30 dakikada ±%2'den büyük hareket (30 dk bekleme) |
| 📊 Grafikli özet | 2 saatte bir ve GitHub'da **Run workflow** ile anında |

### Long / Short sinyalleri (sadece BTCUSDT)
İki ayrı profil çalışır; pozisyonları ve istatistikleri ayrı tutulur:

| Profil | Trend | Tetik | Ek filtre | Not |
|---|---|---|---|---|
| `swing 4h/1h` | 4h Supertrend | 1h Supertrend dönüşü | – | Günde birkaç sinyal veya hiç |
| `scalp 15m/5m` | 15m Supertrend | 5m Supertrend dönüşü | 1h Supertrend aynı yönde olmalı | Daha sık sinyal, stop min. 1.5 ATR |

Trend yönünde işlem mantığı (örnek swing profili; scalp aynı kural, 15m/5m ile):
- **LONG:** 4h Supertrend yukarı + 1h Supertrend kapanışla yukarı döner + kapanış 1h EMA20 üstünde + RSI < 70
- **SHORT:** 4h Supertrend aşağı + 1h Supertrend kapanışla aşağı döner + kapanış 1h EMA20 altında + RSI > 30
- Her sinyalde **giriş, stop (1h Supertrend, 1-3 ATR arası), TP1 (1.5R), TP2 (3R)** gelir.
- TP1 görülünce stop girişe çekilir. TP2, stop, ters 1h Supertrend dönüşü veya 4h trend dönüşü sinyali kapatır ve sonucu R cinsinden bildirir.
- Şartları tutmayan dönüşler "sinyal verilmedi" notuyla bildirilir. İsabet oranı ve toplam R özet raporda görünür.
- Ayarlar `btc_config.json` → `signals` listesinde, her profil ayrı. `enabled: false` ile kapatılır, `notify_skipped` ile "sinyal verilmedi" notları açılır/kapanır.

**Ayarlar (`btc_config.json`):** `symbols` (ör. `["BTCUSDT","ETHUSDT"]`), `check_interval_sec`, `summary_interval_hours`, `fast_move_pct_15m`, `supertrend`.

**Telegram:** Varsayılan olarak coin_watch ile aynı bot ve sohbeti kullanır (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`). Ayrı bir sohbete göndermek istersen `BTC_TELEGRAM_BOT_TOKEN` ve `BTC_TELEGRAM_CHAT_ID` secret'larını ekle.

Yerelde test: `python btc_trend.py --dry-run --once`

Bilgi amaçlıdır, işlem açmaz. Yatırım tavsiyesi değildir.
