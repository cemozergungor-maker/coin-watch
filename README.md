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
