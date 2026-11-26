"""Smoke test: call every configured provider once and log latency to runs.jsonl."""

from __future__ import annotations

import os
import sys

import requests

from pipeline.common import (
    append_failure_note,
    call_model,
    get_ffmpeg_exe,
    load_storyboard,
)


def check_gemini_text() -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return "SKIP (GEMINI_API_KEY not set)"

    from google import genai

    client = genai.Client(api_key=api_key)
    model_id = os.getenv("GEMINI_TEXT_MODEL", "gemini-3.8-flash")

    def _call() -> str:
        resp = client.models.generate_content(
            model=model_id,
            contents="Reply with exactly one word: READY",
        )
        return (resp.text or "").strip()

    out = call_model(
        stage="smoke_test",
        shot_id="smoke_text",
        lang="en",
        model=model_id,
        params={"op": "ping"},
        seed=None,
        est_cost_usd=0.0,
        fn=_call,
    )
    return f"OK ({model_id}: {out!r})"


def check_gemini_tts() -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return "SKIP (GEMINI_API_KEY not set)"

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
    model_id = os.getenv("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts")
    voice_name = os.getenv("GEMINI_TTS_VOICE", "Veda")

    def _call() -> int:
        resp = client.models.generate_content(
            model=model_id,
            contents="Read calmly in Amharic: ሰላም።",
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice_name)
                    )
                ),
            ),
        )
        data = resp.candidates[0].content.parts[0].inline_data.data
        return len(data)

    nbytes = call_model(
        stage="smoke_test",
        shot_id="smoke_tts",
        lang="am",
        model=model_id,
        params={"voice": voice_name},
        seed=None,
        est_cost_usd=0.0,
        fn=_call,
    )
    return f"OK ({model_id}, {nbytes} bytes)"


def check_cloudflare_flux() -> str:
    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    if not account_id or not token:
        return "SKIP (CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_API_TOKEN not set)"

    model_id = os.getenv("CLOUDFLARE_FLUX_MODEL", "@cf/black-forest-labs/flux-2-klein-4b")
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model_id}"
    headers = {"Authorization": f"Bearer {token}"}

    def _call() -> int:
        if "flux-2" in model_id:
            resp = requests.post(
                url,
                headers=headers,
                data={"prompt": "Warm sunlit wooden classroom desk, soft morning light", "width": "512", "height": "512"},
                timeout=60,
            )
        else:
            resp = requests.post(
                url,
                headers={**headers, "Content-Type": "application/json"},
                json={"prompt": "Warm sunlit wooden classroom desk, soft morning light", "num_steps": 4},
                timeout=60,
            )
        resp.raise_for_status()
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
