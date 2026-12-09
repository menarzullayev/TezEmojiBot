# uz: generated from locales/uz.json by scripts/gen_fluent_locales.py.
# tests/unit/test_fluent_parity.py enforces that the message set and the output match.

welcome =
    👋 Salom, <b>{ $name }</b>! Men <b>{ $bot_username }</b> man.
    
    Menga istalgan Telegram stiker yoki premium emoji yuboring, men uni sizga rasm, video yoki arxiv shaklida yuklab beraman.
    
    👇 Boshlash uchun pastdagi maydon orqali bitta stiker yuboring.
help =
    📖 <b>Yo'riqnoma:</b>
    
    1. Botga istalgan animatsiyali emoji yoki stiker yuboring.
    2. Kerakli formatni tanlang yoki 'Hammasi' tugmasini bosing.
    3. Bot faylni tayyorlab sizga yuboradi.
    
    <b>Formatlar haqida:</b>
    • <b>TGS</b>: Telegram original Lottie animatsiya fayli.
    • <b>ZIP</b>: TGS va JSON fayllari arxivi.
    • <b>WebP</b>: Telegram uchun animatsiyali stiker formati.
    • <b>GIF</b>: Har qanday messenjerda ishlaydigan animatsiya.
    • <b>MP4</b>: Video formatida (shaffof bo'lmagan fonda).
    
    Buyruqlar:
    /lang — Tilni o'zgartirish
    /format — Default formatni o'rnatish
    /quality — Sifat tanlash (Low/Medium/High)
    /tosticker — Rasm → Stikerlash
    /history — Oxirgi yuklashlar
    /stats — Statistikangiz
    /invite — Do'stlarni taklif qiling
    /help — Ushbu yo'riqnoma
select_lang = Iltimos, tilni tanlang:
lang_updated = Til muvaffaqiyatli o'zgartirildi: 🇺🇿 O'zbekcha
select_format = 🎞 Animatsiyali stiker! Qaysi formatda yuklab olasiz?
select_format_default = 🎞 Animatsiyali stiker! <i>(default: <b>{ $fmt }</b>)</i>
select_format_static = 🖼 Statik stiker! Qaysi formatda yuklab olasiz?
select_another = Boshqa format ham kerakmi?
batch_select_format = <b>{ $count }{" "}ta emoji</b> aniqlandi — hammasi uchun format tanlang:
batch_queued = { $count }{" "}ta emoji navbatga qo'shildi
batch_expired = So'rov eskirdi. Iltimos emojini qayta yuboring.
processing = Ishlanmoqda...{" "}{ $progress_bar }{" "}{ $percent }%
converting = Konvertatsiya qilinmoqda:{" "}{ $format }
done = Tayyor! ✅
processing_shared = ⚠️ Bu stiker hozirda qayta ishlanmoqda. Iltimos, biroz kuting...
error = Xatolik yuz berdi:{" "}{ $error }
error_timeout = ❌ Vaqt tugadi. Keyinroq urinib ko'ring.
error_too_large = ❌ Fayl juda katta (max 20 MB).
error_unsupported = ❌ Qo'llab-quvvatlanmaydigan format.
error_not_sticker = Bu oddiy matn 😅. Boshlash uchun menga Telegram stiker yoki Premium emoji yuboring.
queue = ⏳ Bot band. Navbatda turibsiz...
turn = Sizning navbatingiz keldi! Boshladik...
cancel = Bekor qilish
cancelled = Jarayon bekor qilindi. 🛑
not_animated = ❌ Faqat animatsiyali (TGS) va video stikerlar qabul qilinadi.
pack_ask = Ushbu emoji <b>{ $name }</b> to'plamiga tegishli. To'liq yuklashni xohlaysizmi?
pack_btn = To'liq packni yuklash (.zip)
pack_loading = 📦 Pack yuklanmoqda ({ $current }/{ $total })...
pack_preview =
    📦 <b>{ $name }</b>
    
    📊 Stikerlar soni: <b>{ $count }</b> ta
    💾 Taxminiy hajm: ~<b>{ $size }{" "}MB</b>
    
    Yuklab olishni tasdiqlaysizmi?
pack_confirm = Yuklab olish
pack_cancel_btn = Bekor qilish
error_file_lost = Kechirasiz, fayl ma'lumotlari keshdan o'chib ketgan. Iltimos, emojini qaytadan yuboring. ❌
error_recovery = Faylni tiklashda xatolik yuz berdi. Iltimos, qaytadan urinib ko'ring.
processing_video =
    🎬 Video tahlil qilinmoqda{" "}{ $percent }%
    { $progress_bar }
    <i>Bu biroz vaqt olishi mumkin...</i>
video_done = ✅ Video stiker tayyor! Uni @Stickers boti orqali paketingizga qo'shishingiz mumkin.
video_error = ❌ Videoni konvertatsiya qilishda xatolik yuz berdi. Iltimos, boshqa video yuborib ko'ring.
format_current =
    Joriy default format: <b>{ $fmt }</b>
    
    O'zgartirish uchun tanlang:
format_not_set =
    Default format o'rnatilmagan.
    
    Tanlang (emoji yuborganda avtomatik shu formatda yuboriladi):
format_set = ✅ Default format o'rnatildi: <b>{ $fmt }</b>
format_cleared = Default format o'chirildi.
format_none_btn = O'chirish
history =
    📖 <b>Oxirgi{" "}{ $count }{" "}ta yuklash:</b>
    
    { $items }
history_empty =
    Hali hech qanday konvertatsiya yo'q.
    
    Botga animatsiyali emoji yuboring!
history_item = { $n }{"."} <b>{ $fmt }</b> — <code>{ $emoji_id }</code> —{" "}{ $date }
stats_user =
    📊 <b>Sizning statistikangiz:</b>
    
    📥 Jami yuklashlar: <code>{ $total }</code>
    📅 Ro'yxatdan o'tgan:{" "}{ $joined }
    🎯 Sevimli format: <b>{ $fav_format }</b>
    🔧 Default format: <b>{ $pref_format }</b>
    👥 Taklif qilinganlar: <code>{ $referrals }</code>
    🔖 Obuna:{" "}{ $subscription }
    
    { $format_stats }
stats_formats =
    <b>Formatlarga ko'ra:</b>
    { $items }
stats_format_item = {" "}{" "}•{" "}{ $fmt }:{" "}{ $count }{" "}ta
stats_no_downloads = Hali yuklashlar yo'q.
invite_text =
    👋 <b>Do'stlaringizni taklif qiling!</b>
    
    Quyidagi havolani ulashing:
    <code>{ $link }</code>
    
    Siz orqali ro'yxatdan o'tganlar: <code>{ $count }</code> kishi
limit_reached =
    ⚠️ Kunlik limitga yetdingiz ({ $used }/{ $limit }).
    Premium oling yoki ertaga davom eting.
upgrade_prompt =
    💎 <b>TezEmoji Premium</b> — cheksiz konvertatsiya!
    
    Faqat <b>99 ⭐</b>/oy
premium_plans =
    💎 <b>TezEmoji Premium</b>
    
    ✅ Kunlik limit yo'q
    ✅ Cheksiz konvertatsiya
    
    <b>Narxlar:</b>
premium_desc = Cheksiz konvertatsiya, hech qanday kunlik limit.
premium_activated = 🎉 Premium faollashtirildi! <b>{ $days }{" "}kun</b> amal qiladi.
premium_status =
    💎 Sizda Premium bor!
    
    ⏳ Muddat tugashi: <b>{ $expires }</b>
premium_line = 💎 Premium
free_line = 🆓 Bepul ({ $used }/{ $limit }{" "}bugun)
promo_btn = Promo kod
promo_enter_code =
    📦 <b>Promo kodingizni kiriting:</b>
    
    Format: <code>TEZ-XXXXXX</code>
promo_cancel_btn = Bekor qilish
promo_not_found = ❌ Promo kod topilmadi.
promo_inactive = ❌ Bu promo kod faol emas.
promo_expired = ⚠️ Bu promo kodning muddati tugagan.
promo_exhausted = ⚠️ Bu promo kod foydalanish limitiga yetgan.
promo_already_used = ⚠️ Siz bu promo kodni allaqachon ishlatgansiz.
promo_activated =
    🎉 Promo kod muvaffaqiyatli faollashtirildi!
    
    💎 Premium <b>{ $months }{" "}oy</b> ({ $days }{" "}kun) berildi.
referral_milestone =
    🎉 <b>Tabriklaymiz!</b>
    
    Siz <b>{ $count }{" "}ta</b> do'stingizni taklif qildingiz!
    💎 Sovg'a sifatida sizga <b>1 oylik Premium</b> berildi!
invite_milestone_hint = 💎 Har <b>10 ta</b> taklif = <b>1 oylik Premium</b> sovg'a!
ad_set = ✅ Reklama o'rnatildi. Har <b>{ $interval }{" "}ta</b> yuklashdan keyin yuboriladi.
ad_removed = ✅ Reklama o'chirildi.
ad_interval_set = ✅ Reklama oralig'i <b>{ $interval }{" "}ta</b> yuklashga o'zgartirildi.
setad_prompt =
    Reklama sifatida yuboriladigan xabarni yuboring (matn, rasm, video yoki GIF).
    
    Bekor qilish: /cancel
setad_current = Joriy reklama faol. Yangi reklama o'rnatish uchun xabar yuboring, o'chirish uchun <b>/setad off</b>.
setad_none = Hozirda faol reklama yo'q.
select_quality = Sifat darajasini tanlang:
quality_low = 🏷 Low (256×256, kichik fayl)
quality_medium = 🏷 Medium (512×512, standart)
quality_high = 🏷 High (1024×1024, katta)
quality_set = ✅ Sifat: <b>{ $quality }</b>
img_to_sticker_prompt =
    🖼 Rasm yuboring — men uni stiker formatiga o'tkazaman (512×512 WebP).
    
    Bekor qilish: /cancel
img_to_sticker_done = ✅ Stiker tayyor! @Stickers boti orqali paketingizga qo'shing.
img_to_sticker_error = ❌ Rasmni stikerlashtirishda xatolik. Boshqa rasm yuborib ko'ring.
cmd_tosticker = Rasmni stikerlash
format_apng = APNG — Discord/iMessage uchun animatsiyali PNG
format_emoji = Emoji — 100×100 custom emoji o'lcham
error_generic = ❌ Xatolik yuz berdi. Keyinroq qayta urinib ko'ring.
error_banned = ❌ Siz bloklangansiz.
lang_select_prompt =
    { $en_b }🇬🇧 Please select your language{ $en_e }
    { $uz_b }🇺🇿 Iltimos, tilni tanlang{ $uz_e }
    { $ru_b }🇷🇺 Пожалуйста, выберите язык{ $ru_e }
    { $tr_b }🇹🇷 Lütfen dilinizi seçin{ $tr_e }
welcome_after_lang =
    👋 Salom, <b>{ $name }</b>! <b>TezEmojiBot'ga xush kelibsiz!</b>
    
    Istalgan Telegram <b>stiker</b> yoki <b>premium emoji</b> yuboring — men kerakli formatga o'girib beraman.
    
    👇 Boshlash uchun pastdagi maydon orqali bitta stiker yuboring.
deep_link_promo = 🎁 Promokod orqali sizga Premium imkoniyatlar sovg'a qilindi! Kod: <code>{ $code }</code>
deep_link_campaign = 🎊 <b>{ $name }</b> aksiyasi — maxsus imkoniyatlar sizni kutmoqda!
welcome_after_lang_v1 =
    👋 Salom, <b>{ $name }</b>! <b>TezEmojiBot'ga xush kelibsiz!</b>
    
    Istalgan Telegram <b>stiker</b> yoki <b>premium emoji</b> yuboring — men kerakli formatga o'girib beraman.
    
    👇 Boshlash uchun pastdagi maydon orqali bitta stiker yuboring.
welcome_after_lang_v2 =
    👋 <b>{ $name }</b>, tayyor!
    
    Menga istalgan <b>stiker</b> yuboring — 5 soniyada kerakli formatga o'girib beraman.
    
    ✅ ZIP · TGS · GIF · WebP · MP4
    
    👇 Hoziroq bitta stiker tashlang!
select_format_video = 📹 Video stiker! Qaysi formatda yuklab olasiz?
error_sent_photo =
    🖼 Bu rasm 😅. Men faqat stiker va Premium emoji-larni qayta ishlayman.
    
    Menga stiker yuboring yoki t.me/addstickers/... havola yuporing!
error_sent_media =
    Men faqat stiker va Premium emoji-larni qayta ishlayman 😅
    
    Menga Telegram stiker yoki Premium emoji yuboring.
