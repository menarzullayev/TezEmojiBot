"""fluent.runtime 0.4.0 turns an argument longer than 2500 characters into `{???}`.

The fix lives in the module that builds the bundles (tezemoji.modules.shared.fluent_texts). This
test fails without that line: the argument comes out as `{???}` instead of the full text.
"""

from tezemoji.modules.shared.fluent_texts import load_fluent_bundle


def test_six_thousand_character_argument_renders_complete() -> None:
    bundle = load_fluent_bundle("uz")
    value = "ab" * 3000  # 6000 characters, above the library's 2500 default
    rendered, errors = bundle.format_pattern(bundle.get_message("error").value, {"error": value})
    assert errors == []
    assert value in rendered
    assert "{???}" not in rendered
