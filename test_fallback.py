from tezemoji.modules.shared.texts import TEXTS, get_text

# force remove welcome from tr
if "tr" in TEXTS and "welcome" in TEXTS["tr"]:
    del TEXTS["tr"]["welcome"]

print("Fallback:", get_text("welcome", "tr"))
