"""Stage 2: Gemini TTS narration, language support check, fallback chain, and length budget."""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path
from typing import Any

from pipeline.common import (
    OUTPUTS_DIR,
    append_failure_note,
    cache_output_path,
    call_model,
    compute_input_hash,
    extract_gemini_audio,
    find_cached_output,
    gemini_rest_generate,
    get_language_meta,
    load_languages,
    probe_duration_s,
    run_ffmpeg,
    save_storyboard,
)
from pipeline.validate import validate_storyboard


_DAILY_EXHAUSTED_MODELS: set[str] = set()


def synthesize_tts(
    *,
    text: str,
    lang: str,
    style: str,
    shot_id: str,
    model_id: str,
    voice_name: str,
) -> Path:
    """Synthesize speech to cached WAV via Gemini TTS."""
    payload = {
        "text": text,
        "lang": lang,
        "style": style,
        "model": model_id,
        "voice": voice_name,
    }
    h = compute_input_hash(payload)
    cached = find_cached_output("narration", shot_id, lang, h)
    if cached is not None:
        return cached

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is required for Gemini TTS.")

    meta = get_language_meta(lang)
    # Pass the target-language transcript directly: Gemini TTS reads wrapper instructions aloud
    # and rejects systemInstruction (HTTP 400).
    prompt = text
    _ = meta

    candidates = [
        model_id,
        "gemini-3.8-flash-lite-tts",
        "gemini-3.1-flash-tts-preview",
        "gemini-2.5-flash-preview-tts",
    ]
    seen: list[str] = []
    audio_bytes: bytes | None = None
    used_model = model_id
    last_exc: Exception | None = None

    for mid in candidates:
        if mid in seen or mid in _DAILY_EXHAUSTED_MODELS:
            continue
        seen.append(mid)
        effective_voice = voice_name if mid.startswith("gemini-3.8-") else "charon"
        try:
            def _call() -> bytes:
                data = gemini_rest_generate(
                    model_id=mid,
                    payload={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {
                            "responseModalities": ["AUDIO"],
                            "speechConfig": {
                                "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": effective_voice}}
                            },
                        },
                    },
                    timeout_s=60,
                )
                return extract_gemini_audio(data)

            audio_bytes = call_model(
                stage="narration",
                shot_id=shot_id,
                lang=lang,
                model=mid,
                params={"voice": effective_voice, "style": style, "chars": len(text)},
                seed=None,
                est_cost_usd=0.0,
                fn=_call,
                max_retries=2,
                base_delay_s=2.5,
            )
            used_model = mid
            break
        except Exception as exc:
            last_exc = exc
            low = str(exc).lower()
            if "per day limit" in low or "requests per day" in low:
                _DAILY_EXHAUSTED_MODELS.add(mid)
            append_failure_note(
                f"TTS fallback from {mid} ({shot_id}/{lang})",
                f"- **What broke:** `{mid}` hit error (`{exc}`).\n"
                "- **Workaround:** Switched to next available Gemini TTS model.",
            )

    if audio_bytes is None:
        assert last_exc is not None
        raise last_exc

    # Pace uncached TTS calls to stay under free-tier RPM limits
    time.sleep(6.5)
    _ = used_model

    raw_path = cache_output_path("narration", shot_id, lang, h, ".raw")
    wav_path = cache_output_path("narration", shot_id, lang, h, ".wav")
    if audio_bytes[:4] == b"RIFF":
        wav_path.write_bytes(audio_bytes)
    else:
        # Fallback if API returns raw 24kHz 16-bit mono PCM
        raw_path.write_bytes(audio_bytes)
        run_ffmpeg(["-f", "s16le", "-ar", "24000", "-ac", "1", "-i", str(raw_path), str(wav_path)], desc="pcm_to_wav")
        raw_path.unlink(missing_ok=True)
    return wav_path


def check_tts_language_support(lang: str, model_id: str, voice_name: str) -> tuple[bool, str]:
    """Run the language's TTS test line and return (supported, note)."""
    meta = get_language_meta(lang)
    test_line = meta["tts_test_line"]
    try:
        wav_path = synthesize_tts(
            text=test_line,
            lang=lang,
            style="calm, warm, unhurried, slightly trembling",
            shot_id="tts_probe",
            model_id=model_id,
            voice_name=voice_name,
        )
        dur = probe_duration_s(wav_path)
        if dur < 0.4:
            note = f"Unsupported or empty TTS audio for {lang} ({meta['name']}): duration={dur:.2f}s"
            append_failure_note(f"TTS language check: {lang} ({meta['name']})", f"- **Result:** Unsupported ({note})")
            return False, note
        note = f"Supported (probe duration {dur:.2f}s; needs native-speaker pronunciation review)"
        append_failure_note(
            f"TTS language check: {lang} ({meta['name']})",
            f"- **Result:** Supported on `{model_id}` ({dur:.2f}s for test line).\n"
            "- **Quality note:** Pronunciation and prosody marked `needs native review`.",
        )
        return True, note
    except Exception as exc:
        note = f"TTS failed for {lang} ({meta['name']}): {exc}"
        append_failure_note(
            f"TTS language check: {lang} ({meta['name']})",
            f"- **Result:** Unsupported / Error\n- **Error:** {exc}\n- **Fallback:** Use chain {meta['fallback_chain']}",
        )
        return False, note


