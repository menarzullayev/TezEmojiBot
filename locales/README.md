# Locales

Each file is a JSON dictionary mapping message keys to translated strings.

## Adding a new language

1. Copy `uz.json` to `<lang_code>.json` (e.g. `tr.json` for Turkish)
2. Translate all values — **do not change keys**
3. Keep `{placeholders}` exactly as they appear (e.g. `{bot_username}`, `{count}`)
4. Restart the bot — `texts.py` auto-loads all `.json` files in this directory

## Placeholder syntax

```json
"processing": "Ishlanmoqda... {progress_bar} {percent}%"
```

Placeholders are filled by `get_text(key, lang, progress_bar=..., percent=...)`.

## Supported languages

| File    | Language   |
|---------|------------|
| uz.json | O'zbek     |
| ru.json | Русский    |
| en.json | English    |
