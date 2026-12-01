# coin_watch — iPhone'dan 7/24 kurulum (GitHub Actions, ücretsiz)

Script GitHub'ın sunucularında **5 dakikada bir** kendiliğinden çalışır. Telefonun kapalı olsa bile uyarılar Telegram'a gelir. Bütün adımlar Safari'den yapılabilir.

## 1. Telegram botu (5 dk)
1. Telegram'da **@BotFather** → `/newbot` → bota bir isim ver → verdiği **token**'ı kopyala.
2. Kendi botunu aç, **Start**'a bas ve bir mesaj yaz.
3. Safari'de şu adresi aç (TOKEN yerine kendi token'ını yaz):
   `https://api.telegram.org/botTOKEN/getUpdates`
   Çıkan sayfadaki `"chat":{"id":` kısmından sonra gelen sayı senin **chat_id**'in.

## 2. GitHub deposu (5 dk)
1. github.com'da hesap aç ya da giriş yap. Sağ üstteki **+** → **New repository**.
   - İsim: `coin-watch`
   - **Public** seç. Public depolarda Actions sınırsız ücretsiz. Kişisel bilgilerin (cüzdan, token sayısı, Telegram) gizli Secrets'ta duracağı için görünmez.
   - Private istersen aylık 2000 dakika ücretsiz sınırı var. Bu durumda `watch.yml` içindeki `*/5` değerini `*/30` yap.
2. Depoda **Add file → Upload files** ile şu dosyaları yükle: `coin_watch.py`, `config.json`, `.gitignore`, `README.md`.
   - Safari'de buton görünmezse adres çubuğundaki **aA → Masaüstü sitesini iste** seçeneğini aç.
3. **Add file → Create new file**. Dosya adı kutusuna tam olarak `.github/workflows/watch.yml` yaz, `watch.yml` dosyasının içeriğini yapıştır ve **Commit**'e bas.

## 3. Gizli bilgileri ekle (Secrets)
Depoda **Settings → Secrets and variables → Actions → New repository secret** yolunu izle ve şunları tek tek ekle:

| İsim | Değer |
|---|---|
| `TELEGRAM_BOT_TOKEN` | BotFather'ın verdiği token |
| `TELEGRAM_CHAT_ID` | getUpdates'ten aldığın sayı |
| `MY_WALLET` | Kendi Solana cüzdan adresin (Binance Wallet'ta kopyala butonu var) |
| `MY_COST_XORA` | XORA maliyetin (USD), örneğin `1150` |
| `MY_TOKENS_XORA` | (İsteğe bağlı) Cüzdan okunamazsa kullanılacak token sayısı |

## 4. Başlat
1. Depoda **Actions** sekmesine gir. Sorarsa "I understand… enable" butonuna bas.
2. Soldan **coin-watch** → **Run workflow** → **Run workflow**.
3. 1–2 dakika içinde Telegram'a "✅ coin_watch başladı" ve bir durum özeti gelmeli.

Bundan sonra her 5 dakikada kendiliğinden çalışır. Bir uyarı olmadıkça mesaj atmaz, 6 saatte bir de özet gönderir.

## Günlük kullanım
- **Token sayın değişince:** Settings → Secrets → `MY_TOKENS_XORA` → Update.
- **Seviyeleri değiştirmek:** `config.json` → kalem ikonu → değiştir → Commit.
- **Durdurmak:** Actions → coin-watch → **…** → Disable workflow.
- **Başka coin eklemek:** `config.json` içindeki `tokens` listesine yeni bir blok ekle, Secrets'a da `MY_TOKENS_COINADI` ekle. `watch.yml` dosyasında `env:` altına aynı satırı kopyala.

## Bilmen gerekenler
- GitHub'ın zamanlanmış işleri yoğunlukta **5–15 dakika gecikebilir**. Saniyelik takip için uygun değil; gidişatı izlemek için yeterli.
- Depoda 60 gün hiçbir değişiklik olmazsa GitHub zamanlamayı durdurur. Arada `config.json`'da küçük bir değişiklik yapman yeterli.
- Kişisel bilgilerini `config.json`'a yazma, sadece Secrets'a koy (depo public).
