"""The repository ships only the sops config and a placeholder example, never a secret."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_sops_creation_rule_targets_encrypted_files_only() -> None:
    text = (ROOT / ".sops.yaml").read_text(encoding="utf-8")
    assert r"deploy/secrets/.*\.enc\.ya?ml$" in text
    recipients = re.findall(r"age: (\S+)", text)
    assert recipients, "no age recipient"
    assert all(re.fullmatch(r"age1[0-9a-z]+", r) for r in recipients)  # public key only
    assert "REPLACE" not in text


def test_example_secrets_hold_placeholders_only() -> None:
    lines = [
        line
        for line in (ROOT / "deploy" / "secrets" / "example.yaml").read_text("utf-8").splitlines()
        if line and not line.startswith("#")
    ]
    assert lines, "example has no entries"
    for line in lines:
        key, _, value = line.partition(": ")
        assert re.fullmatch(r"[A-Z_]+", key), line
        assert value == "REPLACE_ME", f"non-placeholder value for {key}"


def test_no_encrypted_or_private_key_material_is_committed() -> None:
    committed = [p for p in (ROOT / "deploy" / "secrets").iterdir() if p.name != "README.md"]
    assert all(p.name == "example.yaml" for p in committed)
