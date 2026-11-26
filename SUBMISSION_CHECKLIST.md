# Submission Checklist & Walkthrough Guide

## Assignment 1 — Codebase and Report
1. **Public GitHub Repo:** `https://github.com/babam49-dot/Heritage-Short` (confirm repository visibility is **Public**).
2. **User Tests in `DESIGN.md`:** Show `out/radio_cut_am.mp4` and `out/film_am_9x16.mp4` to 3 people, write their real feedback in `DESIGN.md`, and push to GitHub.
3. **Report (`REPORT_DRAFT.md` -> PDF/Word):** Fill in the `[YOUR NOTES]` placeholders in `REPORT_DRAFT.md`, export to PDF or Word, and upload.

## Assignment 2 — Film, Walkthrough, and Public Post
Upload links that open **without login** (e.g., Google Drive "Anyone with the link" or YouTube Unlisted/Public):
1. **Main submission (9:16 MP4):** `out/film_am_9x16.mp4`
2. **Attachment 1 (16:9 MP4):** `out/film_am_16x9.mp4`
3. **Attachment 2 (Walkthrough Video, <= 5 minutes):**
   - **0:00–1:30 — Architecture:** Show `storyboard.json`, `schema/storyboard.schema.json`, and `pipeline/` scripts (`script` -> `narration` -> `keyframes` -> `shots` -> `music` -> `assemble`).
   - **1:30–2:30 — One Hard Decision:** Show `FAILURES.md` & `EXPERIMENTS.md` (`EXP-04` TTS prompt leak `22.98s -> 6.21s` + `10 RPD` cap fallback to `2.5` TTS).
   - **2:30–4:30 — Live Single-Shot Regeneration:**
     1. Open `storyboard.json`, change one word in `shot_05.image_prompt` (or one narration line).
     2. Run `python run.py film --lang am` (or `python -m pipeline.keyframes --shot shot_05`).
     3. Show in terminal output + tail of `runs.jsonl` that **only `shot_05`** regenerated while shots 1–4 and 6–10 hit SHA-256 cache.
4. **Attachment 3 (Public Post + AI Label ON):**
   - Post `out/film_am_9x16.mp4` on YouTube Shorts / TikTok / Instagram / LinkedIn with the platform's **AI-generated content label switched ON**.
   - Suggested post caption (personalize in your own words):
     > *Three years ago, a phone call in the middle of a morning class changed how I see time. I built "One Breath" — a short film narrated in Amharic using an open/free multi-model AI pipeline (`storyboard.json` -> Gemini Flash & TTS -> Cloudflare FLUX -> FFmpeg). One thing I learned building it: keeping a character consistent and hitting a strict 60–90s timing budget is all about contracts, caching, and measuring every call — not just prompting. If you can, call someone you love today. (Made with AI)*
