# DRAFT - owner review required.
# Generated from locales/ru.json. Not loaded at runtime; parity is not enforced.

welcome =
    👋 Привет, <b>{ $name }</b>! Я <b>{ $bot_username }</b>.
    
    Отправьте мне любой стикер Telegram или премиум-эмодзи, и я скачаю его для вас в формате изображения, видео или архива.
    
    👇 Чтобы начать, отправьте стикер через поле ниже.
help =
    📖 <b>Инструкция:</b>
    
    1. Отправьте боту любой анимированный эмодзи или стикер.
    2. Выберите нужный формат или нажмите кнопку 'Все'.
    3. Бот подготовит файл и отправит его вам.
    
    <b>О форматах:</b>
    • <b>TGS</b>: Оригинальный файл анимации Lottie для Telegram.
    • <b>ZIP</b>: Архив файлов TGS и JSON.
    • <b>WebP</b>: Формат анимированных стикеров для Telegram.
    • <b>GIF</b>: Анимация, работающая в любом мессенджере.
    • <b>MP4</b>: В формате видео (на непрозрачном фоне).
    
    Команды:
    /lang — Изменить язык
    /format — Формат по умолчанию
    /quality — Качество вывода (Low/Medium/High)
    /tosticker — Изображение → Стикер
    /history — Последние загрузки
    /stats — Ваша статистика
    /invite — Пригласить друзей
    /help — Эта инструкция
select_lang = Пожалуйста, выберите язык:
lang_updated = Язык успешно изменен: 🇷🇺 Русский
select_format = 🎞 Анимированный стикер! В каком формате скачать?
select_format_default = 🎞 Анимированный стикер! <i>(по умолчанию: <b>{ $fmt }</b>)</i>
select_format_static = 🖼 Статичный стикер! В каком формате скачать?
select_another = Нужен ещё один формат?
batch_select_format = <b>{ $count }{" "}эмодзи</b> найдено — выберите формат для всех:
batch_queued = { $count }{" "}эмодзи добавлено в очередь
batch_expired = Запрос устарел. Пожалуйста, отправьте эмодзи снова.
processing = Обработка...{" "}{ $progress_bar }{" "}{ $percent }%
converting = Конвертация:{" "}{ $format }
done = Готово! ✅
error = Произошла ошибка:{" "}{ $error }
error_timeout = ❌ Время вышло. Попробуйте позже.
error_too_large = ❌ Файл слишком большой (макс 20 МБ).
error_unsupported = ❌ Неподдерживаемый формат.
error_not_sticker = Это просто текст 😅. Отправьте мне стикер Telegram или Premium эмодзи.
queue = ⏳ Бот занят. Вы в очереди...
turn = Ваша очередь пришла! Начинаем...
cancel = Отмена
cancelled = 🛑 Процесс отменен.
not_animated = ❌ Принимаются только анимированные (TGS) и видео-стикеры.
pack_ask = Этот эмодзи принадлежит набору <b>{ $name }</b>. Хотите скачать его целиком?
pack_btn = Скачать весь пак (.zip)
pack_loading = 📦 Загрузка пака ({ $current }/{ $total })...
pack_preview =
    📦 <b>{ $name }</b>
    
    📊 Стикеров: <b>{ $count }</b> шт.
    💾 Примерный размер: ~<b>{ $size }{" "}МБ</b>
    
    Подтвердите загрузку?
pack_confirm = Скачать
pack_cancel_btn = Отмена
error_file_lost = Извините, данные файла удалены из кэша. Пожалуйста, отправьте эмодзи еще раз. ❌
error_recovery = Произошла ошибка при восстановлении файла. Пожалуйста, попробуйте еще раз.
processing_video =
    🎬 Анализ видео{" "}{ $percent }%
    { $progress_bar }
    <i>Это может занять некоторое время...</i>
video_done = ✅ Видео-стикер готов! Вы можете добавить его в свой пак через бота @Stickers.
video_error = ❌ Ошибка при конвертации видео. Пожалуйста, попробуйте другое видео.
format_current =
    Текущий формат по умолчанию: <b>{ $fmt }</b>
    
    Выберите для изменения:
format_not_set =
    Формат по умолчанию не установлен.
    
    Выберите (будет применяться автоматически):
format_set = ✅ Формат по умолчанию установлен: <b>{ $fmt }</b>
format_cleared = Формат по умолчанию удалён.
format_none_btn = Сбросить
history =
    📖 <b>Последние{" "}{ $count }{" "}загрузок:</b>
    
    { $items }
history_empty =
    Загрузок пока нет.
    
    Отправьте боту анимированный эмодзи!
history_item = { $n }{"."} <b>{ $fmt }</b> — <code>{ $emoji_id }</code> —{" "}{ $date }
stats_user =
    📊 <b>Ваша статистика:</b>
    
    📥 Всего загрузок: <code>{ $total }</code>
    📅 Дата регистрации:{" "}{ $joined }
    🎯 Любимый формат: <b>{ $fav_format }</b>
    🔧 Формат по умолчанию: <b>{ $pref_format }</b>
    👥 Приглашено друзей: <code>{ $referrals }</code>
    🔖 Подписка:{" "}{ $subscription }
    
    { $format_stats }
stats_formats =
    <b>По форматам:</b>
    { $items }
stats_format_item = {" "}{" "}•{" "}{ $fmt }:{" "}{ $count }{" "}шт.
stats_no_downloads = Загрузок пока нет.
invite_text =
    👋 <b>Пригласите друзей!</b>
    
    Поделитесь ссылкой:
    <code>{ $link }</code>
    
    Зарегистрировано по вашей ссылке: <code>{ $count }</code> чел.
