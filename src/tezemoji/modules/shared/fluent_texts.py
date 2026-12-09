"""Fluent (.ftl) bundles for the locales. The JSON locales remain the runtime source for now."""

from __future__ import annotations

from pathlib import Path

from fluent.runtime import FluentBundle, FluentResource, resolver

# fluent.runtime 0.4.0 caps an argument at 2500 characters and silently renders longer ones as {???}.
resolver.MAX_PART_LENGTH = 1_000_000

_FLUENT_DIR = Path(__file__).resolve().parents[4] / "locales" / "fluent"


def load_fluent_bundle(lang: str = "uz", *, draft: bool = False) -> FluentBundle:
    """Bundle for one locale. draft=True loads the owner-review draft (not parity-gated)."""
    name = f"{lang}.draft.ftl" if draft else f"{lang}.ftl"
    source = (_FLUENT_DIR / lang / name).read_text(encoding="utf-8")
    bundle = FluentBundle([lang], use_isolating=False)
    bundle.add_resource(FluentResource(source))
    return bundle
