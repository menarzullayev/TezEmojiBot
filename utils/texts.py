import config

TEXTS = {
    "uz": {
        "welcome": (
            "👋 Salom! Men {bot_username} man.\n\n"
            "Menga premium emoji yoki stiker yuboring, men sizga barcha formatlarda taqdim etaman:\n"
            "✅ .zip (Arxiv)\n"
            "✅ .tgs (Lottie)\n"
            "✅ .webp (Rasm)\n"
            "✅ .gif (Animatsiya)\n"
            "✅ .mp4 (Video)\n\n"
            "Shuningdek, butun packni yuklab olishim ham mumkin!"
        ),
        "help": (
            "📖 <b>Yo'riqnoma:</b>\n\n"
            "1. Botga istalgan animatsiyali emoji yoki stiker yuboring.\n"
            "2. Kerakli formatni tanlang yoki 'Hammasi' tugmasini bosing.\n"
            "3. Bot faylni tayyorlab sizga yuboradi.\n\n"
            "<b>Formatlar haqida:</b>\n"
            "• <b>ZIP</b>: TGS va JSON fayllari arxivi.\n"
            "• <b>WebP</b>: Telegram uchun animatsiyali stiker formati.\n"
            "• <b>GIF</b>: Har qanday messenjerda ishlaydigan animatsiya.\n"
            "• <b>MP4</b>: Video formatida (shaffof bo'lmagan fonda).\n\n"
            "Buyruqlar:\n"
            "/lang - Tilni o'zgartirish\n"
            "/help - Ushbu yo'riqnoma"
        ),
        "select_lang": "Iltimos, tilni tanlang:",
        "lang_updated": "Til muvaffaqiyatli o'zgartirildi: 🇺🇿 O'zbekcha",
        "select_format": "Formatni tanlang:",
        "processing": "Ishlanmoqda... {progress_bar} {percent}%",
        "converting": "Konvertatsiya qilinmoqda: {format}",
        "done": "Tayyor! ✅",
        "error": "Xatolik yuz berdi: {error}",
        "queue": "⏳ Bot band. Navbatda turibsiz...",
        "turn": "Sizning navbatingiz keldi! Boshladik...",
        "cancel": "❌ Bekor qilish",
        "cancelled": "Jarayon bekor qilindi. 🛑",
        "pack_ask": "Ushbu emoji <b>{name}</b> to'plamiga tegishli. To'liq yuklashni xohlaysizmi?",
        "pack_btn": "To'liq packni yuklash (.zip)",
        "pack_loading": "📦 Pack yuklanmoqda ({current}/{total})...",
    },
    "ru": {
        "welcome": (
            "👋 Привет! Я {bot_username}.\n\n"
            "Отправьте мне премиум-эмодзи или стикер, и я предоставлю его во всех форматах:\n"
            "✅ .zip (Архив)\n"
            "✅ .tgs (Lottie)\n"
            "✅ .webp (Изображение)\n"
            "✅ .gif (Анимация)\n"
            "✅ .mp4 (Видео)\n\n"
            "Также я могу скачать весь пак целиком!"
        ),
        "help": (
            "📖 <b>Инструкция:</b>\n\n"
            "1. Отправьте боту любой анимированный эмодзи или стикер.\n"
            "2. Выберите нужный формат или нажмите кнопку 'Все'.\n"
            "3. Бот подготовит файл и отправит его вам.\n\n"
            "<b>О форматах:</b>\n"
            "• <b>ZIP</b>: Архив файлов TGS и JSON.\n"
            "• <b>WebP</b>: Формат анимированных стикеров для Telegram.\n"
            "• <b>GIF</b>: Анимация, работающая в любом мессенджере.\n"
            "• <b>MP4</b>: В формате видео (на непрозрачном фоне).\n\n"
            "Команды:\n"
            "/lang - Изменить язык\n"
            "/help - Эта инструкция"
        ),
        "select_lang": "Пожалуйста, выберите язык:",
        "lang_updated": "Язык успешно изменен: 🇷🇺 Русский",
        "select_format": "Выберите формат:",
        "processing": "Обработка... {progress_bar} {percent}%",
        "converting": "Конвертация: {format}",
        "done": "Готово! ✅",
        "error": "Произошла ошибка: {error}",
        "queue": "⏳ Бот занят. Вы в очереди...",
        "turn": "Ваша очередь пришла! Начинаем...",
        "cancel": "❌ Отмена",
        "cancelled": "Процесс отменен. 🛑",
        "pack_ask": "Этот эмодзи принадлежит набору <b>{name}</b>. Хотите скачать его целиком?",
        "pack_btn": "Скачать весь пак (.zip)",
        "pack_loading": "📦 Загрузка пака ({current}/{total})...",
    },
    "en": {
        "welcome": (
            "👋 Hello! I am {bot_username}.\n\n"
            "Send me a premium emoji or sticker, and I will provide it in all formats:\n"
            "✅ .zip (Archive)\n"
            "✅ .tgs (Lottie)\n"
            "✅ .webp (Image)\n"
            "✅ .gif (Animation)\n"
            "✅ .mp4 (Video)\n\n"
            "I can also download the entire pack!"
        ),
        "help": (
            "📖 <b>Guide:</b>\n\n"
            "1. Send any animated emoji or sticker to the bot.\n"
            "2. Choose the desired format or click 'All'.\n"
            "3. The bot will prepare the file and send it to you.\n\n"
            "<b>About Formats:</b>\n"
            "• <b>ZIP</b>: Archive of TGS and JSON files.\n"
            "• <b>WebP</b>: Animated sticker format for Telegram.\n"
            "• <b>GIF</b>: Animation that works in any messenger.\n"
            "• <b>MP4</b>: In video format (on a non-transparent background).\n\n"
            "Commands:\n"
            "/lang - Change language\n"
            "/help - This guide"
        ),
        "select_lang": "Please select a language:",
        "lang_updated": "Language successfully changed: 🇺🇸 English",
        "select_format": "Select format:",
        "processing": "Processing... {progress_bar} {percent}%",
        "converting": "Converting: {format}",
        "done": "Done! ✅",
        "error": "An error occurred: {error}",
        "queue": "⏳ Bot is busy. You are in queue...",
        "turn": "Your turn has come! Let's start...",
        "cancel": "❌ Cancel",
        "cancelled": "Process cancelled. 🛑",
        "pack_ask": "This emoji belongs to the set <b>{name}</b>. Do you want to download it in full?",
        "pack_btn": "Download full pack (.zip)",
        "pack_loading": "📦 Loading pack ({current}/{total})...",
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
