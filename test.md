TezEmojiBot — To'liq Funksional Test Rejasi
Muhim eslatma: Log kuzatish
Har bir test oldidan terminalda logni ochib qo'ying:


journalctl -u tezemojibot -f
BLOK 1 — Asosiy Foydalanuvchi Buyruqlari
TEST 1.1 — /start (Yangi foydalanuvchi)
Holat: Botga birinchi marta yozyapsiz

Qadam	Nima qilish	Kutilgan natija
1	/start yozing	Xush kelibsiz matni + 3 til tugmasi (UZ/RU/EN) ko'rinishi kerak
2	O'zbekcha tugmasini bos	lang_updated matni chiqishi kerak
3	/start yana yozing	Xush kelibsiz matni lekin bu safar til tugmalari YO'Q (existing user)
Log tekshirish: 👤 /start: user_id=..., is_new=True → keyin is_new=False

TEST 1.2 — /lang (Til almashtirish)
Uchta holatni ketma-ket sinang:

Qadam	Nima qilish	Kutilgan natija
1	/lang yozing	3 til tugmasi chiqadi
2	Русский tanlang	Rus tilida lang_updated matni
3	/start yozing	Xush kelibsiz matni rus tilida bo'lishi kerak
4	/lang → English	Ingliz tilida javob
5	/lang → O'zbekcha	Qayta o'zbek tiliga qaytadi
TEST 1.3 — /help
Qadam	Nima qilish	Kutilgan natija
1	/help yozing	Yordam matni chiqadi, HTML parse_mode bilan
2	Tilni RU ga o'zing	/help → rus tilida yordam matni
BLOK 2 — Sticker Konvertatsiya (Asosiy Funksiya)
TEST 2.1 — Oddiy (static) sticker — RAD etilishi kerak
Qadam	Nima qilish	Kutilgan natija
1	Istalgan oddiy emoji sticker yuboring (harakatsiz)	"Only animated/video stickers..." xabari chiqadi
2	Log tekshiring	Non-animated/video sticker ignored
TEST 2.2 — Animated sticker (.tgs) — Asosiy oqim
Qadam	Nima qilish	Kutilgan natija
1	Ixtiyoriy animated sticker yuboring (masalan, @Sticker guruhidan)	5 tugmali klaviatura: ZIP / GIF / MP4 / WebP / ALL
2	GIF tugmasini bos	Progress bar (⬜⬜⬜ 10%) ko'rinadi
3	Kuting (10-30 sek)	.gif fayl yuboriladi
4	Xuddi shu stickerni yana yubor	Cache ishlashi kerak → darhol GIF keladi (progress bar yo'q)
Log tekshirish: 🚀 Cache Hit matni

TEST 2.3 — Animated sticker — Barcha formatlar
Qadam	Nima qilish	Kutilgan natija
1	Yangi animated sticker yuboring	Klaviatura chiqadi
2	ZIP tanlang	.zip arxiv fayli (ichida .json)
3	Yangi sticker → MP4	.mp4 video fayli
4	Yangi sticker → WebP	.webp animatsiya fayli
5	Yangi sticker → ALL	Ketma-ket 4 ta fayl: zip + gif + mp4 + webp
TEST 2.4 — Video sticker (.webm) — Telegram video stickers
Qadam	Nima qilish	Kutilgan natija
1	Video sticker yuboring (Telegram 2021+ video stickerlar)	Klaviatura chiqadi
2	GIF tanlang	WebM → GIF konvertatsiya ishlashi kerak
3	MP4 tanlang	WebM → MP4 ishlashi kerak
TEST 2.5 — Jarayonni bekor qilish
Qadam	Nima qilish	Kutilgan natija
1	Animated sticker yuboring → ALL tanlang	Progress bar ko'rinadi + "Bekor qilish" tugmasi
2	Darhol "Bekor qilish" tugmasini bos	cancelled matni chiqadi, fayl kelmaydi
TEST 2.6 — Kesh tekshirish (ikkita holatda)
Qadam	Nima qilish	Kutilgan natija
1	Bitta stickerni GIF formatda yuklang	15-30 sek kutish, fayl keladi
2	Xuddi shu stickerni yana yubor → GIF	1-2 sek ichida fayl keladi (keshdan)
3	/admin → Cache hits soni oshganmi?	Hit Rate % ko'rinadi
BLOK 3 — Custom Emoji (Premium Emoji)
TEST 3.1 — Premium Emoji xabari
Qadam	Nima qilish	Kutilgan natija
1	Botga premium emoji li xabar yuboring (Telegram Premium foydalanuvchilardan)	Emoji uchun format klaviaturasi chiqadi
2	GIF tanlang	.gif fayl yuklanadi
3	Oddiy matn yuboring (salom)	Hech narsa chiqmasligi kerak (catch-all logda)
Eslatma: Agar sizda Telegram Premium yo'q bo'lsa, test o'tkazib yuboring yoki Premium emoji bo'lgan forward yuboring.

BLOK 4 — Video → WebM Sticker Yaratish
TEST 4.1 — Video fayl yuborish
Qadam	Nima qilish	Kutilgan natija
1	Oddiy video yuboring (MP4, AVI, MOV)	Progress bar ko'rinadi
2	Kuting (30 sek)	video_sticker.webm fayli yuklanadi
TEST 4.2 — Animatsiya (GIF) yuborish
Qadam	Nima qilish	Kutilgan natija
1	Telegram GIF (animation) yuboring	Progress bar ko'rinadi
2	Kuting	.webm fayli yuklanadi
TEST 4.3 — Video hujjat sifatida
Qadam	Nima qilish	Kutilgan natija
1	MP4 ni "File sifatida" yuboring (video/mp4 MIME)	Progress bar ko'rinadi
2	Kuting	.webm fayli yuklanadi
BLOK 5 — Inline Mode
TEST 5.1 — Inline so'rov
Qadam	Nima qilish	Kutilgan natija
1	Istalgan chatda @TezEmojiBot yozing (bo'sh joy bilan)	Inline natija ko'rinishi kerak
2	Natijani tanlang	Havolali xabar yuboriladi
BLOK 6 — Admin Paneli
Shart: ADMIN_IDS da siz ro'yxatda bo'lishingiz kerak.

TEST 6.1 — /admin — Statistika
Qadam	Nima qilish	Kutilgan natija
1	/admin yozing	Statistika: users, uses, cache hit rate, top emojis
2	Oddiy foydalanuvchi sifatida (boshqa akkaunt) /admin yozing	Hech narsa chiqmasligi kerak (jim rad etish)
TEST 6.2 — /ping — Bot salomatligi
Qadam	Nima qilish	Kutilgan natija
1	/ping yozing	Latency (ms) + Uptime + RAM + CPU + Temp fayllar soni
2	RAM ma'lumotini kuzating	Juda katta bo'lmasligi kerak (600 MB dan kam)
TEST 6.3 — /errors — So'nggi xatolar
Qadam	Nima qilish	Kutilgan natija
1	/errors yozing	"Xatolar ro'yxati bo'sh!" yoki ro'yxat
2	Ataylab noto'g'ri sticker jo'nating	Xato log'ga tushadi
3	/errors yana yozing	Yangi xato ko'rinadi
TEST 6.4 — /broadcast — Xabar tarqatish
Qadam	Nima qilish	Kutilgan natija
1	/broadcast (matnsiз)	Xato: "Xabar matnini kiriting"
2	/broadcast Salom foydalanuvchilar!	Progress: "0/N" → "Muvaffaqiyatli: N, Xatolik: 0"
3	Test foydalanuvchi sifatida xabar keldimi?	Ha, kelishi kerak
TEST 6.5 — /clearcache — Keshni tozalash
Qadam	Nima qilish	Kutilgan natija
1	Biror stickerni GIF qiling (keshga tushadi)	Fayl keladi
2	/clearcache yozing	"Kesh tozalandi!"
3	Xuddi shu stickerni yana GIF qiling	Keshdan emas, qaytadan render qiladi (sekin)
BLOK 7 — Rate Limiting (Spam himoyasi)
TEST 7.1 — Throttling tekshirish
Qadam	Nima qilish	Kutilgan natija
1	1 soniya ichida 5-6 ta xabar yuboring	2-3 tasi javob oladi, qolganlar jimgina rad etiladi
2	3 soniya kuting	Normal ishlashi davom etadi
3	/start ko'p marta bas	Har doim ishlaydi (rate limit'dan mustasnо)
BLOK 8 — Infratuzilma Tekshirish
TEST 8.1 — Health endpoint

curl http://localhost:8443/health
Kutilgan: {"status":"ok","db":true,"redis":true}

TEST 8.2 — Prometheus metrics

curl http://localhost:8443/metrics | grep tezemojibot
Kutilgan: tezemojibot_bot_updates_total, tezemojibot_tasks_total, tezemojibot_users_total

TEST 8.3 — Temp fayllar tozalanishi
Qadam	Nima qilish	Kutilgan natija
1	Sticker konvertatsiya qiling	ls /tmp | grep tezemojibot ko'rsatadi
2	Konvertatsiya tugagach	/tmp da papka YO'Q bo'lishi kerak (cleanup ishladi)

watch -n 2 'ls /tmp | grep tezemojibot | wc -l'
TEST 8.4 — Celery worker ishlashi

# Worker loglarini kuzatish
journalctl -u tezemojibot_worker -f
Sticker yuborilganda: Task tasks.process_sticker_task[...] received → succeeded

BLOK 9 — Chegaraviy Holatlar (Edge Cases)
#	Holat	Kutilgan natija
E1	Juda katta GIF (50MB+) yuborish	Xato xabari chiqadi, bot crash qilmaydi
E2	Buzilgan fayl yuborish	Xato xabari chiqadi, temp papka tozalanadi
E3	Internetni o'chiring → /start	Bot qayta ulanadi, crash bo'lmaydi
E4	Bir vaqtda 3 ta sticker yuboring	Navbatga tushadi, barchasi ishlaydi
E5	/admin ni admin bo'lmagan odam bosganda	Jim rad etiladi (log'da ko'rinadi)
E6	Faqat matn yuboring	Catch-all handler log'ga yozadi, foydalanuvchiga hech narsa yo'q
E7	Emoji (oddiy, non-premium) yuboring	Custom emoji handler tetiklanmaydi, catch-all ishlaydi
Test Natijalarini Qayd Etish
Har bir test bo'yicha quyidagini yozing:


✅ TEST 2.2 — GIF konvertatsiya: ISHLADI (12 sek)
❌ TEST 4.1 — Video yuborish: XATO — "processing_video key yo'q"
⚠️  TEST 7.1 — Throttling: 2 xabar o'tdi, 3-4-5 rad etildi (to'g'ri)
Xato chiqsa, log'dan aniq xabarni nusxa oling:


journalctl -u tezemojibot --since "5 min ago" | grep -i error