# 🚀 Telegram Premium Emoji Downloader Bot (v2.0)

Professional va yuqori unumdorlikka ega Telegram bot. Premium animatsiyali emojilarni va stikerlarni turli formatlarda (.zip, .tgs, .webp, .gif, .mp4) yuklab olish uchun mo'ljallangan.

## ✨ Imkoniyatlar

- **🎯 Ko'p formatli eksport**: TGS formatidan GIF, WebP va MP4 (video) formatlariga o'tkazish.
- **🎁 Pack yuklovchi**: Bitta emoji orqali butun boshli stiker-to'plamni ZIP arxivda yuklab olish.
- **🛡 Barqarorlik**: `Asyncio Semaphore` yordamida navbat tizimi (bir vaqtda 5 ta render).
- **🔒 Izolyatsiya**: Har bir so'rov alohida UUID-papkalarda qayta ishlanadi (Race Condition yo'q).
- **📊 Admin Panel**: Foydalanuvchilar statistikasi va eng mashhur emojilar ro'yxati.
- **📢 Broadcast**: Barcha foydalanuvchilarga xabar yuborish imkoniyati.
- **🏷 Branding**: Barcha chiqayotgan fayllarni avtomatik brendlash (@TezEmojiBot).

## 🛠 Texnik talablar

Bot ishlashi uchun serverda quyidagi dasturlar bo'lishi shart:
- **Python 3.9+**
- **FFmpeg** (Video renderlash uchun)
- **Cairo libraries** (Ba'zi grafik amallar uchun)

## 📦 O'rnatish

1. Repozitoriyani klonlang:
   ```bash
   git clone https://github.com/sizning_username/emoji_downloader_bot.git
   cd emoji_downloader_bot
   ```

2. Virtual muhit yarating va faollashtiring:
   ```bash
   python -m venv venv
   source venv/bin/activate  # Linux uchun
   venv\Scripts\activate     # Windows uchun
   ```

3. Zaruriy kutubxonalarni o'rnating:
   ```bash
   pip install -r requirements.txt
   ```

4. `config.py` faylini tahrirlang:
   - `BOT_TOKEN` - BotFather'dan olingan token.
   - `ADMIN_IDS` - Sizning Telegram ID raqamingiz.

## 🚀 Ishga tushirish

```bash
python main.py
```

## 📂 Loyiha tuzilishi

- `main.py` - Botning kirish nuqtasi.
- `config.py` - Sozlamalar va emoji IDlari.
- `handlers/` - Bot buyruqlari va mantiqiy qismlari (User, Admin).
- `utils/` - Fayllarni qayta ishlash va renderlash logikasi.
- `db/` - SQLite ma'lumotlar bazasi.

## 📄 Litsenziya

MIT License. O'quv maqsadlarida bemalol foydalanish mumkin!

---
Tayyorladi: [Narzullayev.me](https://t.me/menarzullayev)
