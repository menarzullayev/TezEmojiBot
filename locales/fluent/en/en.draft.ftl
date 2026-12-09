# DRAFT - owner review required.
# Generated from locales/en.json. Not loaded at runtime; parity is not enforced.

welcome =
    👋 Hello, <b>{ $name }</b>! I am <b>{ $bot_username }</b>.
    
    Send me any Telegram sticker or premium emoji, and I will download it for you in image, video, or archive format.
    
    👇 To get started, send a sticker using the field below.
help =
    📖 <b>Guide:</b>
    
    1. Send any animated emoji or sticker to the bot.
    2. Choose the desired format or click 'All'.
    3. The bot will prepare the file and send it to you.
    
    <b>About Formats:</b>
    • <b>TGS</b>: Original Telegram Lottie animation file.
    • <b>ZIP</b>: Archive of TGS and JSON files.
    • <b>WebP</b>: Animated sticker format for Telegram.
    • <b>GIF</b>: Animation that works in any messenger.
    • <b>MP4</b>: In video format (on a non-transparent background).
    
    Commands:
    /lang — Change language
    /format — Set default format
    /quality — Output quality (Low/Medium/High)
    /tosticker — Image → Sticker
    /history — Recent downloads
    /stats — Your statistics
    /invite — Invite friends
    /help — This guide
select_lang = Please select a language:
lang_updated = Language successfully changed: 🇺🇸 English
select_format = 🎞 Animated sticker! Which format do you want?
select_format_default = 🎞 Animated sticker! <i>(default: <b>{ $fmt }</b>)</i>
select_format_static = 🖼 Static sticker! Which format do you want?
select_another = Need another format?
batch_select_format = <b>{ $count }{" "}emojis</b> detected — select format for all:
batch_queued = { $count }{" "}emojis added to queue
batch_expired = Request expired. Please send the emojis again.
processing = Processing...{" "}{ $progress_bar }{" "}{ $percent }%
converting = Converting:{" "}{ $format }
done = Done! ✅
error = An error occurred:{" "}{ $error }
error_timeout = ❌ Timed out. Please try again later.
error_too_large = ❌ File too large (max 20 MB).
error_unsupported = ❌ Unsupported format.
error_not_sticker = This is plain text 😅. Send me a Telegram sticker or Premium emoji to get started.
queue = ⏳ Bot is busy. You are in queue...
turn = Your turn has come! Let's start...
cancel = Cancel
cancelled = 🛑 Process cancelled.
not_animated = ❌ Only animated (TGS) and video stickers are accepted.
pack_ask = This emoji belongs to the set <b>{ $name }</b>. Do you want to download it in full?
pack_btn = Download full pack (.zip)
pack_loading = 📦 Loading pack ({ $current }/{ $total })...
pack_preview =
    📦 <b>{ $name }</b>
    
    📊 Stickers: <b>{ $count }</b>
    💾 Estimated size: ~<b>{ $size }{" "}MB</b>
    
    Confirm download?
pack_confirm = Download
pack_cancel_btn = Cancel
error_file_lost = Sorry, file data has been removed from cache. Please send the emoji again. ❌
error_recovery = An error occurred during file recovery. Please try again.
processing_video =
    🎬 Analyzing video{" "}{ $percent }%
    { $progress_bar }
    <i>This may take a while...</i>
video_done = ✅ Video sticker is ready! You can add it to your pack via @Stickers bot.
video_error = ❌ Error converting video. Please try another video.
format_current =
    Current default format: <b>{ $fmt }</b>
    
    Select to change:
format_not_set =
    No default format set.
    
    Select one (will be applied automatically):
format_set = ✅ Default format set: <b>{ $fmt }</b>
format_cleared = Default format cleared.
format_none_btn = Clear
history =
    📖 <b>Last{" "}{ $count }{" "}downloads:</b>
    
    { $items }
history_empty =
    No downloads yet.
    
    Send the bot an animated emoji!
history_item = { $n }{"."} <b>{ $fmt }</b> — <code>{ $emoji_id }</code> —{" "}{ $date }
stats_user =
    📊 <b>Your statistics:</b>
    
    📥 Total downloads: <code>{ $total }</code>
    📅 Joined:{" "}{ $joined }
    🎯 Favorite format: <b>{ $fav_format }</b>
    🔧 Default format: <b>{ $pref_format }</b>
    👥 Referrals: <code>{ $referrals }</code>
    🔖 Subscription:{" "}{ $subscription }
    
    { $format_stats }
stats_formats =
    <b>By format:</b>
    { $items }
stats_format_item = {" "}{" "}•{" "}{ $fmt }:{" "}{ $count }
stats_no_downloads = No downloads yet.
invite_text =
    👋 <b>Invite your friends!</b>
    
    Share this link:
    <code>{ $link }</code>
    
    Registered via your link: <code>{ $count }</code> people
