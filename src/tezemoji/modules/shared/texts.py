import re


def strip_html(text):
    """Removes all HTML tags from a string."""
    return re.sub('<[^<]+?>', '', text)

TEXTS = {
    "uz": {
        "welcome": (
            "<tg-emoji emoji-id='6008263495932448198'>👋</tg-emoji> Salom! Men {bot_username} man.\n\n"
            "Menga premium emoji yoki stiker yuboring, men sizga barcha formatlarda taqdim etaman:\n"
            "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> <tg-emoji emoji-id='5778672437122045013'>📦</tg-emoji> .zip (Arxiv)\n"
            "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> <tg-emoji emoji-id='5944777041709633960'>🎞</tg-emoji> .tgs (Lottie)\n"
            "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> <tg-emoji emoji-id='6030466823290360017'>🖼</tg-emoji> .webp (Rasm)\n"
            "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> <tg-emoji emoji-id='5944777041709633960'>🎞</tg-emoji> .gif (Animatsiya)\n"
            "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> <tg-emoji emoji-id='5258077307985207053'>📹</tg-emoji> .mp4 (Video)\n\n"
            "Shuningdek, butun packni yuklab olishim ham mumkin!"
        ),
        "help": (
            "<tg-emoji emoji-id='5226512880362332956'>📖</tg-emoji> <b>Yo'riqnoma:</b>\n\n"
            "1. Botga istalgan animatsiyali emoji yoki stiker yuboring.\n"
            "2. Kerakli formatni tanlang yoki 'Hammasi' tugmasini bosing.\n"
            "3. Bot faylni tayyorlab sizga yuboradi.\n\n"
            "<b>Formatlar haqida:</b>\n"
            "• <b>TGS</b>: Telegram original Lottie animatsiya fayli.\n"
            "• <b>ZIP</b>: TGS va JSON fayllari arxivi.\n"
            "• <b>WebP</b>: Telegram uchun animatsiyali stiker formati.\n"
            "• <b>GIF</b>: Har qanday messenjerda ishlaydigan animatsiya.\n"
            "• <b>MP4</b>: Video formatida (shaffof bo'lmagan fonda).\n\n"
            "Buyruqlar:\n"
            "/lang — Tilni o'zgartirish\n"
            "/format — Default formatni o'rnatish\n"
            "/history — Oxirgi yuklashlar\n"
            "/stats — Statistikangiz\n"
            "/invite — Do'stlarni taklif qiling\n"
            "/help — Ushbu yo'riqnoma"
        ),
        "select_lang": "Iltimos, tilni tanlang:",
        "lang_updated": "Til muvaffaqiyatli o'zgartirildi: <tg-emoji emoji-id='5449829434334912605'>🇺🇿</tg-emoji> O'zbekcha",
        "select_format": "Formatni tanlang:",
        "select_format_default": "Formatni tanlang: <i>(default: <b>{fmt}</b>)</i>",
        "select_format_static": "Statik stiker — PNG, WebP yoki ZIP tanlang:",
        "select_another": "Boshqa format ham kerakmi?",
        "batch_select_format": "<b>{count} ta emoji</b> aniqlandi — hammasi uchun format tanlang:",
        "batch_queued": "{count} ta emoji navbatga qo'shildi",
        "batch_expired": "So'rov eskirdi. Iltimos emojini qayta yuboring.",
        "processing": "Ishlanmoqda... {progress_bar} {percent}%",
        "converting": "Konvertatsiya qilinmoqda: {format}",
        "done": "Tayyor! <tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji>",
        "error": "Xatolik yuz berdi: {error}",
        "error_timeout": "<tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji> Vaqt tugadi. Keyinroq urinib ko'ring.",
        "error_too_large": "<tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji> Fayl juda katta (max 20 MB).",
        "error_unsupported": "<tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji> Qo'llab-quvvatlanmaydigan format.",
        "queue": "<tg-emoji emoji-id='5206356981094310220'>⏳</tg-emoji> Bot band. Navbatda turibsiz...",
        "turn": "Sizning navbatingiz keldi! Boshladik...",
        "cancel": "Bekor qilish",
        "cancelled": "Jarayon bekor qilindi. <tg-emoji emoji-id='5463131536461144809'>🛑</tg-emoji>",
        "not_animated": "<tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji> Faqat animatsiyali (TGS) va video stikerlar qabul qilinadi.",
        "pack_ask": "Ushbu emoji <b>{name}</b> to'plamiga tegishli. To'liq yuklashni xohlaysizmi?",
        "pack_btn": "To'liq packni yuklash (.zip)",
        "pack_loading": "<tg-emoji emoji-id='5778672437122045013'>📦</tg-emoji> Pack yuklanmoqda ({current}/{total})...",
        "pack_preview": (
            "<tg-emoji emoji-id='5778672437122045013'>📦</tg-emoji> <b>{name}</b>\n\n"
            "<tg-emoji emoji-id='5296265790654264117'>📊</tg-emoji> Stikerlar soni: <b>{count}</b> ta\n"
            "<tg-emoji emoji-id='5373342633798167891'>💾</tg-emoji> Taxminiy hajm: ~<b>{size} MB</b>\n\n"
            "Yuklab olishni tasdiqlaysizmi?"
        ),
        "pack_confirm": "Yuklab olish",
        "pack_cancel_btn": "Bekor qilish",
        "error_file_lost": "Kechirasiz, fayl ma'lumotlari keshdan o'chib ketgan. Iltimos, emojini qaytadan yuboring. <tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji>",
        "error_recovery": "Faylni tiklashda xatolik yuz berdi. Iltimos, qaytadan urinib ko'ring.",
        "processing_video": "<tg-emoji emoji-id='5375464961822695044'>🎬</tg-emoji> Video tahlil qilinmoqda {percent}%\n{progress_bar}\n<i>Bu biroz vaqt olishi mumkin...</i>",
        "video_done": "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> Video stiker tayyor! Uni @Stickers boti orqali paketingizga qo'shishingiz mumkin.",
        "video_error": "<tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji> Videoni konvertatsiya qilishda xatolik yuz berdi. Iltimos, boshqa video yuborib ko'ring.",
        # Default format
        "format_current": "Joriy default format: <b>{fmt}</b>\n\nO'zgartirish uchun tanlang:",
        "format_not_set": "Default format o'rnatilmagan.\n\nTanlang (emoji yuborganda avtomatik shu formatda yuboriladi):",
        "format_set": "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> Default format o'rnatildi: <b>{fmt}</b>",
        "format_cleared": "Default format o'chirildi.",
        "format_none_btn": "O'chirish",
        # History
        "history": "<tg-emoji emoji-id='5226512880362332956'>📖</tg-emoji> <b>Oxirgi {count} ta yuklash:</b>\n\n{items}",
        "history_empty": "Hali hech qanday konvertatsiya yo'q.\n\nBotga animatsiyali emoji yuboring!",
        "history_item": "{n}. <b>{fmt}</b> — <code>{emoji_id}</code> — {date}",
        # User stats
        "stats_user": (
            "<tg-emoji emoji-id='5296265790654264117'>📊</tg-emoji> <b>Sizning statistikangiz:</b>\n\n"
            "<tg-emoji emoji-id='4927168846835483197'>📥</tg-emoji> Jami yuklashlar: <code>{total}</code>\n"
            "<tg-emoji emoji-id='5274055917766202507'>📅</tg-emoji> Ro'yxatdan o'tgan: {joined}\n"
            "<tg-emoji emoji-id='5310278924616356636'>🎯</tg-emoji> Sevimli format: <b>{fav_format}</b>\n"
            "<tg-emoji emoji-id='5341715473882955310'>🔧</tg-emoji> Default format: <b>{pref_format}</b>\n"
            "<tg-emoji emoji-id='6001526766714227911'>👥</tg-emoji> Taklif qilinganlar: <code>{referrals}</code>\n"
            "<tg-emoji emoji-id='4929214028657460019'>🔖</tg-emoji> Obuna: {subscription}\n\n"
            "{format_stats}"
        ),
        "stats_formats": "<b>Formatlarga ko'ra:</b>\n{items}",
        "stats_format_item": "  • {fmt}: {count} ta",
        "stats_no_downloads": "Hali yuklashlar yo'q.",
        # Referral / Invite
        "invite_text": (
            "<tg-emoji emoji-id='6008263495932448198'>👋</tg-emoji> <b>Do'stlaringizni taklif qiling!</b>\n\n"
            "Quyidagi havolani ulashing:\n"
            "<code>{link}</code>\n\n"
            "Siz orqali ro'yxatdan o'tganlar: <code>{count}</code> kishi"
        ),
        # Premium
        "limit_reached": (
            "<tg-emoji emoji-id='5377620300965888937'>⚠️</tg-emoji> Kunlik limitga yetdingiz ({used}/{limit}).\n"
            "Premium oling yoki ertaga davom eting."
        ),
        "upgrade_prompt": (
            "<tg-emoji emoji-id='5343636681473935403'>💎</tg-emoji> <b>TezEmoji Premium</b> — cheksiz konvertatsiya!\n\n"
            "Faqat <b>99 <tg-emoji emoji-id='5229227046290343318'>⭐</tg-emoji></b>/oy"
        ),
        "premium_plans": (
            "<tg-emoji emoji-id='5343636681473935403'>💎</tg-emoji> <b>TezEmoji Premium</b>\n\n"
            "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> Kunlik limit yo'q\n"
            "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> Cheksiz konvertatsiya\n\n"
            "<b>Narxlar:</b>"
        ),
        "premium_desc": "Cheksiz konvertatsiya, hech qanday kunlik limit.",
        "premium_activated": "<tg-emoji emoji-id='5219811335516208868'>🎉</tg-emoji> Premium faollashtirildi! <b>{days} kun</b> amal qiladi.",
        "premium_status": "<tg-emoji emoji-id='5343636681473935403'>💎</tg-emoji> Sizda Premium bor!\n\n<tg-emoji emoji-id='5206356981094310220'>⏳</tg-emoji> Muddat tugashi: <b>{expires}</b>",
        "premium_line": "<tg-emoji emoji-id='5343636681473935403'>💎</tg-emoji> Premium",
        "free_line": "<tg-emoji emoji-id='5220112408428689309'>🆓</tg-emoji> Bepul ({used}/{limit} bugun)",
        # Promo codes
        "promo_btn": "Promo kod",
        "promo_enter_code": (
            "<tg-emoji emoji-id='5778672437122045013'>📦</tg-emoji> <b>Promo kodingizni kiriting:</b>\n\n"
            "Format: <code>TEZ-XXXXXX</code>"
        ),
        "promo_cancel_btn": "Bekor qilish",
        "promo_not_found": "<tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji> Promo kod topilmadi.",
        "promo_inactive": "<tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji> Bu promo kod faol emas.",
        "promo_expired": "<tg-emoji emoji-id='5377620300965888937'>⚠️</tg-emoji> Bu promo kodning muddati tugagan.",
        "promo_exhausted": "<tg-emoji emoji-id='5377620300965888937'>⚠️</tg-emoji> Bu promo kod foydalanish limitiga yetgan.",
        "promo_already_used": "<tg-emoji emoji-id='5377620300965888937'>⚠️</tg-emoji> Siz bu promo kodni allaqachon ishlatgansiz.",
        "promo_activated": (
            "<tg-emoji emoji-id='5219811335516208868'>🎉</tg-emoji> Promo kod muvaffaqiyatli faollashtirildi!\n\n"
            "<tg-emoji emoji-id='5343636681473935403'>💎</tg-emoji> Premium <b>{months} oy</b> ({days} kun) berildi."
        ),
        # Referral milestone
        "referral_milestone": (
            "<tg-emoji emoji-id='5219811335516208868'>🎉</tg-emoji> <b>Tabriklaymiz!</b>\n\n"
            "Siz <b>{count} ta</b> do'stingizni taklif qildingiz!\n"
            "<tg-emoji emoji-id='5343636681473935403'>💎</tg-emoji> Sovg'a sifatida sizga <b>1 oylik Premium</b> berildi!"
        ),
        # Updated invite text with milestone hint
        "invite_milestone_hint": (
            "<tg-emoji emoji-id='5343636681473935403'>💎</tg-emoji> Har <b>10 ta</b> taklif = <b>1 oylik Premium</b> sovg'a!"
        ),
    },
    "ru": {
        "welcome": (
            "<tg-emoji emoji-id='6008263495932448198'>👋</tg-emoji> Привет! Я {bot_username}.\n\n"
            "Отправьте мне премиум-эмодзи или стикер, и я предоставлю его во всех форматах:\n"
            "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> <tg-emoji emoji-id='5778672437122045013'>📦</tg-emoji> .zip (Архив)\n"
            "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> <tg-emoji emoji-id='5944777041709633960'>🎞</tg-emoji> .tgs (Lottie)\n"
            "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> <tg-emoji emoji-id='6030466823290360017'>🖼</tg-emoji> .webp (Изображение)\n"
            "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> <tg-emoji emoji-id='5944777041709633960'>🎞</tg-emoji> .gif (Анимация)\n"
            "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> <tg-emoji emoji-id='5258077307985207053'>📹</tg-emoji> .mp4 (Видео)\n\n"
            "Также я могу скачать весь пак целиком!"
        ),
        "help": (
            "<tg-emoji emoji-id='5226512880362332956'>📖</tg-emoji> <b>Инструкция:</b>\n\n"
            "1. Отправьте боту любой анимированный эмодзи или стикер.\n"
            "2. Выберите нужный формат или нажмите кнопку 'Все'.\n"
            "3. Бот подготовит файл и отправит его вам.\n\n"
            "<b>О форматах:</b>\n"
            "• <b>TGS</b>: Оригинальный файл анимации Lottie для Telegram.\n"
            "• <b>ZIP</b>: Архив файлов TGS и JSON.\n"
            "• <b>WebP</b>: Формат анимированных стикеров для Telegram.\n"
            "• <b>GIF</b>: Анимация, работающая в любом мессенджере.\n"
            "• <b>MP4</b>: В формате видео (на непрозрачном фоне).\n\n"
            "Команды:\n"
            "/lang — Изменить язык\n"
            "/format — Формат по умолчанию\n"
            "/history — Последние загрузки\n"
            "/stats — Ваша статистика\n"
            "/invite — Пригласить друзей\n"
            "/help — Эта инструкция"
        ),
        "select_lang": "Пожалуйста, выберите язык:",
        "lang_updated": "Язык успешно изменен: <tg-emoji emoji-id='5449408995691341691'>🇷🇺</tg-emoji> Русский",
        "select_format": "Выберите формат:",
        "select_format_default": "Выберите формат: <i>(по умолчанию: <b>{fmt}</b>)</i>",
        "select_format_static": "Статичный стикер — выберите PNG, WebP или ZIP:",
        "select_another": "Нужен ещё один формат?",
        "batch_select_format": "<b>{count} эмодзи</b> найдено — выберите формат для всех:",
        "batch_queued": "{count} эмодзи добавлено в очередь",
        "batch_expired": "Запрос устарел. Пожалуйста, отправьте эмодзи снова.",
        "processing": "Обработка... {progress_bar} {percent}%",
        "converting": "Конвертация: {format}",
        "done": "Готово! <tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji>",
        "error": "Произошла ошибка: {error}",
        "error_timeout": "<tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji> Время вышло. Попробуйте позже.",
        "error_too_large": "<tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji> Файл слишком большой (макс 20 МБ).",
        "error_unsupported": "<tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji> Неподдерживаемый формат.",
        "queue": "<tg-emoji emoji-id='5206356981094310220'>⏳</tg-emoji> Бот занят. Вы в очереди...",
        "turn": "Ваша очередь пришла! Начинаем...",
        "cancel": "Отмена",
        "cancelled": "<tg-emoji emoji-id='5463131536461144809'>🛑</tg-emoji> Процесс отменен.",
        "not_animated": "<tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji> Принимаются только анимированные (TGS) и видео-стикеры.",
        "pack_ask": "Этот эмодзи принадлежит набору <b>{name}</b>. Хотите скачать его целиком?",
        "pack_btn": "Скачать весь пак (.zip)",
        "pack_loading": "<tg-emoji emoji-id='5778672437122045013'>📦</tg-emoji> Загрузка пака ({current}/{total})...",
        "pack_preview": (
            "<tg-emoji emoji-id='5778672437122045013'>📦</tg-emoji> <b>{name}</b>\n\n"
            "<tg-emoji emoji-id='5296265790654264117'>📊</tg-emoji> Стикеров: <b>{count}</b> шт.\n"
            "<tg-emoji emoji-id='5373342633798167891'>💾</tg-emoji> Примерный размер: ~<b>{size} МБ</b>\n\n"
            "Подтвердите загрузку?"
        ),
        "pack_confirm": "Скачать",
        "pack_cancel_btn": "Отмена",
        "error_file_lost": "Извините, данные файла удалены из кэша. Пожалуйста, отправьте эмодзи еще раз. <tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji>",
        "error_recovery": "Произошла ошибка при восстановлении файла. Пожалуйста, попробуйте еще раз.",
        "processing_video": "<tg-emoji emoji-id='5375464961822695044'>🎬</tg-emoji> Анализ видео {percent}%\n{progress_bar}\n<i>Это может занять некоторое время...</i>",
        "video_done": "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> Видео-стикер готов! Вы можете добавить его в свой пак через бота @Stickers.",
        "video_error": "<tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji> Ошибка при конвертации видео. Пожалуйста, попробуйте другое видео.",
        "format_current": "Текущий формат по умолчанию: <b>{fmt}</b>\n\nВыберите для изменения:",
        "format_not_set": "Формат по умолчанию не установлен.\n\nВыберите (будет применяться автоматически):",
        "format_set": "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> Формат по умолчанию установлен: <b>{fmt}</b>",
        "format_cleared": "Формат по умолчанию удалён.",
        "format_none_btn": "Сбросить",
        "history": "<tg-emoji emoji-id='5226512880362332956'>📖</tg-emoji> <b>Последние {count} загрузок:</b>\n\n{items}",
        "history_empty": "Загрузок пока нет.\n\nОтправьте боту анимированный эмодзи!",
        "history_item": "{n}. <b>{fmt}</b> — <code>{emoji_id}</code> — {date}",
        "stats_user": (
            "<tg-emoji emoji-id='5296265790654264117'>📊</tg-emoji> <b>Ваша статистика:</b>\n\n"
            "<tg-emoji emoji-id='4927168846835483197'>📥</tg-emoji> Всего загрузок: <code>{total}</code>\n"
            "<tg-emoji emoji-id='5274055917766202507'>📅</tg-emoji> Дата регистрации: {joined}\n"
            "<tg-emoji emoji-id='5310278924616356636'>🎯</tg-emoji> Любимый формат: <b>{fav_format}</b>\n"
            "<tg-emoji emoji-id='5341715473882955310'>🔧</tg-emoji> Формат по умолчанию: <b>{pref_format}</b>\n"
            "<tg-emoji emoji-id='6001526766714227911'>👥</tg-emoji> Приглашено друзей: <code>{referrals}</code>\n"
            "<tg-emoji emoji-id='4929214028657460019'>🔖</tg-emoji> Подписка: {subscription}\n\n"
            "{format_stats}"
        ),
        "stats_formats": "<b>По форматам:</b>\n{items}",
        "stats_format_item": "  • {fmt}: {count} шт.",
        "stats_no_downloads": "Загрузок пока нет.",
        "invite_text": (
            "<tg-emoji emoji-id='6008263495932448198'>👋</tg-emoji> <b>Пригласите друзей!</b>\n\n"
            "Поделитесь ссылкой:\n"
            "<code>{link}</code>\n\n"
            "Зарегистрировано по вашей ссылке: <code>{count}</code> чел."
        ),
        # Premium
        "limit_reached": (
            "<tg-emoji emoji-id='5377620300965888937'>⚠️</tg-emoji> Достигнут дневной лимит ({used}/{limit}).\n"
            "Купите Premium или попробуйте завтра."
        ),
        "upgrade_prompt": (
            "<tg-emoji emoji-id='5343636681473935403'>💎</tg-emoji> <b>TezEmoji Premium</b> — безлимитная конвертация!\n\n"
            "Всего <b>99 <tg-emoji emoji-id='5229227046290343318'>⭐</tg-emoji></b>/месяц"
        ),
        "premium_plans": (
            "<tg-emoji emoji-id='5343636681473935403'>💎</tg-emoji> <b>TezEmoji Premium</b>\n\n"
            "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> Без дневного лимита\n"
            "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> Безлимитная конвертация\n\n"
            "<b>Тарифы:</b>"
        ),
        "premium_desc": "Безлимитная конвертация, никаких дневных ограничений.",
        "premium_activated": "<tg-emoji emoji-id='5219811335516208868'>🎉</tg-emoji> Premium активирован! Действует <b>{days} дней</b>.",
        "premium_status": "<tg-emoji emoji-id='5343636681473935403'>💎</tg-emoji> У вас есть Premium!\n\n<tg-emoji emoji-id='5206356981094310220'>⏳</tg-emoji> Действует до: <b>{expires}</b>",
        "premium_line": "<tg-emoji emoji-id='5343636681473935403'>💎</tg-emoji> Premium",
        "free_line": "<tg-emoji emoji-id='5220112408428689309'>🆓</tg-emoji> Бесплатно ({used}/{limit} сегодня)",
        # Promo codes
        "promo_btn": "Промо код",
        "promo_enter_code": (
            "<tg-emoji emoji-id='5778672437122045013'>📦</tg-emoji> <b>Введите ваш промо код:</b>\n\n"
            "Формат: <code>TEZ-XXXXXX</code>"
        ),
        "promo_cancel_btn": "Отмена",
        "promo_not_found": "<tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji> Промо код не найден.",
        "promo_inactive": "<tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji> Этот промо код неактивен.",
        "promo_expired": "<tg-emoji emoji-id='5377620300965888937'>⚠️</tg-emoji> Срок действия этого промо кода истёк.",
        "promo_exhausted": "<tg-emoji emoji-id='5377620300965888937'>⚠️</tg-emoji> Этот промо код достиг лимита использований.",
        "promo_already_used": "<tg-emoji emoji-id='5377620300965888937'>⚠️</tg-emoji> Вы уже использовали этот промо код.",
        "promo_activated": (
            "<tg-emoji emoji-id='5219811335516208868'>🎉</tg-emoji> Промо код успешно активирован!\n\n"
            "<tg-emoji emoji-id='5343636681473935403'>💎</tg-emoji> Premium на <b>{months} мес.</b> ({days} дней) выдан."
        ),
        # Referral milestone
        "referral_milestone": (
            "<tg-emoji emoji-id='5219811335516208868'>🎉</tg-emoji> <b>Поздравляем!</b>\n\n"
            "Вы пригласили <b>{count}</b> друзей!\n"
            "<tg-emoji emoji-id='5343636681473935403'>💎</tg-emoji> В подарок вам выдан <b>Premium на 1 месяц</b>!"
        ),
        "invite_milestone_hint": (
            "<tg-emoji emoji-id='5343636681473935403'>💎</tg-emoji> Каждые <b>10 приглашений</b> = <b>1 месяц Premium</b> в подарок!"
        ),
    },
    "en": {
        "welcome": (
            "<tg-emoji emoji-id='6008263495932448198'>👋</tg-emoji> Hello! I am {bot_username}.\n\n"
            "Send me a premium emoji or sticker, and I will provide it in all formats:\n"
            "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> <tg-emoji emoji-id='5778672437122045013'>📦</tg-emoji> .zip (Archive)\n"
            "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> <tg-emoji emoji-id='5944777041709633960'>🎞</tg-emoji> .tgs (Lottie)\n"
            "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> <tg-emoji emoji-id='6030466823290360017'>🖼</tg-emoji> .webp (Image)\n"
            "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> <tg-emoji emoji-id='5944777041709633960'>🎞</tg-emoji> .gif (Animation)\n"
            "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> <tg-emoji emoji-id='5258077307985207053'>📹</tg-emoji> .mp4 (Video)\n\n"
            "I can also download the entire pack!"
        ),
        "help": (
            "<tg-emoji emoji-id='5226512880362332956'>📖</tg-emoji> <b>Guide:</b>\n\n"
            "1. Send any animated emoji or sticker to the bot.\n"
            "2. Choose the desired format or click 'All'.\n"
            "3. The bot will prepare the file and send it to you.\n\n"
            "<b>About Formats:</b>\n"
            "• <b>TGS</b>: Original Telegram Lottie animation file.\n"
            "• <b>ZIP</b>: Archive of TGS and JSON files.\n"
            "• <b>WebP</b>: Animated sticker format for Telegram.\n"
            "• <b>GIF</b>: Animation that works in any messenger.\n"
            "• <b>MP4</b>: In video format (on a non-transparent background).\n\n"
            "Commands:\n"
            "/lang — Change language\n"
            "/format — Set default format\n"
            "/history — Recent downloads\n"
            "/stats — Your statistics\n"
            "/invite — Invite friends\n"
            "/help — This guide"
        ),
        "select_lang": "Please select a language:",
        "lang_updated": "Language successfully changed: <tg-emoji emoji-id='5202021044105257611'>🇺🇸</tg-emoji> English",
        "select_format": "Select format:",
        "select_format_default": "Select format: <i>(default: <b>{fmt}</b>)</i>",
        "select_format_static": "Static sticker — choose PNG, WebP or ZIP:",
        "select_another": "Need another format?",
        "batch_select_format": "<b>{count} emojis</b> detected — select format for all:",
        "batch_queued": "{count} emojis added to queue",
        "batch_expired": "Request expired. Please send the emojis again.",
        "processing": "Processing... {progress_bar} {percent}%",
        "converting": "Converting: {format}",
        "done": "Done! <tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji>",
        "error": "An error occurred: {error}",
        "error_timeout": "<tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji> Timed out. Please try again later.",
        "error_too_large": "<tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji> File too large (max 20 MB).",
        "error_unsupported": "<tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji> Unsupported format.",
        "queue": "<tg-emoji emoji-id='5206356981094310220'>⏳</tg-emoji> Bot is busy. You are in queue...",
        "turn": "Your turn has come! Let's start...",
        "cancel": "Cancel",
        "cancelled": "<tg-emoji emoji-id='5463131536461144809'>🛑</tg-emoji> Process cancelled.",
        "not_animated": "<tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji> Only animated (TGS) and video stickers are accepted.",
        "pack_ask": "This emoji belongs to the set <b>{name}</b>. Do you want to download it in full?",
        "pack_btn": "Download full pack (.zip)",
        "pack_loading": "<tg-emoji emoji-id='5778672437122045013'>📦</tg-emoji> Loading pack ({current}/{total})...",
        "pack_preview": (
            "<tg-emoji emoji-id='5778672437122045013'>📦</tg-emoji> <b>{name}</b>\n\n"
            "<tg-emoji emoji-id='5296265790654264117'>📊</tg-emoji> Stickers: <b>{count}</b>\n"
            "<tg-emoji emoji-id='5373342633798167891'>💾</tg-emoji> Estimated size: ~<b>{size} MB</b>\n\n"
            "Confirm download?"
        ),
        "pack_confirm": "Download",
        "pack_cancel_btn": "Cancel",
        "error_file_lost": "Sorry, file data has been removed from cache. Please send the emoji again. <tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji>",
        "error_recovery": "An error occurred during file recovery. Please try again.",
        "processing_video": "<tg-emoji emoji-id='5375464961822695044'>🎬</tg-emoji> Analyzing video {percent}%\n{progress_bar}\n<i>This may take a while...</i>",
        "video_done": "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> Video sticker is ready! You can add it to your pack via @Stickers bot.",
        "video_error": "<tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji> Error converting video. Please try another video.",
        "format_current": "Current default format: <b>{fmt}</b>\n\nSelect to change:",
        "format_not_set": "No default format set.\n\nSelect one (will be applied automatically):",
        "format_set": "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> Default format set: <b>{fmt}</b>",
        "format_cleared": "Default format cleared.",
        "format_none_btn": "Clear",
        "history": "<tg-emoji emoji-id='5226512880362332956'>📖</tg-emoji> <b>Last {count} downloads:</b>\n\n{items}",
        "history_empty": "No downloads yet.\n\nSend the bot an animated emoji!",
        "history_item": "{n}. <b>{fmt}</b> — <code>{emoji_id}</code> — {date}",
        "stats_user": (
            "<tg-emoji emoji-id='5296265790654264117'>📊</tg-emoji> <b>Your statistics:</b>\n\n"
            "<tg-emoji emoji-id='4927168846835483197'>📥</tg-emoji> Total downloads: <code>{total}</code>\n"
            "<tg-emoji emoji-id='5274055917766202507'>📅</tg-emoji> Joined: {joined}\n"
            "<tg-emoji emoji-id='5310278924616356636'>🎯</tg-emoji> Favorite format: <b>{fav_format}</b>\n"
            "<tg-emoji emoji-id='5341715473882955310'>🔧</tg-emoji> Default format: <b>{pref_format}</b>\n"
            "<tg-emoji emoji-id='6001526766714227911'>👥</tg-emoji> Referrals: <code>{referrals}</code>\n"
            "<tg-emoji emoji-id='4929214028657460019'>🔖</tg-emoji> Subscription: {subscription}\n\n"
            "{format_stats}"
        ),
        "stats_formats": "<b>By format:</b>\n{items}",
        "stats_format_item": "  • {fmt}: {count}",
        "stats_no_downloads": "No downloads yet.",
        "invite_text": (
            "<tg-emoji emoji-id='6008263495932448198'>👋</tg-emoji> <b>Invite your friends!</b>\n\n"
            "Share this link:\n"
            "<code>{link}</code>\n\n"
            "Registered via your link: <code>{count}</code> people"
        ),
        # Premium
        "limit_reached": (
            "<tg-emoji emoji-id='5377620300965888937'>⚠️</tg-emoji> Daily limit reached ({used}/{limit}).\n"
            "Get Premium or try again tomorrow."
        ),
        "upgrade_prompt": (
            "<tg-emoji emoji-id='5343636681473935403'>💎</tg-emoji> <b>TezEmoji Premium</b> — unlimited conversions!\n\n"
            "Just <b>99 <tg-emoji emoji-id='5229227046290343318'>⭐</tg-emoji></b>/month"
        ),
        "premium_plans": (
            "<tg-emoji emoji-id='5343636681473935403'>💎</tg-emoji> <b>TezEmoji Premium</b>\n\n"
            "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> No daily limit\n"
            "<tg-emoji emoji-id='5348095454527635884'>✅</tg-emoji> Unlimited conversions\n\n"
            "<b>Plans:</b>"
        ),
        "premium_desc": "Unlimited conversions, no daily restrictions.",
        "premium_activated": "<tg-emoji emoji-id='5219811335516208868'>🎉</tg-emoji> Premium activated! Valid for <b>{days} days</b>.",
        "premium_status": "<tg-emoji emoji-id='5343636681473935403'>💎</tg-emoji> You have Premium!\n\n<tg-emoji emoji-id='5206356981094310220'>⏳</tg-emoji> Valid until: <b>{expires}</b>",
        "premium_line": "<tg-emoji emoji-id='5343636681473935403'>💎</tg-emoji> Premium",
        "free_line": "<tg-emoji emoji-id='5220112408428689309'>🆓</tg-emoji> Free ({used}/{limit} today)",
        # Promo codes
        "promo_btn": "Promo code",
        "promo_enter_code": (
            "<tg-emoji emoji-id='5778672437122045013'>📦</tg-emoji> <b>Enter your promo code:</b>\n\n"
            "Format: <code>TEZ-XXXXXX</code>"
        ),
        "promo_cancel_btn": "Cancel",
        "promo_not_found": "<tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji> Promo code not found.",
        "promo_inactive": "<tg-emoji emoji-id='5852812849780362931'>❌</tg-emoji> This promo code is inactive.",
        "promo_expired": "<tg-emoji emoji-id='5377620300965888937'>⚠️</tg-emoji> This promo code has expired.",
        "promo_exhausted": "<tg-emoji emoji-id='5377620300965888937'>⚠️</tg-emoji> This promo code has reached its usage limit.",
        "promo_already_used": "<tg-emoji emoji-id='5377620300965888937'>⚠️</tg-emoji> You have already used this promo code.",
        "promo_activated": (
            "<tg-emoji emoji-id='5219811335516208868'>🎉</tg-emoji> Promo code successfully activated!\n\n"
            "<tg-emoji emoji-id='5343636681473935403'>💎</tg-emoji> Premium for <b>{months} month(s)</b> ({days} days) granted."
        ),
        # Referral milestone
        "referral_milestone": (
            "<tg-emoji emoji-id='5219811335516208868'>🎉</tg-emoji> <b>Congratulations!</b>\n\n"
            "You've invited <b>{count}</b> friends!\n"
            "<tg-emoji emoji-id='5343636681473935403'>💎</tg-emoji> As a reward, you've received <b>1 month of Premium</b>!"
        ),
        "invite_milestone_hint": (
            "<tg-emoji emoji-id='5343636681473935403'>💎</tg-emoji> Every <b>10 referrals</b> = <b>1 month Premium</b> as a gift!"
        ),
    }
}

def get_text(key, lang="uz", **kwargs):
    """Returns the localized text for a key."""
    lang_texts = TEXTS.get(lang, TEXTS["uz"])
    text = lang_texts.get(key, TEXTS["uz"].get(key, key))
    if kwargs:
        return text.format(**kwargs)
    return text

def get_progress_bar(percent, length=10):
    """Generates a progress bar string."""
    filled_length = int(length * percent // 100)
    bar = "▓" * filled_length + "░" * (length - filled_length)
    return bar
