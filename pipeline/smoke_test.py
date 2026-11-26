"""Smoke test: call every configured provider once and log latency to runs.jsonl."""

from __future__ import annotations

import os
import requests

from pipeline.common import (
    append_failure_note,
    call_model,
    extract_gemini_audio,
    extract_gemini_text,
    gemini_rest_generate,
    get_ffmpeg_exe,
    load_storyboard,
)


def check_gemini_text() -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return "SKIP (GEMINI_API_KEY not set)"

    preferred = os.getenv("GEMINI_TEXT_MODEL", "gemini-3.8-flash")
    candidates = [preferred, "gemini-3.5-flash-lite", "gemini-2.5-flash"]
    seen: list[str] = []
    last_exc: Exception | None = None

    for model_id in candidates:
        if model_id in seen:
            continue
        seen.append(model_id)
        try:
            def _call() -> str:
                data = gemini_rest_generate(
                    model_id=model_id,
                    payload={"contents": [{"parts": [{"text": "Reply with exactly one word: READY"}]}]},
                    timeout_s=20,
                )
                return extract_gemini_text(data)

            out = call_model(
                stage="smoke_test",
                shot_id="smoke_text",
                lang="en",
                model=model_id,
                params={"op": "ping"},
                seed=None,
                est_cost_usd=0.0,
                fn=_call,
                max_retries=2,
            )
            return f"OK ({model_id}: {out!r})"
        except Exception as exc:
            last_exc = exc
            append_failure_note(
                f"Gemini text model fallback from {model_id}",
                f"- **What broke:** `{model_id}` failed or timed out (`{exc}`).\n"
                "- **Workaround:** Falling back to next free-tier Gemini Flash model.",
            )
    raise RuntimeError(f"All Gemini text models failed: {last_exc}")


def check_gemini_tts() -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return "SKIP (GEMINI_API_KEY not set)"

    preferred = os.getenv("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts")
    voice_name = os.getenv("GEMINI_TTS_VOICE", "Veda")
    candidates = [preferred, "gemini-3.8-flash-lite-tts", "gemini-2.5-flash-preview-tts"]
    seen: list[str] = []
    last_exc: Exception | None = None

    for model_id in candidates:
        if model_id in seen:
            continue
        seen.append(model_id)
        effective_voice = voice_name if model_id.startswith("gemini-3.8-") else "charon"
        try:
            def _call() -> int:
                data = gemini_rest_generate(
                    model_id=model_id,
                    payload={
                        "contents": [{"parts": [{"text": "Read calmly in Amharic: ሰላም።"}]}],
                        "generationConfig": {
                            "responseModalities": ["AUDIO"],
                            "speechConfig": {
                                "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": effective_voice}}
                            },
                        },
                    },
                    timeout_s=35,
                )
                return len(extract_gemini_audio(data))

            nbytes = call_model(
                stage="smoke_test",
                shot_id="smoke_tts",
                lang="am",
                model=model_id,
                params={"voice": effective_voice},
                seed=None,
                est_cost_usd=0.0,
                fn=_call,
                max_retries=2,
            )
            return f"OK ({model_id}, {nbytes} bytes)"
        except Exception as exc:
            last_exc = exc
            append_failure_note(
                f"Smoke test TTS fallback from {model_id}",
                f"- **What broke:** `{model_id}` failed (`{exc}`).\n"
                "- **Workaround:** Falling back to next free-tier Gemini TTS model.",
            )
    raise RuntimeError(f"All Gemini TTS models failed: {last_exc}")


def check_cloudflare_flux() -> str:
    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    if not account_id or not token or "your_" in token:
        return "SKIP (CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_API_TOKEN not set)"

    model_id = os.getenv("CLOUDFLARE_FLUX_MODEL", "@cf/black-forest-labs/flux-2-klein-4b")
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model_id}"
    headers = {"Authorization": f"Bearer {token}"}

    def _call() -> int:
        if "flux-2" in model_id:
            resp = requests.post(
                url,
                headers=headers,
                files={
                    "prompt": (None, "Warm sunlit wooden classroom desk, soft morning light"),
                    "width": (None, "512"),
                    "height": (None, "512"),
                },
                timeout=60,
            )
        else:
            resp = requests.post(
                url,
                headers={**headers, "Content-Type": "application/json"},
                json={"prompt": "Warm sunlit wooden classroom desk, soft morning light", "num_steps": 4},
                timeout=60,
            )
        if not resp.ok:
            raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:300]}")
        return len(resp.content)

    nbytes = call_model(
        stage="smoke_test",
        shot_id="smoke_image",
        lang="shared",
        model=model_id,
        params={"width": 512, "height": 512},
        seed=None,
        est_cost_usd=0.0,
        fn=_call,
    )
    return f"OK ({model_id}, {nbytes} bytes)"


def check_ffmpeg() -> str:
    exe = get_ffmpeg_exe()
    return f"OK ({exe})"


def main() -> int:
    load_storyboard()
    checks = [
        ("FFmpeg", check_ffmpeg),
        ("Gemini Text", check_gemini_text),
        ("Gemini TTS", check_gemini_tts),
        ("Cloudflare FLUX", check_cloudflare_flux),
    ]
    failures = 0
    for label, fn in checks:
        try:
            res = fn()
            print(f"[smoke] {label:16s}: {res}")
            if res.startswith("SKIP"):
                failures += 1
        except Exception as exc:
            failures += 1
            print(f"[smoke] {label:16s}: FAIL ({exc})")
            append_failure_note(
                f"Smoke test failure: {label}",
                f"- **What broke:** {exc}\n- **Next step:** Check model ID and API credentials in `.env`.",
            )
    if failures:
        print("\nSome checks skipped or failed. Fill `.env` from `.env.example` and re-run `python -m pipeline.smoke_test`.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