def resolve_tts_language(requested_lang: str, sb: dict[str, Any], model_id: str, voice_name: str) -> str:
    meta = get_language_meta(requested_lang)
    chain = meta.get("fallback_chain", [requested_lang, "am", "en"])
    for candidate in chain:
        has_lines = any(shot["narration"].get(candidate, "").strip() for shot in sb["shots"])
        if not has_lines:
            continue
        ok, note = check_tts_language_support(candidate, model_id, voice_name)
        print(f"[narration] TTS probe {candidate}: {note}")
        if ok:
            return candidate
    raise RuntimeError(f"No working TTS language found in fallback chain {chain}")


def process_language(lang: str, sb: dict[str, Any], model_id: str, voice_name: str) -> bool:
    tts_lang = resolve_tts_language(lang, sb, model_id, voice_name)
    if tts_lang != lang:
        print(f"[narration] Falling back from '{lang}' to '{tts_lang}' for audio synthesis.")

    budget = sb["length_budget"]
    pad_s = float(budget["padding_after_narration_s"])
    min_total = float(budget["min_total_s"])
    max_total = float(budget["max_total_s"])
    end_card_s = float(sb["end_card"]["duration_s"])

    shot_timings: dict[str, dict[str, Any]] = {}
    base_style = "calm, warm, unhurried, slightly trembling"

    for shot in sb["shots"]:
        sid = shot["id"]
        if shot.get("visual_mode") == "end_card":
            shot_timings[sid] = {
                "narration_s": 0.0,
                "shot_duration_s": round(end_card_s, 3),
                "audio_path": "",
            }
            continue

        line = shot["narration"].get(tts_lang, "").strip() or shot["narration"].get("en", "").strip()
        if not line:
            shot_timings[sid] = {
                "narration_s": 0.0,
                "shot_duration_s": round(float(shot["min_duration_s"]), 3),
                "audio_path": "",
            }
            continue

        shot_style = shot.get("tts_style") or base_style
        full_style = f"{base_style}; {shot_style}" if base_style not in shot_style else shot_style
        wav_path = synthesize_tts(
            text=line,
            lang=tts_lang,
            style=full_style,
            shot_id=sid,
            model_id=model_id,
            voice_name=voice_name,
        )
        dur = probe_duration_s(wav_path)
        shot_dur = max(dur + pad_s, float(shot["min_duration_s"]))
        shot_timings[sid] = {
            "narration_s": round(dur, 3),
            "shot_duration_s": round(shot_dur, 3),
            "audio_path": str(wav_path.relative_to(OUTPUTS_DIR.parent)).replace("\\", "/"),
        }

    total_s = round(sum(v["shot_duration_s"] for v in shot_timings.values()), 3)
    if total_s < min_total and "shot_10" in shot_timings:
        extra = round((min_total + 2.0) - total_s, 3)
        shot_timings["shot_10"]["shot_duration_s"] = round(shot_timings["shot_10"]["shot_duration_s"] + extra, 3)
        total_s = round(sum(v["shot_duration_s"] for v in shot_timings.values()), 3)
        print(f"[narration] Total was under {min_total}s; added {extra:.2f}s calm-breath hold on shot_10 -> {total_s:.2f}s")

    within_budget = min_total <= total_s <= max_total
    sb.setdefault("timings", {})[lang] = {
        "total_s": total_s,
        "within_budget": within_budget,
        "tts_language_used": tts_lang,
        "shots": shot_timings,
    }
    save_storyboard(sb)

    print(f"\n[narration] Language={lang} (TTS={tts_lang}) Total={total_s:.2f}s (budget {min_total}-{max_total}s)")
    for sid, info in shot_timings.items():
        print(f"  {sid}: narration={info['narration_s']:.2f}s -> shot={info['shot_duration_s']:.2f}s")

    if total_s > max_total:
        over = total_s - max_total
        longest = sorted(shot_timings.items(), key=lambda kv: kv[1]["narration_s"], reverse=True)[:4]
        print(
            f"\n[narration] BUDGET EXCEEDED by {over:.2f}s! Shorten these longest lines in storyboard.json:\n"
            + "\n".join(f"  - {sid}: {info['narration_s']:.2f}s" for sid, info in longest),
            file=sys.stderr,
        )
        return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Synthesize Gemini TTS narration and compute shot timings.")
    parser.add_argument("--lang", default="am", help="Target language code (e.g. am, ti, om, en)")
    parser.add_argument("--all", action="store_true", help="Run for all languages in storyboard.languages")
    parser.add_argument("--probe-optional", action="store_true", help="Probe optional languages in languages.json")
    args = parser.parse_args()

    sb = validate_storyboard()
    model_id = os.getenv("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts")
    voice_name = os.getenv("GEMINI_TTS_VOICE", "Veda")

    if args.probe_optional:
        langs_cfg = load_languages()
        for item in langs_cfg.get("optional_tests", []):
            ok, note = check_tts_language_support(item["code"], model_id, voice_name)
            print(f"[probe] {item['code']} ({item['name']}): {'OK' if ok else 'UNSUPPORTED'} - {note}")
        return 0

    targets = sb["languages"] if args.all else [args.lang]
    all_ok = True
    for lang in targets:
        ok = process_language(lang, sb, model_id, voice_name)
        if not ok:
            all_ok = False
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