limit_reached =
    ⚠️ Daily limit reached ({ $used }/{ $limit }).
    Get Premium or try again tomorrow.
upgrade_prompt =
    💎 <b>TezEmoji Premium</b> — unlimited conversions!
    
    Just <b>99 ⭐</b>/month
premium_plans =
    💎 <b>TezEmoji Premium</b>
    
    ✅ No daily limit
    ✅ Unlimited conversions
    
    <b>Plans:</b>
premium_desc = Unlimited conversions, no daily restrictions.
premium_activated = 🎉 Premium activated! Valid for <b>{ $days }{" "}days</b>.
premium_status =
    💎 You have Premium!
    
    ⏳ Valid until: <b>{ $expires }</b>
premium_line = 💎 Premium
free_line = 🆓 Free ({ $used }/{ $limit }{" "}today)
promo_btn = Promo code
promo_enter_code =
    📦 <b>Enter your promo code:</b>
    
    Format: <code>TEZ-XXXXXX</code>
promo_cancel_btn = Cancel
promo_not_found = ❌ Promo code not found.
promo_inactive = ❌ This promo code is inactive.
promo_expired = ⚠️ This promo code has expired.
promo_exhausted = ⚠️ This promo code has reached its usage limit.
promo_already_used = ⚠️ You have already used this promo code.
promo_activated =
    🎉 Promo code successfully activated!
    
    💎 Premium for <b>{ $months }{" "}month(s)</b> ({ $days }{" "}days) granted.
referral_milestone =
    🎉 <b>Congratulations!</b>
    
    You've invited <b>{ $count }</b> friends!
    💎 As a reward, you've received <b>1 month of Premium</b>!
invite_milestone_hint = 💎 Every <b>10 referrals</b> = <b>1 month Premium</b> as a gift!
ad_set = ✅ Ad set. Will be sent every <b>{ $interval }</b> downloads.
ad_removed = ✅ Ad disabled.
ad_interval_set = ✅ Ad interval changed to <b>{ $interval }</b> downloads.
setad_prompt =
    Send the message to use as an ad (text, photo, video or GIF).
    
    Cancel: /cancel
setad_current = Ad is active. Send a new message to replace it or <b>/setad off</b> to disable.
setad_none = No active ad is set.
select_quality = Select quality:
quality_low = 🏷 Low (256×256, small file)
quality_medium = 🏷 Medium (512×512, standard)
quality_high = 🏷 High (1024×1024, large)
quality_set = ✅ Quality: <b>{ $quality }</b>
img_to_sticker_prompt =
    🖼 Send an image — I will convert it to a sticker (512×512 WebP).
    
    Cancel: /cancel
img_to_sticker_done = ✅ Sticker is ready! Add it to your pack via @Stickers.
img_to_sticker_error = ❌ Conversion failed. Try a different image.
cmd_tosticker = Image to sticker
format_apng = APNG — animated PNG for Discord/iMessage
format_emoji = Emoji — 100×100 custom emoji size
error_generic = ❌ Something went wrong. Please try again later.
error_banned = ❌ You are banned.
lang_select_prompt =
    { $en_b }🇬🇧 Please select your language{ $en_e }
    { $uz_b }🇺🇿 Iltimos, tilni tanlang{ $uz_e }
    { $ru_b }🇷🇺 Пожалуйста, выберите язык{ $ru_e }
    { $tr_b }🇹🇷 Lütfen dilinizi seçin{ $tr_e }
welcome_after_lang =
    👋 Hello, <b>{ $name }</b>! <b>Welcome to TezEmojiBot!</b>
    
    Send any Telegram <b>sticker</b> or <b>premium emoji</b> — I'll convert it to your desired format.
    
    👇 To get started, send a sticker using the field below.
deep_link_promo = 🎁 You've received Premium features via promo code! Code: <code>{ $code }</code>
deep_link_campaign = 🎊 <b>{ $name }</b> campaign — special features await you!
welcome_after_lang_v1 =
    👋 Hello, <b>{ $name }</b>! <b>Welcome to TezEmojiBot!</b>
    
    Send any Telegram <b>sticker</b> or <b>premium emoji</b> — I'll convert it to your desired format.
    
    👇 To get started, send a sticker using the field below.
welcome_after_lang_v2 =
    👋 <b>{ $name }</b>, all set!
    
    Send me any <b>sticker</b> — I'll convert it in 5 seconds.
    
    ✅ ZIP · TGS · GIF · WebP · MP4
    
    👇 Drop a sticker now!
select_format_video = 📹 Video sticker! Which format do you want?
error_sent_photo =
    🖼 That's a photo 😅. I only process stickers and Premium emojis.
    
    Send me a sticker or a t.me/addstickers/... link!
error_sent_media =
    I only process stickers and Premium emojis 😅
    
    Send me a Telegram sticker or Premium emoji.
processing_shared = ⚠️ This sticker is being processed now. Please wait...
