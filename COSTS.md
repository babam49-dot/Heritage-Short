# Measured Costs, Latency, and GPU Time

_Auto-generated from `runs.jsonl` at 2026-11-26T21:58:40+00:00_

## Per-Stage Summary

| Stage | Successful Calls | Failed/Retried Calls | Total Latency (s) | Kaggle GPU Minutes | Actual Cost (USD) | List-Price Equivalent (USD) |
|---|---:|---:|---:|---:|---:|---:|
| keyframes | 9 | 0 | 164.56 | 0.00 | $0.0000 | $0.0270 |
| music | 1 | 0 | 6.85 | 0.00 | $0.0000 | $0.0000 |
| narration | 22 | 50 | 452.68 | 0.00 | $0.0000 | $0.0680 |
| references | 3 | 1 | 47.60 | 0.00 | $0.0000 | $0.0090 |
| script | 3 | 6 | 207.65 | 0.00 | $0.0000 | $0.0003 |
| shots | 9 | 0 | 115.05 | 0.00 | $0.0000 | $0.0000 |
| smoke_test | 4 | 4 | 90.57 | 0.00 | $0.0000 | $0.0072 |
| **Total** | **51** | **61** | **1084.95** | **0.00** | **$0.0000** | **$0.1115** |

## Free-Tier Limits Observed

- **Gemini API (`gemini-3.8-flash`, `gemini-3.8-flash-tts`):** Free tier ($0) with per-project RPM/RPD caps; `v1beta` required for TTS.
- **Cloudflare Workers AI (`@cf/black-forest-labs/flux-2-klein-4b`):** Free daily neurons allowance (~50–170 images/day depending on size).
- **Kaggle (`2x T4`):** ~30 GPU hours/week free quota; drafting Wan 2.2 at 480p saves ~60% GPU minutes over 720p.
- **FFmpeg Assembly:** $0 local compute.
