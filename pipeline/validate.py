"""Validate storyboard.json against schema/storyboard.schema.json and safety rules."""

from __future__ import annotations

import sys
from typing import Any

import jsonschema

from pipeline.common import SCHEMA_PATH, check_prompt_safety, load_json, load_storyboard


def validate_storyboard(storyboard: dict[str, Any] | None = None) -> dict[str, Any]:
    if storyboard is None:
        storyboard = load_storyboard()
    schema = load_json(SCHEMA_PATH)
    jsonschema.validate(instance=storyboard, schema=schema)

    ref_ids = {r["id"] for r in storyboard["character_sheet"]["reference_prompts"]}
    seen_ids: set[str] = set()

    for shot in storyboard["shots"]:
        sid = shot["id"]
        if sid in seen_ids:
            raise ValueError(f"Duplicate shot id: {sid}")
        seen_ids.add(sid)

        if shot.get("image_prompt"):
            check_prompt_safety(shot["image_prompt"], context=f"{sid}.image_prompt")
        if shot.get("motion_prompt"):
            check_prompt_safety(shot["motion_prompt"], context=f"{sid}.motion_prompt")

        for rid in shot.get("reference_ids", []):
            if rid not in ref_ids:
                raise ValueError(f"{sid} references unknown reference_id '{rid}'")

    for ref in storyboard["character_sheet"]["reference_prompts"]:
        check_prompt_safety(ref["prompt"], context=f"character_sheet.{ref['id']}")

    return storyboard


def main() -> int:
    try:
        sb = validate_storyboard()
        print(
            f"[validate] OK: '{sb['title']}' with {len(sb['shots'])} shots, "
            f"languages={sb['languages']}"
        )
        return 0
    except Exception as exc:
        print(f"[validate] FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
