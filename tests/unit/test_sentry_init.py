"""init_sentry must work with the installed sentry-sdk: unknown options raise TypeError at start-up."""

from typing import Any, cast

import sentry_sdk

from tezemoji.infrastructure.observability import sentry


def test_init_sentry_accepts_its_own_options(monkeypatch):
    cfg = cast(Any, sentry).config
    monkeypatch.setattr(cfg, "SENTRY_DSN", "https://key@localhost/1", raising=False)
    sentry.init_sentry()
    try:
        options = sentry_sdk.get_client().options
        assert options["traces_sample_rate"] == 0.1
        assert options["profile_session_sample_rate"] == 0.1
        assert options["profile_lifecycle"] == "trace"
    finally:
        sentry_sdk.init()  # drop the test client


def test_init_sentry_is_a_no_op_without_a_dsn(monkeypatch):
    calls = []
    cfg = cast(Any, sentry).config
    monkeypatch.setattr(cfg, "SENTRY_DSN", "", raising=False)
    sdk = cast(Any, sentry).sentry_sdk
    monkeypatch.setattr(sdk, "init", lambda **kw: calls.append(kw))
    sentry.init_sentry()
    assert calls == []
