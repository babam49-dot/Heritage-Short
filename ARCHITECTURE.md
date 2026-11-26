# Pipeline Architecture

## 1. Contract-First Design (`storyboard.json`)

Every stage is an independent Python module under `pipeline/` that:
1. Validates `storyboard.json` against `schema/storyboard.schema.json` via `pipeline/validate.py`.
2. Checks prompt-safety invariants (`check_prompt_safety`) so no medical diagnosis terms (`unconscious`, `coma`, `seizure`, etc.) are ever sent to image or video APIs.
3. Reads only the fields it owns and writes deterministic, hash-addressed artifacts under `outputs/`.

```text
storyboard.json ─┬─▶ script.py     ─▶ translations in storyboard.json
                 ├─▶ narration.py  ─▶ outputs/narration/*.wav + timings[lang]
                 ├─▶ keyframes.py  ─▶ outputs/references/*.png + outputs/keyframes/*.png
                 ├─▶ shots.py      ─▶ outputs/video/wan22_jobs.json + outputs/shots/*.mp4
                 ├─▶ music.py      ─▶ outputs/music/acestep_jobs.json + score_active.wav
                 └─▶ assemble.py   ─▶ out/film_<lang>_{9x16,16x9}.mp4 + preview
```

## 2. Caching Strategy (Single-Shot Re-runs)

`pipeline/common.py` computes a 16-char SHA-256 hash of each unit's exact input payload (prompt, seed, model ID, reference filenames, narration text, or keyframe file metadata) and stores outputs as:

```text
outputs/<stage>/<shot_id>_<lang>_<sha256>.<ext>
```

Before calling any model, `find_cached_output()` checks if a non-empty matching file already exists. Editing `shot_05` invalidates only `shot_05`'s hash while shots 1–4 and 6–11 hit cache with zero API calls.

## 3. Retries, Logging, and Failure Handling

- **Exponential Backoff:** `call_model()` retries transient errors (`429`, `5xx`, timeouts, `RESOURCE_EXHAUSTED`) up to 4 times with jittered exponential delay (`2s, 4s, 8s`). Auth (`401/403`) and safety errors fail fast.
- **Telemetry (`runs.jsonl`):** Every model attempt writes one JSON line containing `timestamp`, `stage`, `shot_id`, `lang`, `model`, `params`, `seed`, `latency_s`, `est_cost_usd`, `status`, and `error`.
- **Graceful Fallbacks:**
  - *TTS language fallback:* `requested -> am -> en` (auto-logged to `FAILURES.md`).
  - *Video fallback:* If Kaggle Wan 2.2 clips are unavailable after 3 attempts or `--no-video` is set, `shots.py` renders smooth 24 fps FFmpeg `zoompan` Ken Burns clips.
  - *Music fallback:* If Kaggle ACE-Step 1.5 candidates are not present, `music.py` synthesizes a gentle D-minor felt-piano and low-string underscore (`assets/fallback_score.wav`).

## 4. Audio Mastering & Framing

- **Center-Safe Framing:** Keyframes are generated at `1024x1024` with centered subjects so `assemble.py` cleanly crops both `1080x1920` (9:16) and `1920x1080` (16:9) without losing faces or hands.
- **Subtitles:** Rendered inside the vertical safe area (`16%` bottom margin on 9:16, `8%` on 16:9), wrapped to at most 2 lines (~38–46 chars/line).
- **Mix & Loudness:** Music ducks under narration via `sidechaincompress=threshold=0.02:ratio=6:attack=300:release=1500`, followed by two-pass `loudnorm` targeting `-14 LUFS` and `-1.0 dB` true peak.
