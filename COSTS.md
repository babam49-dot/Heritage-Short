# Measured Costs, Latency, and GPU Time

_Auto-generated from `runs.jsonl` at 2026-11-26T22:11:41+00:00_

## Per-Stage Summary

| Stage | Successful Calls | Failed/Retried Calls | Total Latency (s) | Kaggle GPU Minutes | Actual Cost (USD) | List-Price Equivalent (USD) |
|---|---:|---:|---:|---:|---:|---:|
| keyframes | 9 | 0 | 164.56 | 0.00 | $0.0000 | $0.0270 |
| music | 1 | 0 | 6.85 | 0.00 | $0.0000 | $0.0000 |
| narration | 32 | 72 | 572.92 | 0.00 | $0.0000 | $0.0880 |
| references | 3 | 1 | 47.60 | 0.00 | $0.0000 | $0.0090 |
| script | 3 | 6 | 207.65 | 0.00 | $0.0000 | $0.0003 |
| shots | 9 | 0 | 115.05 | 0.00 | $0.0000 | $0.0000 |
| smoke_test | 4 | 4 | 90.57 | 0.00 | $0.0000 | $0.0072 |
| **Total** | **61** | **83** | **1205.19** | **0.00** | **$0.0000** | **$0.1315** |

## Free-Tier Limits Observed

- **Gemini API (`gemini-3.8-flash`, `gemini-3.8-flash-tts`):** Free tier ($0) with per-project RPM/RPD caps; `v1beta` required for TTS.
- **Cloudflare Workers AI (`@cf/black-forest-labs/flux-2-klein-4b`):** Free daily neurons allowance (~50–170 images/day depending on size).
- **Kaggle (`2x T4`):** ~30 GPU hours/week free quota; drafting Wan 2.2 at 480p saves ~60% GPU minutes over 720p.
- **FFmpeg Assembly:** $0 local compute.
