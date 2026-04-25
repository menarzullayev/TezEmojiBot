import json

locales = {
    "en": {
        "welcome": "👋 Hello, {name}! I am {bot_username}.\n\nSend me a premium emoji or sticker, and I will provide it in all formats:\n✅ 📦 .zip (Archive)\n✅ 🎞 .tgs (Lottie)\n✅ 🖼 .webp (Image)\n✅ 🎞 .gif (Animation)\n✅ 📹 .mp4 (Video)\n\nI can also download the entire pack!",
        "welcome_after_lang": "👋 Hello, <b>{name}</b>! <b>Welcome to TezEmojiBot!</b>\n\nSend any Telegram <b>sticker</b> or <b>premium emoji</b> — I'll convert it to your desired format.\n\n🎯 To get started, send a sticker."
    },
    "uz": {
        "welcome": "👋 Salom, {name}! Men {bot_username} man.\n\nMenga premium emoji yoki stiker yuboring, men sizga barcha formatlarda taqdim etaman:\n✅ �� .zip (Arxiv)\n✅ 🎞 .tgs (Lottie)\n✅ 🖼 .webp (Rasm)\n✅ 🎞 .gif (Animatsiya)\n✅ 📹 .mp4 (Video)\n\nShuningdek, butun packni yuklab olishim ham mumkin!",
        "welcome_after_lang": "👋 Salom, <b>{name}</b>! <b>TezEmojiBot'ga xush kelibsiz!</b>\n\nIstalgan Telegram <b>stiker</b> yoki <b>premium emoji</b> yuboring — men kerakli formatga o'girib beraman.\n\n🎯 Boshlash uchun bitta stiker yuboring."
    },
    "ru": {
        "welcome": "👋 Привет, {name}! Я {bot_username}.\n\nОтправьте мне премиум-эмодзи или стикер, и я предоставлю его во всех форматах:\n✅ 📦 .zip (Архив)\n✅ 🎞 .tgs (Lottie)\n✅ 🖼 .webp (Изображение)\n✅ 🎞 .gif (Анимация)\n✅ 📹 .mp4 (Видео)\n\nТакже я могу скачать весь пак целиком!",
        "welcome_after_lang": "👋 Привет, <b>{name}</b>! <b>Добро пожаловать в TezEmojiBot!</b>\n\nОтправьте любой <b>стикер</b> или <b>premium emoji</b> — я конвертирую в нужный формат.\n\n🎯 Чтобы начать — отправьте один стикер."
    },
    "tr": {
        "welcome": "👋 Merhaba, {name}! Ben {bot_username}.\n\nBana premium emoji veya sticker gönderin, size tüm formatlarda sunayım:\n✅ �� .zip (Arşiv)\n✅ 🎞 .tgs (Lottie)\n✅ 🖼 .webp (Resim)\n✅ 🎞 .gif (Animasyon)\n✅ 📹 .mp4 (Video)\n\nAyrıca tüm paketi de indirebilirim!",
        "welcome_after_lang": "👋 Merhaba, <b>{name}</b>! <b>TezEmojiBot'a hoş geldiniz!</b>\n\nHerhangi bir Telegram <b>sticker</b> veya <b>premium emoji</b> gönderin — istediğiniz formata çevireyim.\n\n🎯 Başlamak için bir sticker gönderin."
    }
}

for lang, changes in locales.items():
    filename = f"locales/{lang}.json"
    with open(filename, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    data["welcome"] = changes["welcome"]
    data["welcome_after_lang"] = changes["welcome_after_lang"]
    
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

print("JSON files updated.")
