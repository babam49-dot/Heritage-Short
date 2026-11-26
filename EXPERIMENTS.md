# Experiment Log

Format: **Hypothesis -> Change -> Result** (keep seed fixed when comparing prompts; change one variable per run).

## Baseline Target List (10 Experiments)

1. **EXP-01 (Reference Sheet Seed Selection):**
   - *Hypothesis:* Generating 2 protagonist seeds (`4201`, `4202`) + 1 palette reference (`4203`) before keyframes will anchor jacket color and facial structure.
   - *Change:* Ran `python -m pipeline.keyframes` generating `ref_protagonist_front`, `ref_protagonist_side`, and `ref_environment_palette`.
   - *Result:* `ref_protagonist_front` (seed `4201`) produced a clean centered portrait in an olive-grey jacket over cream tee; `ref_environment_palette` hit Cloudflare `code 3030` false-positive flag on seed `4203` and succeeded on shifted seed `4220`.

2. **EXP-02 (Character Sheet Conditioning via `input_image_0`):**
   - *Hypothesis:* Passing `ref_protagonist_front` via `multipart/form-data` `input_image_0` plus shared `protagonist_description` keeps identity consistent across Shots 1, 3, 5, 6, and 10.
   - *Change:* Enabled `input_image_0` in `pipeline/keyframes.py` on `@cf/black-forest-labs/flux-2-klein-4b`.
   - *Result:* Visually verified across all 5 protagonist shots (`shot_01`, `shot_03`, `shot_05`, `shot_06`, `shot_10`): facial structure, curly hair, cream shirt, and olive-grey jacket remained consistent without training a LoRA.

3. **EXP-03 (No Text in Image Prompts for Phone Screen):**
   - *Hypothesis:* Asking FLUX to render `"Mom"` text on Shot 2's phone screen produces garbled glyphs, whereas an abstract glowing incoming-call icon stays clean.
   - *Change:* Prompt uses abstract glowing call light + no readable text; meaning carried by narration & subtitles.
   - *Result:* `shot_02.png` rendered clean glowing screens with abstract call icons and zero garbled text (note: generated two glowing phones on the desk, acceptable for abstract insert).

4. **EXP-04 (TTS Prompt Wrapper Leak vs Bare Transcript):**
   - *Hypothesis:* Sending a natural-language style instruction inside `contents` causes Gemini TTS to read English instructions aloud and distort shot duration, whereas bare target-language text reads cleanly.
   - *Change:* Compared verbose English instruction wrapper vs `"Say warmly and calmly: ..."` vs bare Amharic transcript on `shot_07` (`10` Amharic words).
   - *Result:* Verbose wrapper = `22.98s` (total film `105.14s`, exceeded budget); short director cue = `9.31s`; bare transcript = `5.67s` (`gemini-3.8-flash-lite-tts`) / `6.21s` (`gemini-3.8-flash-tts`), bringing total Amharic film to `71.84s` (within `60–90s`). Kept bare transcript in `pipeline/narration.py`.

5. **EXP-05 (Amharic, Tigrinya, Afaan Oromo Translation + TTS Quota & Failure Check):**
   - *Hypothesis:* `gemini-3.5-flash-lite` translates into `am`, `ti`, and `om` when `gemini-3.8-flash` returns 503, and Gemini TTS reveals language-specific and quota boundaries across `ti` and `om`.
   - *Change:* Ran `python -m pipeline.script --langs am ti om` and `python -m pipeline.narration` for `am`, `ti`, and `om`.
   - *Result:* All 3 translations succeeded (`needs native review`), though manual inspection caught a mixed-script Arabic character (`መ صለሊ`) in `shot_06.narration.ti`, corrected to Ge'ez (`መደያይቦ`). Amharic completed end-to-end (`71.84s` total). Tigrinya probe passed (`6.88s`) and `shot_01–04` succeeded, but `shot_05/ti` returned `finishReason: OTHER` on `gemini-2.5-flash-preview-tts`. Afaan Oromo probe passed (`5.73s`), after which `gemini-2.5-flash-preview-tts` hit its daily free-tier cap (`gemini-2.5-pro-preview-tts` has `limit: 0` on Free Tier).

6. **EXP-06 (Optional Ethiopian Languages Probe):**
   - *Hypothesis:* Somali (`so`), Afar (`aa`), Sidaamu Afoo (`sid`), and Wolaytta (`wal`) will test the boundary of Gemini TTS coverage.
   - *Change:* Ran `python -m pipeline.narration --probe-optional` (via `gemini-2.5-flash-preview-tts` fallback).
   - *Result:* All 4 optional probes returned valid RIFF/WAV speech: `so` (`7.92s`), `aa` (`6.88s`), `sid` (`5.68s`), `wal` (`7.12s`), all logged to `FAILURES.md` as `needs native-speaker pronunciation review`.

7. **EXP-07 (Wan 2.2 480p Draft Manifest vs Ken Burns Fallback):**
   - *Hypothesis:* Exporting `wan22_jobs.json` for Kaggle while rendering varied-direction FFmpeg `zoompan` Ken Burns fallback lets the full 9:16 + 16:9 pipeline complete within tight time/GPU constraints.
   - *Change:* Ran `python -m pipeline.shots --no-video` across all 9 visual shots with varied directions (`zoom_in`, `tilt_up`, `pan_right`, `pan_left`, `zoom_out`).
   - *Result:* All 9 moving clips (`5.00s`–`10.60s`) rendered cleanly at constant 24 fps, keeping visual motion varied across cuts.

8. **EXP-08 (ACE-Step 1.5 Job Manifest + D-Minor Felt-Piano Fallback):**
   - *Hypothesis:* Generating a sparse 62 BPM D-minor felt-piano + low-string pad underscore leaves headroom under Amharic narration while waiting for Kaggle ACE-Step candidates.
   - *Change:* Exported `outputs/music/acestep_jobs.json` (`cand_01`–`cand_03`) and synthesized `score_fallback` (`92.0s` stereo 48 kHz).
   - *Result:* Completed in `6.85s` locally with zero competing lead melody under narration.

9. **EXP-09 (Sidechain Ducking Release Time):**
   - *Hypothesis:* A 1500 ms release on `sidechaincompress` prevents pumping between short narration pauses (`0.7s`).
   - *Change:* Applied `sidechaincompress=threshold=0.02:ratio=6:attack=300:release=1500` in `pipeline/assemble.py`.
   - *Result:* Smooth ducking under all 10 Amharic narration segments across `out/film_am_9x16.mp4` (`23.13 MB`) and `out/film_am_16x9.mp4` (`22.67 MB`).

10. **EXP-10 (Two-Pass Loudnorm vs Single-Pass):**
    - *Hypothesis:* Two-pass `loudnorm` hits `-14 LUFS / -1 dB TP` more accurately without pumping quiet ambient tails.
    - *Change:* Measured integrated loudness in Pass 1 and applied linear gain in Pass 2 (`loudnorm=I=-14:TP=-1.0:LRA=11:linear=true`).
    - *Result:* Clean, consistent export across `radio_cut_am.mp4` (`1.75 MB`), `film_am_9x16.mp4` (`23.13 MB`), `film_am_9x16_preview.mp4` (`2.52 MB`), and `film_am_16x9.mp4` (`22.67 MB`).
