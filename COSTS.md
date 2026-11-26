# Measured Costs, Latency, and GPU Time

_Auto-generated from `runs.jsonl` at 2026-11-26T21:28:35+00:00_

## Per-Stage Summary

| Stage | Successful Calls | Failed/Retried Calls | Total Latency (s) | Kaggle GPU Minutes | Actual Cost (USD) | List-Price Equivalent (USD) |
|---|---:|---:|---:|---:|---:|---:|
| music | 1 | 0 | 6.85 | 0.00 | $0.0000 | $0.0000 |
| narration | 22 | 50 | 452.68 | 0.00 | $0.0000 | $0.0680 |
| script | 3 | 6 | 207.65 | 0.00 | $0.0000 | $0.0003 |
| smoke_test | 2 | 3 | 70.06 | 0.00 | $0.0000 | $0.0041 |
| **Total** | **28** | **59** | **737.23** | **0.00** | **$0.0000** | **$0.0724** |

## Free-Tier Limits Observed

- **Gemini API (`gemini-3.8-flash`, `gemini-3.8-flash-tts`):** Free tier ($0) with per-project RPM/RPD caps; `v1beta` required for TTS.
- **Cloudflare Workers AI (`@cf/black-forest-labs/flux-2-klein-4b`):** Free daily neurons allowance (~50–170 images/day depending on size).
- **Kaggle (`2x T4`):** ~30 GPU hours/week free quota; drafting Wan 2.2 at 480p saves ~60% GPU minutes over 720p.
- **FFmpeg Assembly:** $0 local compute.
