"""i18n module — tr() lookup, fallback chain, format placeholders.

We test the contract:
  1. Active language wins.
  2. Missing key in active language → fallback to English.
  3. Missing key in English too → return the key itself (visible gap).
  4. Format placeholders work and don't crash on bad args.
  5. ``set_active_language`` is process-wide and resettable.
"""

from __future__ import annotations

import pytest

from app.client.i18n import (
    LABELS,
    UI_LANGUAGES,
    get_active_language,
    set_active_language,
    tr,
)


@pytest.fixture(autouse=True)
def reset_language():
    """Each test starts with English so cross-test state doesn't leak."""
    set_active_language("en")
    yield
    set_active_language("en")


def test_active_language_lookup():
    set_active_language("es")
    assert tr("pill.idle") == "Listo"
    set_active_language("en")
    assert tr("pill.idle") == "Idle"


def test_missing_key_in_active_lang_falls_back_to_english():
    # Inject a key only present in English to simulate a partial translation.
    LABELS["en"]["__test.only_en"] = "only english"
    try:
        set_active_language("es")
        assert tr("__test.only_en") == "only english"
    finally:
        LABELS["en"].pop("__test.only_en", None)


def test_missing_key_everywhere_returns_the_key_itself():
    """Visible gap, never a crash — we want to spot missing translations."""
    assert tr("__test.does_not_exist") == "__test.does_not_exist"


def test_unknown_language_falls_back_to_english():
    set_active_language("klingon")
    # Unknown lang → empty table → fallback to English
    assert tr("pill.idle") == "Idle"


def test_set_active_language_normalises_case():
    set_active_language("ES")
    assert get_active_language() == "es"
    assert tr("pill.idle") == "Listo"


def test_set_active_language_none_defaults_to_english():
    set_active_language("")
    assert get_active_language() == "en"


def test_format_placeholders():
    set_active_language("es")
    out = tr("settings.vram.free_of_total", free="9.2", total="24.0")
    assert "9.2" in out and "24.0" in out


def test_format_bad_args_returns_raw_text():
    """Wrong format arg shouldn't crash the UI."""
    # The vram key expects {free} and {total}; pass only {free} → KeyError
    # which we swallow, returning the unformatted text.
    set_active_language("en")
    out = tr("settings.vram.free_of_total", free="9.2")  # missing {total}
    # The raw string contains "{free}" placeholders — that's fine, we just
    # want to verify we didn't raise.
    assert isinstance(out, str)


def test_ui_languages_constant_shape():
    """Each UI_LANGUAGES entry is (code, display_name) — used by combobox."""
    assert len(UI_LANGUAGES) >= 2
    for code, name in UI_LANGUAGES:
        assert isinstance(code, str) and len(code) == 2
        assert isinstance(name, str) and len(name) > 0


def test_es_en_have_same_keys():
    """Translation completeness: every key in en must exist in es and vice versa.
    Catches partial translations during development."""
    en_keys = set(LABELS["en"].keys())
    es_keys = set(LABELS["es"].keys())
    only_in_en = en_keys - es_keys
    only_in_es = es_keys - en_keys
    assert not only_in_en, f"keys in en but not es: {only_in_en}"
    assert not only_in_es, f"keys in es but not en: {only_in_es}"