limit_reached =
    ⚠️ Достигнут дневной лимит ({ $used }/{ $limit }).
    Купите Premium или попробуйте завтра.
upgrade_prompt =
    💎 <b>TezEmoji Premium</b> — безлимитная конвертация!
    
    Всего <b>99 ⭐</b>/месяц
premium_plans =
    💎 <b>TezEmoji Premium</b>
    
    ✅ Без дневного лимита
    ✅ Безлимитная конвертация
    
    <b>Тарифы:</b>
premium_desc = Безлимитная конвертация, никаких дневных ограничений.
premium_activated = 🎉 Premium активирован! Действует <b>{ $days }{" "}дней</b>.
premium_status =
    💎 У вас есть Premium!
    
    ⏳ Действует до: <b>{ $expires }</b>
premium_line = 💎 Premium
free_line = 🆓 Бесплатно ({ $used }/{ $limit }{" "}сегодня)
promo_btn = Промо код
promo_enter_code =
    📦 <b>Введите ваш промо код:</b>
    
    Формат: <code>TEZ-XXXXXX</code>
promo_cancel_btn = Отмена
promo_not_found = ❌ Промо код не найден.
promo_inactive = ❌ Этот промо код неактивен.
promo_expired = ⚠️ Срок действия этого промо кода истёк.
promo_exhausted = ⚠️ Этот промо код достиг лимита использований.
promo_already_used = ⚠️ Вы уже использовали этот промо код.
promo_activated =
    🎉 Промо код успешно активирован!
    
    💎 Premium на <b>{ $months }{" "}мес.</b> ({ $days }{" "}дней) выдан.
referral_milestone =
    🎉 <b>Поздравляем!</b>
    
    Вы пригласили <b>{ $count }</b> друзей!
    💎 В подарок вам выдан <b>Premium на 1 месяц</b>!
invite_milestone_hint = 💎 Каждые <b>10 приглашений</b> = <b>1 месяц Premium</b> в подарок!
ad_set = ✅ Реклама установлена. Будет отправляться каждые <b>{ $interval }</b> загрузки.
ad_removed = ✅ Реклама отключена.
ad_interval_set = ✅ Интервал рекламы изменён на <b>{ $interval }</b> загрузок.
setad_prompt =
    Отправьте сообщение для рекламы (текст, фото, видео или GIF).
    
    Отмена: /cancel
setad_current = Реклама активна. Отправьте новое сообщение для замены или <b>/setad off</b> для отключения.
setad_none = Активная реклама не установлена.
select_quality = Выберите качество:
quality_low = 🏷 Low (256×256, маленький файл)
quality_medium = 🏷 Medium (512×512, стандарт)
quality_high = 🏷 High (1024×1024, большой)
quality_set = ✅ Качество: <b>{ $quality }</b>
img_to_sticker_prompt =
    🖼 Отправьте изображение — конвертирую в стикер (512×512 WebP).
    
    Отмена: /cancel
img_to_sticker_done = ✅ Стикер готов! Добавьте его в свой пакет через @Stickers.
img_to_sticker_error = ❌ Ошибка при конвертации. Попробуйте другое изображение.
cmd_tosticker = Изображение в стикер
format_apng = APNG — анимированный PNG для Discord/iMessage
format_emoji = Emoji — размер кастомного эмодзи 100×100
error_generic = ❌ Произошла ошибка. Попробуйте позже.
error_banned = ❌ Вы заблокированы.
lang_select_prompt =
    { $en_b }🇬🇧 Please select your language{ $en_e }
    { $uz_b }🇺🇿 Iltimos, tilni tanlang{ $uz_e }
    { $ru_b }🇷🇺 Пожалуйста, выберите язык{ $ru_e }
    { $tr_b }🇹🇷 Lütfen dilinizi seçin{ $tr_e }
welcome_after_lang =
    👋 Привет, <b>{ $name }</b>! <b>Добро пожаловать в TezEmojiBot!</b>
    
    Отправьте любой <b>стикер</b> или <b>premium emoji</b> — я конвертирую в нужный формат.
    
    👇 Чтобы начать, отправьте один стикер через поле ниже.
deep_link_promo = 🎁 Вы получили Premium возможности по промо коду! Код: <code>{ $code }</code>
deep_link_campaign = 🎊 Акция <b>{ $name }</b> — специальные возможности ждут вас!
welcome_after_lang_v1 =
    👋 Привет, <b>{ $name }</b>! <b>Добро пожаловать в TezEmojiBot!</b>
    
    Отправьте любой <b>стикер</b> или <b>premium emoji</b> — я конвертирую в нужный формат.
    
    👇 Чтобы начать, отправьте один стикер через поле ниже.
welcome_after_lang_v2 =
    👋 <b>{ $name }</b>, готово!
    
    Отправьте мне любой <b>стикер</b> — конвертирую за 5 секунд.
    
    ✅ ZIP · TGS · GIF · WebP · MP4
    
    👇 Кидайте стикер прямо сейчас!
select_format_video = 📹 Видео-стикер! В каком формате скачать?
error_sent_photo =
    🖼 Это фото 😅. Я обрабатываю только стикеры и Premium эмодзи.
    
    Отправьте стикер или ссылку t.me/addstickers/...
error_sent_media =
    Я обрабатываю только стикеры и Premium эмодзи 😅
    
    Отправьте стикер Telegram или Premium эмодзи.
processing_shared = ⚠️ Этот стикер сейчас обрабатывается. Пожалуйста, подождите...
