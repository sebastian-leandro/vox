"""Deterministic tests for runtime profile detection + fuzzy matching.

Profile names used here are fixtures only — they live in the tests, never in the
shipped code. detect_* is tested against temp files so it doesn't touch the real
machine; match_profile is tested as a pure function.
"""

import json

import pytest

from backend.tools.profiles import (
    PROFILE_MATCH_THRESHOLD, Profile,
    _detect_chromium, _detect_firefox, detect_profiles, match_profile,
)

# Realistic Vivaldi profile set (fixture — not in the repo's code).
VIVALDI = [
    Profile("Work", "Default"),
    Profile("data4sales", "Profile 1"),
    Profile("BDO", "Profile 2"),
    Profile("Personal", "Profile 3"),
]


# ---------------------------------------------------------------- fuzzy matching
@pytest.mark.parametrize("spoken, expected_value", [
    ("data4sales", "Profile 1"),
    ("data for sales", "Profile 1"),     # Whisper hears "4" as "for"
    ("personal", "Profile 3"),
    ("work", "Default"),
    ("bdo", "Profile 2"),
])
def test_match_resolves_to_correct_profile(spoken, expected_value):
    match, score = match_profile(spoken, VIVALDI)
    assert match is not None
    assert match.launch_value == expected_value
    assert score >= PROFILE_MATCH_THRESHOLD


def test_match_low_confidence_stays_below_threshold():
    # Nonsense that resembles no profile must NOT cross the bar (→ open default).
    _, score = match_profile("spotify reggaeton playlist", VIVALDI)
    assert score < PROFILE_MATCH_THRESHOLD


def test_match_no_candidates():
    assert match_profile("whatever", []) == (None, 0.0)


# --------------------------------------------------------------- chromium detect
def test_detect_chromium_parses_local_state(tmp_path):
    ls = tmp_path / "Local State"
    ls.write_text(json.dumps({"profile": {"info_cache": {
        "Default": {"name": "Work"},
        "Profile 1": {"name": "data4sales"},
    }}}))
    profs = _detect_chromium(ls)
    assert Profile("Work", "Default") in profs
    assert Profile("data4sales", "Profile 1") in profs


def test_detect_chromium_missing_or_bad_file(tmp_path):
    assert _detect_chromium(tmp_path / "nope") == []
    bad = tmp_path / "Local State"
    bad.write_text("{not json")
    assert _detect_chromium(bad) == []


# ---------------------------------------------------------------- firefox detect
def test_detect_firefox_parses_ini(tmp_path):
    ini = tmp_path / "profiles.ini"
    ini.write_text(
        "[Profile0]\nName=default-release\nPath=a.default-release\n\n"
        "[Profile1]\nName=dev\nPath=b.dev\n"
    )
    profs = _detect_firefox(ini)
    assert {p.name for p in profs} == {"default-release", "dev"}
    assert all(p.name == p.launch_value for p in profs)  # firefox uses -P <Name>


def test_detect_firefox_missing_file(tmp_path):
    assert _detect_firefox(tmp_path / "profiles.ini") == []


# ---------------------------------------------------------------- registry wiring
def test_detect_profiles_unknown_app_is_empty():
    assert detect_profiles("spotify") == []
    assert detect_profiles("does-not-exist") == []
