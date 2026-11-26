# Heritage Short Report — *One Breath*

> **Note:** Technical sections, architecture, measured logs (`runs.jsonl`), experiments (`EXPERIMENTS.md`), and failure analysis (`FAILURES.md`) below are populated directly from repository evidence. Fill in the `[YOUR NOTES]` sections with your real audience feedback and personal reflections before exporting to PDF/Word.

---

## 1. What I Set Out to Make and For Whom

- **Film Title:** *One Breath* (60–90 second short film; Amharic cut measured at **71.84s**)
- **Logline:** A phone rings in a classroom. In one broken breath, a son learns how short everything can be.
- **Intended Audience:** Family and friends in Ethiopia and across the diaspora, watching primarily on mobile phones (`9:16` vertical first, plus `16:9` horizontal export).
- **Emotional Intent:** Viewers feel how fragile ordinary time is, experience the quiet endurance of sitting beside a loved one for nearly three years, and feel moved to call someone they love today.
- **Story & Safety Choices:** Every visual element respects dignity and privacy—no real face or real voice recording appears. The mother is represented through synthetic TTS and the motif of breathing; the father appears only as a corridor silhouette (Shot 8) and weathered hands resting on a blanket (Shot 9). Automated checks (`check_prompt_safety`) block medical diagnosis terms before any API call.

---

## 2. What I Learned From My Audience

### Phase 1 — Radio Cut (`out/radio_cut_am.mp4`)
- **Reviewers (3 people from intended audience):**
  - `[YOUR NOTES — Reviewer 1: name/relationship, reaction, pacing/wording feedback]`
  - `[YOUR NOTES — Reviewer 2: name/relationship, reaction, pacing/wording feedback]`
  - `[YOUR NOTES — Reviewer 3: name/relationship, reaction, pacing/wording feedback]`
- **What changed in `storyboard.json` & `DESIGN.md`:**
  - `[YOUR NOTES — e.g., which Amharic phrases sounded stiff/natural, whether Shot 4 black screen landed, any timing adjustments]`

### Phase 3 — Near-Final Vertical Cut (`out/film_am_9x16.mp4`)
- **Reviewers (3 people on mobile phones):**
  - `[YOUR NOTES — Reviewer 1: subtitle readability in safe area, music/voice balance, emotional ending]`
  - `[YOUR NOTES — Reviewer 2: character consistency across shots, pacing]`
  - `[YOUR NOTES — Reviewer 3: overall impact / whether they wanted to call someone they love]`
- **Final edits made from feedback:**
  - `[YOUR NOTES — final adjustments made]`

---

## 3. The Hardest Problem and How I Solved It

The hardest technical problem was **model-tier instability across text and speech APIs combined with a hidden TTS prompt leak**:

1. **TTS Prompt-Wrapper Leak (`22.98s` vs `5.67s`):** Initially, wrapping narration lines in a natural-language instruction (`"Speak the following Amharic (am) narration line in a calm, warm tone..."`) caused `gemini-3.8-flash-tts` to speak the English instruction aloud, stretching `shot_07` (10 Amharic words) to **22.98s** and pushing the Amharic total to **105.14s** (breaking the 90s budget). Testing `systemInstruction` failed with HTTP 400 (`Developer instruction is not enabled for this model`). Switching to sending bare target-language transcript text cut `shot_07` to **5.67s–6.21s** and brought the total timeline to **71.84s**.
2. **Free-Tier Quota Walls & 503 Spikes:** `gemini-3.8-flash` returned HTTP 503 (`UNAVAILABLE`) and >35s timeouts during translation, while `gemini-3.8-flash-tts` and `gemini-3.8-flash-lite-tts` hit a strict **10 requests per day (`generate_content_free_tier_requests`, limit: 10)** cap mid-run on `shot_09`. Updating `_is_retryable()` in `pipeline/common.py` to fail fast on daily (`per day limit exceeded` / `retry in \d+h`) 429s and fall back automatically to `gemini-3.5-flash-lite` (text) and `gemini-2.5-flash-preview-tts` (`charon` voice, with FFmpeg `s16le` PCM-to-WAV conversion) allowed the pipeline to finish cleanly.
3. **Cloudflare FLUX.2 `multipart/form-data` & `code 3030`:** Sending `flux-2-klein-4b` parameters without explicit multipart tuples failed, and seed `4203` triggered a false-positive `code 3030` output flag; fixing multipart encoding and adding deterministic seed-shifting (`seed + 17`) resolved it (`ref_protagonist_front` kept consistent identity across 5 protagonist shots).

