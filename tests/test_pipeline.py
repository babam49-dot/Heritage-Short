"""Automated tests for schema validation, safety rules, hash caching, and FFmpeg assembly."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from pipeline.common import check_prompt_safety, compute_input_hash, find_cached_output, cache_output_path
from pipeline.validate import validate_storyboard


def test_storyboard_validates() -> None:
    sb = validate_storyboard()
    assert sb["title"] == "One Breath"
    assert len(sb["shots"]) == 11
    assert sb["end_card"]["text"] == "Made with AI"


def test_prompt_safety_blocks_medical_terms() -> None:
    for banned in ("unconscious", "coma", "seizure"):
        with pytest.raises(ValueError, match="Prompt safety violation"):
            check_prompt_safety(f"Patient in {banned} in hospital room")


def test_prompt_safety_allows_safe_terms() -> None:
    check_prompt_safety("Older man resting, asleep in a quiet hospital room, hospital corridor emergency light")


def test_storyboard_rejects_unsafe_image_prompt() -> None:
    sb = validate_storyboard()
    bad = copy.deepcopy(sb)
    bad["shots"][7]["image_prompt"] = "Man lying in coma in hospital room"
    with pytest.raises(ValueError, match="Prompt safety violation"):
        validate_storyboard(bad)


def test_sha256_cache_key_changes_when_prompt_changes() -> None:
    h1 = compute_input_hash({"shot": "shot_01", "prompt": "Morning classroom", "seed": 5001})
    h2 = compute_input_hash({"shot": "shot_01", "prompt": "Afternoon classroom", "seed": 5001})
    assert h1 != h2


def test_cache_lookup_roundtrip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import pipeline.common as common

    monkeypatch.setattr(common, "OUTPUTS_DIR", tmp_path)
    h = compute_input_hash({"a": 1})
    assert find_cached_output("keyframes", "shot_01", "shared", h) is None
    p = cache_output_path("keyframes", "shot_01", "shared", h, ".png")
    p.write_bytes(b"PNGDATA")
    found = find_cached_output("keyframes", "shot_01", "shared", h)
    assert found == p
