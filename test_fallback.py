import json
from tezemoji.modules.shared.texts import get_text, TEXTS

# force remove welcome from tr
if 'tr' in TEXTS and 'welcome' in TEXTS['tr']:
    del TEXTS['tr']['welcome']

print("Fallback:", get_text("welcome", "tr"))
