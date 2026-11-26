# Experiment Log

Format: **Hypothesis -> Change -> Result** (keep seed fixed when comparing prompts; change one variable per run).

## Baseline Target List (10 Experiments)

1. **EXP-01 (Reference Sheet Seed Selection):**
   - *Hypothesis:* Generating 2 protagonist seeds (`4201`, `4202`) + 1 palette reference (`4203`) before keyframes will anchor jacket color and facial structure.
   - *Change:* Run `python -m pipeline.keyframes --refs-only`.
   - *Result:* _Pending run._

2. **EXP-02 (Character Sheet Conditioning vs Text-Only):**
   - *Hypothesis:* Passing `ref_protagonist_front` + shared `protagonist_description` reduces identity drift across Shots 1, 3, 5, 6.
   - *Change:* Compare `shot_05` with vs without reference conditioning at fixed seed `5005`.
   - *Result:* _Pending run._

3. **EXP-03 (No Text in Image Prompts for Phone Screen):**
   - *Hypothesis:* Asking FLUX to render `"Mom"` text on Shot 2's phone screen produces garbled glyphs, whereas an abstract glowing incoming-call icon stays clean.
   - *Change:* Prompt uses abstract glowing call light + no readable text; meaning carried by narration & subtitles.
   - *Result:* _Pending run._

4. **EXP-04 (TTS Style Instruction on Emotional Tone):**
   - *Hypothesis:* Adding `"calm, warm, unhurried, slightly trembling"` improves emotional pacing on Amharic TTS compared to neutral default.
   - *Change:* Test Shot 4 with neutral vs trembling style prompt.
   - *Result:* _Pending run._

5. **EXP-05 (Amharic vs Tigrinya vs Afaan Oromo TTS Support):**
   - *Hypothesis:* Gemini 3.8 Flash TTS handles Amharic (`am`) reliably, while Tigrinya (`ti`) and Afaan Oromo (`om`) may show accent drift or require fallback.
   - *Change:* Run `python -m pipeline.narration --all` and compare durations/naturalness.
   - *Result:* _Pending run._

6. **EXP-06 (Optional Ethiopian Languages Probe):**
   - *Hypothesis:* Somali (`so`), Afar (`aa`), Sidaamu Afoo (`sid`), and Wolaytta (`wal`) will test the boundary of Gemini 3.8 Flash TTS coverage.
   - *Change:* Run `python -m pipeline.narration --probe-optional`.
   - *Result:* _Pending run._

7. **EXP-07 (Wan 2.2 480p Draft Speed vs Ken Burns Fallback):**
   - *Hypothesis:* Drafting Wan 2.2 TI2V-5B at `832*480` fits within Kaggle 2x T4 quota for key hero shots (`shot_01`, `shot_05`, `shot_09`, `shot_10`) while Ken Burns covers transitions cleanly.
   - *Change:* Compare Wan 2.2 GPU minutes per clip vs Ken Burns latency.
   - *Result:* _Pending run._

8. **EXP-08 (ACE-Step 1.5 3-Candidate Audition):**
   - *Hypothesis:* Generating 3 seeds (`1001`, `1002`, `1003`) in D minor at 62 BPM with sparse felt piano leaves more headroom under Amharic narration than dense strings.
   - *Change:* Audition `cand_01`–`cand_03` under Shot 4 & Shot 9 narration.
   - *Result:* _Pending run._

9. **EXP-09 (Sidechain Ducking Release Time):**
   - *Hypothesis:* A 1500 ms release on `sidechaincompress` prevents pumping between short narration pauses (`0.7s`).
   - *Change:* Compare `release=400` vs `release=1500`.
   - *Result:* _Pending run._

10. **EXP-10 (Two-Pass Loudnorm vs Single-Pass):**
    - *Hypothesis:* Two-pass `loudnorm` hits `-14 LUFS / -1 dB TP` more accurately without pumping quiet ambient tails.
    - *Change:* Measure integrated LUFS from Pass 1 and apply linear gain in Pass 2.
    - *Result:* _Pending run._
