Xush kelibsiz xabaridan so'ng, foydalanuvchi botning asosiy imkoniyatlarini sinab ko'rishga kirishadi. Bu bosqichda botning tezkorligi, barqarorligi va "Smart & Powerful" UX (aqlli va kuchli foydalanuvchi tajribasi) hal qiluvchi rol o'ynaydi. 

Endi asosiy e'tiborni quyidagi **5 ta muhim qadamga** qaratishimiz kerak:

### 1. Asosiy Funksionallikni Qabul Qilish (Input Handling)
Foydalanuvchi endi stiker, maxsus emoji yoki stiker-pak havolasini yuboradi. 
* **Darhol Reaksiya:** Xabar kelib tushishi bilan bot zudlik bilan javob qaytarishi (masalan, formati tanlash menyusi yoki "Yuklanmoqda..." statusi) shart. Foydalanuvchi bot "qotib qoldi" deb o'ylamasligi kerak.
* **Xatolarni Boshqarish (Fallback):** Agar foydalanuvchi rasm, oddiy matn yoki tushunarsiz buyruq yuborsa, bot uzr so'rab, faqat stiker/emoji qabul qilishini qisqa va aniq tushuntirishi kerak.

### 2. Format Tanlash va Limitlarni Tekshirish (Format Selection & Limits)
Stiker yuborilgach, tizim uni qanday formatga (ZIP, MP4, GIF, WebP) o'tkazishni so'raydi.
* **Limitlar:** Foydalanuvchining kunlik bepul urinishlari (DAILY_FREE_LIMIT) tugamaganligini tekshirish jarayoni aynan shu yerda ishlaydi. 
* **Monetizatsiya:** Agar limit tugagan bo'lsa, xushmuomalalik bilan Premium obunani taklif qilish va to'lov tizimlariga (masalan, Click yoki Fragment orqali Telegram Stars/Premium sotish mantiqlariga) o'tkazish oynasi chiqishi kerak.

### 3. Asinxron Konvertatsiya va Polling Barqarorligi
Stiker yoki videolarni konvertatsiya qilish (ayniqsa TGS dan MP4 ga) server protsessorini eng ko'p band qiladigan jarayondir.
* **Bloklanmaslik:** Lokal muhitda loyihani tunnelinglarsiz, to'g'ridan-to'g'ri polling rejimida test qilayotganda ham, og'ir konvertatsiya jarayonlari asosiy bot tsiklini bloklab qo'ymasligi shart. Barcha formatlash ishlari Celery worker'lariga fon vazifasi sifatida uzatilishi kerak.
* **Holatni ko'rsatish:** Jarayon davomida xabarni "Progress bar" (masalan, 10%... 50%...) bilan yangilab turish mijozga sifatli tizimdan foydalanayotganini his qildiradi.

### 4. Keshlash (Caching) orqali Yuklamani Kamaytirish
Agar bitta stikerni oldin kimdir MP4 formatida yuklab olgan bo'lsa, tizim uni qayta konvertatsiya qilmasligi kerak.
* Buning o'rniga faylning Telegram `file_id` si Redis yoki ma'lumotlar bazasidan (Cache Hit) tezkor topilishi va soniyaning o'ndan bir qismida mijozga uzatilishi kerak. Bu server xarajatlarini keskin kamaytiradi.

### 5. To'liq Qamrovli Kuzatuvchanlik (Strict Observability)
Tizim miqyoslanib borishi bilan har bir jarayonni nazoratda ushlash kerak bo'ladi.
* Dasturni test qilish va xatolarni aniqlashda oddiy konsol chiqishlaridan to'liq voz kechgan holda, faqat mukammal sozlangan logging tizimidan foydalanishda davom etish muhim.
* Kod bazasini toza tutish maqsadida, loglar va bazaga yozish jarayonlarida string ichidagi ortiqcha ta'riflar va izohlarsiz, aniq va qisqa identifikatorlardan (masalan, `user_id`, `emoji_id`, `fmt`) foydalanish tahlil jarayonini optimallashtiradi.

---

**Navbatdagi qadam:** Endi botga bitta test stiker yoki maxsus emoji yuborib, uning **Format tanlash menyusi (Format Selection)** to'g'ri chiqishini va konvertatsiya logikasi ishga tushishini test qilib ko'ramizmi?