---

## 4. Suggested Practices Tested Honestly

### Practice That Beat My Instinct: **Audio-First Radio Cut + Per-Shot SHA-256 Caching**
- *My instinct:* Generate keyframes and video clips early and adjust narration around them later.
- *Evidence:* Measuring TTS durations first caught the `105.14s` budget overflow on `shot_07` before spending image/video quota, and SHA-256 input-hash caching (`outputs/<stage>/<shot_id>_<lang>_<hash>.*`) meant fixing `shot_09` and `shot_10` or regenerating a single shot never wasted calls on Shots 1–8.

### Practice That Did Not Work As Expected: **Passing Plain-Language Style Instructions to Gemini TTS for Non-English Lines**
- *What was suggested:* Steer Gemini TTS with a plain-language style instruction (e.g., `"calm, warm, unhurried"`).
- *Evidence:* On English-wrapped Amharic lines, Gemini TTS read the instruction aloud (`shot_07` ballooned to `22.98s` vs `6.21s` bare; `tts_probe` `15.03s` vs `6.80s` bare), and `systemInstruction` returned HTTP 400. `[YOUR NOTES — add whether you also felt another suggested practice didn't fit your workflow, e.g., Kaggle Wan 2.2 queue time vs Ken Burns speed]`

---

## 5. Ceiling Work & Measurements

- **Multi-Language Pipeline (`am`, `ti`, `om` + optional `so`, `aa`, `sid`, `wal`):**
  - Translated all 10 narration lines via `gemini-3.5-flash-lite` into Amharic (`am`), Tigrinya (`ti`), and Afaan Oromo (`om`), catching and fixing a mixed-script Arabic glyph (`መ صለሊ`) in Tigrinya `shot_06`.
  - Ran TTS support probes across all 7 Ethiopian languages: `am` (`6.80s`), `ti` (`6.88s`), `om` (`5.73s`), `so` (`7.92s`), `aa` (`6.88s`), `sid` (`5.68s`), and `wal` (`7.12s`). Tigrinya `shot_05` triggered `finishReason: OTHER` on `gemini-2.5-flash-preview-tts` before daily free-tier TTS caps exhausted across `3.8` (`10 RPD`), `3.8-lite` (`10 RPD`), `2.5-flash`, and `2.5-pro` (`limit: 0`).
  - Built a reusable `storyboard.json` + `run.py` / `Makefile` CLI studio with automated prompt-safety checks, two-pass `-14 LUFS` loudness normalization, `sidechaincompress` ducking, and `COSTS.md` telemetry generation from `runs.jsonl`.
- **Measured Total Cost & Latency (`COSTS.md`):**
  - `61` successful API/local calls (`1205.19s` total measured latency, `$0.0000` actual free-tier spend, `$0.1315` list-price equivalent).

---

## 6. What I Would Build Next

- Native-speaker review and custom prosody tuning across `am`, `ti`, `om`, and `so` (or `sid`/`wal` where TTS falls back).
- Run `notebooks/wan22_ti2v_5b.ipynb` and `notebooks/acestep_1_5_score.ipynb` on Kaggle 2×T4 GPUs for hero shots (`shot_05`, `shot_09`, `shot_10`) and run a blind preference test comparing Ken Burns vs Wan 2.2 TI2V-5B.
- Package the pipeline as a small web UI so family members can record or type their own story and generate a vertical short automatically.
