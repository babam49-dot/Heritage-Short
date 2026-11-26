# The Heritage Short — *One Breath*

> **Logline:** A phone rings in a classroom. In one broken breath, a son learns how short everything can be.

A reproducible multi-model film studio in code. One validated JSON contract (`storyboard.json`) drives script translation, Gemini TTS narration and length-budget timing, Cloudflare Workers AI FLUX keyframes, Kaggle Wan 2.2 moving shots (with FFmpeg Ken Burns fallback), ACE-Step 1.5 score (with local D-minor ambient fallback), and FFmpeg assembly into **9:16 vertical** and **16:9 horizontal** MP4 films with burned-in English subtitles, sidechain-ducked audio, two-pass `-14 LUFS` loudness normalisation, and a `"Made with AI"` end card.

---

## Quickstart (One-Command Run)

### 1. Configure secrets
```bash
cp .env.example .env
# Edit .env with your GEMINI_API_KEY, CLOUDFLARE_ACCOUNT_ID, and CLOUDFLARE_API_TOKEN
```

### 2. Install & verify
```bash
make setup
make smoke
```
*(On Windows without `make`, use the bundled cross-platform runner: `python run.py setup` and `python run.py smoke`, or run `python -m pipeline.<stage>` directly.)*

### 3. Phase 1 — Radio Cut (for early audience feedback)
```bash
make radio-cut LANG=am
```
Outputs `out/radio_cut_am.mp4` (black screen + narration + placeholder music + subtitles).

### 4. Full Film (single language or all supported languages)
```bash
make film LANG=am
# Or build every language that passes TTS:
make film-all
```
Exports:
- `out/film_<lang>_9x16.mp4` (1080x1920 vertical)
- `out/film_<lang>_16x9.mp4` (1920x1080 horizontal)
- `out/film_<lang>_9x16_preview.mp4` (<10 MB shareable preview)

---

## Repository Layout

```text
storyboard.json                 # Single source of truth across all stages
languages.json                  # Primary (am, ti, om) & optional (so, aa, sid, wal) specs
schema/storyboard.schema.json   # JSON Schema validated before every stage
pipeline/
  common.py                     # .env loader, sha256 cache, retries, runs.jsonl logger, safety guard
  validate.py                   # Schema + medical-prompt safety validation
  smoke_test.py                 # Provider connectivity & latency check
  script.py                     # Gemini translation (marked "needs native review")
  narration.py                  # Gemini 3.8 Flash TTS, language probes, length budget (60-90s)
  keyframes.py                  # Reference sheet + FLUX keyframes (centered for 9:16 & 16:9)
  shots.py                      # Wan 2.2 TI2V-5B Kaggle job manifest + Ken Burns fallback
  music.py                      # ACE-Step 1.5 job manifest + local D-minor ambient fallback
  assemble.py                   # Pure FFmpeg assembly, subtitles, sidechain ducking, loudnorm
  costs.py                      # Generates COSTS.md from runs.jsonl
notebooks/
  wan22_ti2v_5b.ipynb           # Kaggle 2x T4 480p image-to-video notebook
  acestep_1_5_score.ipynb       # Kaggle T4 3-candidate score notebook
DESIGN.md                       # Audience, intent, shot rationale, and user tests
ARCHITECTURE.md                 # Stage contracts, caching, and failure handling
EXPERIMENTS.md                  # Hypothesis -> change -> result experiment log
FAILURES.md                     # Failure journal & language TTS support notes
COSTS.md                        # Measured latency, GPU minutes, and list-price equivalents
ETHICS.md                       # Privacy, consent, licences, and AI labelling plan
```

---

## Updating One Shot (Live Walkthrough Demo)

Edit one shot's `image_prompt` or `narration.<lang>` in `storyboard.json`, then re-run:
```bash
make film LANG=am
```
Because every stage caches outputs by `outputs/<stage>/<shot_id>_<lang>_<sha256>.*`, only the modified shot (and final assembly) regenerates, and `runs.jsonl` records exactly one new model call.
