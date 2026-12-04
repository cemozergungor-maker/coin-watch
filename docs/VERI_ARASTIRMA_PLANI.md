# Veri araştırma planı: mum grafiğinde olmayan veride kısa vadeli kenar (Aralık 2026)

> Bilgi amaçlıdır, yatırım tavsiyesi değildir. Bu plan para kazandırmayı vaat etmez; günde ≥10 işlemlik
> kârlı bir kenarın var olup olmadığını dürüstçe ölçmek içindir.

## Neden
`docs/ARASTIRMA_RAPORU_2026-12.md`: 4 yıllık 1 dakikalık mum verisinde (324 varyant) günde ≥10 işlemde
komisyon öncesi kenar ~0 bp, maliyet 8–12 bp. Herkesin gördüğü mum verisinden yeni kural türetmek bunu
değiştirmez. Kısa vadede bir kenar varsa, geçmişi ücretsiz olmayan ve ancak canlı kaydedilebilen
verilerde olabilir:

| Veri | Kaynak | Hipotez |
|---|---|---|
| Emir defteri dengesizliği (ilk 1/5/10 kademe, 100 ms) | Binance futures | Alış tarafı ağırsa fiyat kısa sürede yukarı gider (literatürde en sağlam kısa vade belirleyici) |
| Taker akışı (her işlem) | Binance futures aggTrade | Agresif alım/satım dengesizliği devam eder |
| Tasfiye emirleri | Binance forceOrder | Tasfiye dalgası sonrası fiyat geri döner (Hyperliquid kazananlarının kârının %20–40'ı) |
| Açık pozisyon (OI) değişimi | Binance REST, 15 sn | Hızlı OI artışı + fiyat hareketi = kaldıraçlı yığılma, sonra tersine dönüş |
| Bybit ve Coinbase fiyatı | Herkese açık websocket | Diğer borsa Binance'ten önce hareket ediyorsa birkaç saniyelik öncü sinyal |

## Takvim
1. **Gün 0:** `btc_recorder.py` 7/24 çalışmaya başlar (bilgisayar uyku moduna girmemeli).
2. **Gün 0–28:** Kayıt. Bu sürede `btc_trader.py` testnet'te çalıştırılıp otomatik işlem altyapısı
   doğrulanabilir (`TRADER_KURULUM.md`). Ara kontrol: `python btc_rec_analyze.py` (karar vermez,
   20 günden az veride "VERİ YETERSİZ" der).
3. **Gün ≥20 (tercihen 28):** `python btc_rec_analyze.py` → `data_rec/analiz_raporu.md`. İlk yarı eğitim,
   ikinci yarı test.
4. Çıtayı geçen aday varsa testnet'te canlı doğrulama (en az 2 hafta), ancak sonra küçük gerçek para.
   Geçen yoksa: bu yol kapanır, rapor docs/'a eklenir.

## Önceden belirlenmiş başarı çıtası (sonuç görüldükten sonra değiştirilmez)
Kod: `btc_rec_analyze.py` içindeki `PASS_*` sabitleri.
- Test yarısında en az **10 gün** veri.
- Testte **günde ≥10 işlem**.
- Maliyet sonrası ortalama net > 0 ve **t ≥ 3** (~13 aday test edildiği için şans eşiğinin üstü).
- **Profit factor ≥ 1.2**, test günlerinin **≥ %60'ı** pozitif, testin **iki yarısı da** pozitif.
- Maliyet: 2 × taker %0.05 + giriş anındaki spread; sinyalden **1 sn sonra** giriş (ev internetinin gecikmesi).

## Bilinen sınırlar
- Ev internetinden Binance'e gecikme 50–300 ms; HFT firmaları mikrosaniyede. Saniye altı kenarlar bize
  ulaşmadan kapanır; bu yüzden en kısa tutma süresi 10 sn ve 1 sn gecikme payı var.
- Maker (limit emir) stratejisi test edilmiyor: kuyruk önceliği bu veriyle modellenemez, sonuç
  yanıltıcı derecede iyimser olur.
- 4 haftalık veri tek bir piyasa rejimidir. Geçen bir aday bile testnet'te ve farklı haftalarda
  tekrar doğrulanmalı.
- Yerel saat kayabilir; tüm kaynaklar aynı yerel saatle damgalandığı için borsalar arası karşılaştırma
  tutarlıdır, ama Windows saat eşitlemesinin açık olması iyi olur.

## Çalıştırma
```
pip install -r requirements.txt
python btc_recorder.py --seconds 60   # deneme
python btc_recorder.py                # sürekli; ya da kaydedici_baslat.bat
python btc_rec_analyze.py             # analiz
```
Durum: `data_rec/heartbeat.json` (her dakika güncellenir), log: `data_rec/recorder.log`.
Disk: günde ~0.5 GB (hareketli günlerde daha fazla), 4 haftada ~15 GB; diskte 2 GB'den az yer kalırsa kayıt kendini durdurur.

Bilgisayar açıldığında otomatik başlatmak için (bir kez, PowerShell'de):
```
schtasks /Create /TN "BTC Kaydedici" /TR "\"C:\Users\USER\Desktop\coin-watch\kaydedici_baslat.bat\"" /SC ONLOGON /RL LIMITED
```
