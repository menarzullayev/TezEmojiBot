"""fluent.runtime 0.4.0 turns an argument longer than 2500 characters into `{???}`.

The fix lives in the module that builds the bundles (tezemoji.modules.shared.fluent_texts). This
test fails without that line: the argument comes out as `{???}` instead of the full text.
"""

from tezemoji.modules.shared.fluent_texts import load_fluent_bundle


def test_six_thousand_character_argument_renders_complete() -> None:
    bundle = load_fluent_bundle("uz")
    value = "ab" * 3000  # 6000 characters, above the library's 2500 default
    pattern = bundle.get_message("error").value
    assert pattern is not None
    rendered, errors = bundle.format_pattern(pattern, {"error": value})
    text = str(rendered)
    assert errors == []
    assert value in text
    assert "{???}" not in text
