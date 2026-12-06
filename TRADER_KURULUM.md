# btc_trader — otonom BTC long/short botu kurulumu

`btc_trader.py`, btc_trend'in **swing 4h/1h** sinyal kuralıyla (backtestte filtreli hâli: 365 günde 13 işlem, +5.3R) Binance USDⓈ-M vadeli işlemlerde BTCUSDT pozisyonu açar ve yönetir.

> ⚠️ **GitHub'da çalıştırma.** GitHub sunucuları ABD'de; Binance ABD'den erişimi yasaklar ve VPN/proxy ile aşmak hesabın kapanmasına yol açabilir. Bot **kendi bilgisayarında (Türkiye'de)** çalışmalı.
>
> ⚠️ Kaldıraçlı işlem sermayenin tamamını kaybettirebilir. Bu bir araçtır, yatırım tavsiyesi değildir.

## Bot ne yapar
| Adım | Davranış |
|---|---|
| Sinyal | `btc_signals.py` (backtest ile aynı kod), sadece kapanmış mumlarla |
| Giriş | Piyasa emri, ISOLATED marjin. Boyut = bakiye × `risk_per_trade_pct` / stop mesafesi, en fazla `max_leverage` kaldıraç |
| Stop | **Borsada** STOP_MARKET (algoOrder). Bilgisayar kapansa da stop çalışır |
| TP1 (1.5R) | Yarısı kapanır, borsadaki stop girişe taşınır |
| TP2 (3R) | Kalanı kapanır |
| Çıkış | 1h Supertrend ters dönerse veya 4h trend dönerse kalan kapanır |
| Korumalar | Günlük zarar limiti, günlük işlem limiti, botun bilmediği pozisyonda durma, stop konamazsa pozisyonu anında kapatma, `TRADER_STOP` dosyası ile durdurma |

## 1. Testnet (sahte para) — önce burada en az birkaç hafta
1. Binance Futures **demo/testnet** hesabı aç ve oradan API anahtarı oluştur (gerçek hesabın anahtarı testnet'te çalışmaz).
2. Bilgisayarına Python 3.10+ kur, depoyu indir:
   ```bash
   git clone https://github.com/cemozergungor-maker/coin-watch
   cd coin-watch
   pip install -r requirements.txt
   cp .env.example .env
   ```
3. `.env` dosyasına yaz: `BINANCE_API_KEY`, `BINANCE_API_SECRET`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.
4. Binance'te hesabın **One-way Mode**'da olmalı (Hedge Mode'da bot çalışmaz, uyarır).
5. Önce tek adım dene, sonra sürekli çalıştır:
   ```bash
   python btc_trader.py --once
   python btc_trader.py
   ```
   Windows'ta bilgisayar uykuya geçerse bot durur (borsadaki stop yine çalışır). Güç ayarlarında uykuyu kapat.

## 2. Telegram komutları (isteğe bağlı, önerilir)
BotFather'dan **ayrı** bir bot oluştur ve `.env`'e `TRADER_TELEGRAM_BOT_TOKEN=` olarak ekle. (coin_watch ile aynı botu kullanırsan komutlar birbirini bozar.)

| Komut | Ne yapar |
|---|---|
| `/durum` | Bakiye, açık pozisyon, toplam sonuç |
| `/dur` | Yeni işlem açmayı durdurur (açık pozisyon ve stop kalır) |
| `/kapat` | Açık pozisyonu hemen kapatır ve durdurur |
| `/devam` | Tekrar başlatır |

Telegram olmadan acil durdurma: bot klasörüne `TRADER_STOP` adında boş bir dosya koy.

## 3. Gerçek hesaba geçiş (testnet sonuçları backtestle uyuşuyorsa)
1. Gerçek hesapta API anahtarı oluştur:
   - **Enable Futures: açık**
   - **Enable Withdrawals: KAPALI** (asla açma)
   - **Restrict access to trusted IPs only:** evinin IP adresi
2. `btc_config.json` → `trader.mode` = `"live"`
3. `.env` → `BINANCE_LIVE_CONFIRM=EVET` (bilinçli onay; yoksa bot başlamaz)
4. Küçük bakiyeyle başla. BTCUSDT vadelide en küçük emir ~0.001 BTC ve ~100 USDT tutar şartı var; %1 risk ve ~1000$ stop mesafesiyle bu yaklaşık **200+ USDT** bakiye demek. Daha küçük bakiyede bot "bakiye çok küçük" deyip işlem açmaz.

## Ayarlar (`btc_config.json` → `trader`)
| Ayar | Varsayılan | Açıklama |
|---|---|---|
| `mode` | `testnet` | `testnet` veya `live` |
| `profile` | `multi 15m` | Hangi sinyal profili: `multi 15m` (Telegram'daki 15m sinyalin aynısı, BTC) veya `swing 4h/1h`. İkisi de backtestte zararda: sadece testnet |
| `risk_per_trade_pct` | 1.0 | Stop olursa bakiyenin kaybedilecek yüzdesi |
| `max_leverage` | 3 | Kaldıraç üst sınırı |
| `daily_loss_limit_pct` | 3.0 | Gün içinde bu kadar kayıpta yeni işlem durur (UTC günü) |
| `max_trades_per_day` | 3 | Günlük en fazla işlem |

## Test
`python tests_btc_trader.py` — sahte borsa ile 9 senaryo (multi 15m girişi ve trend dönüşü, TP1/TP2, borsada stop, ters dönüş, bilinmeyen pozisyon, filtreler, günlük limit, stop konamaması, küçük bakiye). Ağ bağlantısı gerekmez.
