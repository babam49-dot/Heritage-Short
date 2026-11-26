"""Stage 1: Validate, optionally refine, and translate storyboard.json via Gemini."""

from __future__ import annotations

import argparse
import json
import os

from pipeline.common import (
    append_failure_note,
    call_model,
    compute_input_hash,
    extract_gemini_text,
    gemini_rest_generate,
    get_language_meta,
    load_languages,
    save_storyboard,
)
from pipeline.validate import validate_storyboard


def translate_lines(
    *,
    lines: dict[str, str],
    target_lang: str,
    lang_name: str,
    script_name: str,
    model_id: str,
) -> tuple[dict[str, str], str]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is required to translate storyboard lines.")

    prompt = (
        f"Translate the following first-person short-film narration lines from English into "
        f"{lang_name} ({target_lang}, written in {script_name} script).\n"
        "Requirements:\n"
        "- Preserve the quiet, intimate, spoken-aloud rhythm and short plain sentences.\n"
        "- Keep the emotional weight faithful, never melodramatic.\n"
        "- Return ONLY a valid JSON object mapping each shot_id to its translated string.\n\n"
        f"Input JSON:\n{json.dumps(lines, ensure_ascii=False, indent=2)}"
    )

    candidates = [model_id, "gemini-3.5-flash-lite", "gemini-2.5-flash"]
    seen: list[str] = []
    last_exc: Exception | None = None

    for mid in candidates:
        if mid in seen:
            continue
        seen.append(mid)
        try:
            def _call() -> dict[str, str]:
                data = gemini_rest_generate(
                    model_id=mid,
                    payload={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {
                            "responseMimeType": "application/json",
                            "temperature": 0.2,
                        },
                    },
                    timeout_s=35,
                )
                txt = extract_gemini_text(data)
                parsed = json.loads(txt)
                if not isinstance(parsed, dict):
                    raise ValueError("Translation response was not a JSON object")
                return {str(k): str(v).strip() for k, v in parsed.items()}

            res = call_model(
                stage="script",
                shot_id="translate_all",
                lang=target_lang,
                model=mid,
                params={"line_count": len(lines), "script": script_name},
                seed=None,
                est_cost_usd=0.0,
                fn=_call,
                max_retries=2,
            )
            return res, mid
        except Exception as exc:
            last_exc = exc
            append_failure_note(
                f"Translation fallback from {mid} ({target_lang})",
                f"- **What broke:** `{mid}` failed during translation (`{exc}`).\n"
                "- **Workaround:** Switched to next Gemini Flash model in fallback list.",
            )
    raise RuntimeError(f"All translation models failed: {last_exc}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate and translate storyboard.json")
    parser.add_argument("--langs", nargs="*", help="Language codes to translate (default: storyboard.languages)")
    parser.add_argument("--include-optional", action="store_true", help="Also translate optional_tests from languages.json")
    parser.add_argument("--force", action="store_true", help="Re-translate even if narration already exists")
    args = parser.parse_args()

    sb = validate_storyboard()
    langs_cfg = load_languages()
    target_langs: list[str] = list(args.langs) if args.langs else list(sb["languages"])
    if args.include_optional:
        for item in langs_cfg.get("optional_tests", []):
            if item["code"] not in target_langs:
                target_langs.append(item["code"])

    model_id = os.getenv("GEMINI_TEXT_MODEL", "gemini-3.8-flash")
    en_lines = {
        shot["id"]: shot["narration"].get("en", "")
        for shot in sb["shots"]
        if shot["narration"].get("en", "").strip()
    }

    sb.setdefault("translation_hashes", {})
    sb.setdefault("translation_status", {})

    changed = False
    for lang in target_langs:
        if lang == "en":
            continue
        meta = get_language_meta(lang)
        payload_hash = compute_input_hash({"lang": lang, "en_lines": en_lines})
        already_has_all = all(shot["narration"].get(lang, "").strip() for shot in sb["shots"] if shot["id"] in en_lines)

        if not args.force and already_has_all and sb["translation_hashes"].get(lang) == payload_hash:
            print(f"[script] {lang} ({meta['name']}): cached, skipping translation.")
            continue

        print(f"[script] Translating {len(en_lines)} lines into {meta['name']} ({lang}, {meta['script']})...")
        translated, used_model = translate_lines(
            lines=en_lines,
            target_lang=lang,
            lang_name=meta["name"],
            script_name=meta["script"],
            model_id=model_id,
        )
        print(f"[script] {lang} translated with {used_model}.")
        for shot in sb["shots"]:
            sid = shot["id"]
            if sid in en_lines and sid in translated:
                shot["narration"][lang] = translated[sid]
        sb["translation_status"][lang] = "needs native review"
        sb["translation_hashes"][lang] = payload_hash
        changed = True

    if changed:
        validate_storyboard(sb)
        save_storyboard(sb)
        print("[script] Updated and validated storyboard.json (marked translations as 'needs native review').")
    else:
        print("[script] No storyboard changes needed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
