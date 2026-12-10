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
| Coin tarayıcı | 3 saatte bir ve `/tara` komutunda: Solana, Base, BSC, Ethereum'da 1–14 günlük, MC $100K–$20M, Liq ≥ $50K; güvenlik GoPlus (EVM: honeypot, vergi, sahip yetkileri, LP kilidi) ve RugCheck (Solana); top10 ≤ %30, bot hacmi yok. Binance Alpha'daysa 🅰️ ile işaretlenir |
| Binance Alpha | Alpha listesine yeni eklenen coinler 15 dakikada bir kontrol edilip bildirilir (güvenlik özetiyle) |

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
Kurallar `btc_signals.py` içinde; canlı sistem ve backtest aynı kodu kullanır.

| Profil | Trend | Tetik | Durum |
|---|---|---|---|
| `swing 4h/1h` | 4h Supertrend | 1h Supertrend dönüşü | **Açık** |
| `scalp 1h/15m` | 1h Supertrend | 15m Supertrend dönüşü | Kapalı (backtestte zararda) |

Sinyal için hepsi gerekir (long için; short tersi):
- Trend zaman dilimi Supertrend'i aynı yönde, tetik mumu Supertrend'i dönerek kapanır
- Kapanış EMA20 üstünde, RSI < 70
- **ADX ≥ 20** (yatay piyasada sinyal yok)
- **Alıcı baskısı:** son 3 mumda piyasa emriyle alınan hacim ≥ %55 (short için satıcı ≥ %55)
- **Maliyet koruması:** stop mesafesi ≥ maliyetin 4 katı (`cost_pct` × `min_risk_cost_mult`)

Her sinyalde giriş, stop (Supertrend, 1-3 ATR), TP1 (1.5R, sonra stop girişe), TP2 (3R). Sonuç maliyet düşülmüş **net R** olarak bildirilir.

Ek bildirim: 🧯 1 dakikada %2+ düşüş (tasfiye dalgası). Sinyal değil, bilgi.

### Backtest
`btc-backtest` workflow'u (Actions → btc-backtest → Run workflow, gün sayısı ve maliyet seçilebilir) tüm profilleri filtre varyantlarıyla geçmiş veride test eder; tablo Actions özet sayfasına, kısa sonuç Telegram'a gelir.

Son 365 gün (Aralık 2026, maliyet %0.1, BTC al-tut -%42.7):

| Profil / varyant | İşlem | İsabet | Toplam R | PF | 1. / 2. yarı |
|---|---:|---:|---:|---:|---|
| swing filtresiz | 70 | %37 | -4.7 | 0.87 | -0.7 / -3.9 |
| **swing tüm filtreler** | 13 | %54 | **+5.3** | 1.99 | +3.6 / +1.8 |
| scalp filtresiz | 311 | %36 | -45.7 | 0.76 | -9.0 / -36.7 |
| scalp tüm filtreler | 77 | %34 | -14.0 | 0.70 | -9.0 / -5.0 |

Swing'in örneklemi küçük (13 işlem); sonuç umut verici ama kanıt değil.

**Ayarlar (`btc_config.json`):** `symbols` (ör. `["BTCUSDT","ETHUSDT"]`), `check_interval_sec`, `summary_interval_hours`, `fast_move_pct_15m`, `supertrend`.

**Telegram:** Varsayılan olarak coin_watch ile aynı bot ve sohbeti kullanır (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`). Ayrı bir sohbete göndermek istersen `BTC_TELEGRAM_BOT_TOKEN` ve `BTC_TELEGRAM_CHAT_ID` secret'larını ekle.

### Sanal hesap (paper trading)
`btc_paper.py`, sinyalleri sahte bir bakiyeyle (varsayılan 130 USDT) USDT cinsinden işler. Kurallar `btc_trader` ile aynı: işlem başına %1 risk, en fazla 3x, en küçük emir kontrolü, günde en fazla 3 işlem, %3 günlük zarar limiti, TP1'de yarısı kapanır. 10 coin aynı hesapta, aynı anda en fazla 3 pozisyon (`paper.max_open`).

- Açılış, TP1 ve kapanışta kısa Telegram mesajı (`🧾 Sanal hesap`). Açılamayan sinyaller sebebiyle sayılır.
- `/karne sanal`: tam rapor (bakiye, açık pozisyonlar, sanal R ile backtest beklentisinin karşılaştırması). Haftalık karnede ve gün sonu özetinde de görünür.
- Dolum sinyal fiyatından kabul edilir, maliyet dahil, **funding hariç** (GitHub'dan fapi'ye erişilemiyor). Sıfırlamak için `btc_state.json` içindeki `_paper` anahtarını sil.
- Ayarlar: `btc_config.json` → `paper`. Test: `python tests_btc_paper.py`.

Yerelde test: `python btc_trend.py --dry-run --once`

Bilgi amaçlıdır, işlem açmaz. Yatırım tavsiyesi değildir.

---

# btc_trader — otonom BTC long/short botu
Swing sinyalleriyle Binance vadelide otomatik pozisyon açar/yönetir (borsada stop, TP1/TP2, günlük limitler, Telegram komutları). **GitHub'da değil, kendi bilgisayarında çalışır; varsayılan mod testnet.** Kurulum: [TRADER_KURULUM.md](TRADER_KURULUM.md)
