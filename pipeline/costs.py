"""Generate COSTS.md from measured runs.jsonl telemetry."""

from __future__ import annotations

import json
from collections import defaultdict

from pipeline.common import ROOT, RUNS_LOG, utc_now_iso

# Approximate public list-price equivalents for comparison (free tier actual = $0)
LIST_PRICE_EQ_USD = {
    "gemini-3.8-flash": 0.0005,
    "gemini-3.5-flash-lite": 0.0001,
    "gemini-3.8-flash-tts": 0.004,
    "@cf/black-forest-labs/flux-2-klein-4b": 0.003,
    "@cf/black-forest-labs/flux-1-schnell": 0.003,
    "Wan-AI/Wan2.2-TI2V-5B": 0.08,
    "ACE-Step/ACE-Step-1.5": 0.02,
    "ffmpeg-ken-burns": 0.0,
    "local-ambient-dminor": 0.0,
}


def main() -> int:
    rows = []
    if RUNS_LOG.exists():
        for line in RUNS_LOG.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))

    by_stage: dict[str, dict[str, float | int]] = defaultdict(
        lambda: {"ok": 0, "error": 0, "latency_s": 0.0, "gpu_min": 0.0, "actual_usd": 0.0, "list_usd": 0.0}
    )

    for r in rows:
        st = r["stage"]
        b = by_stage[st]
        if r["status"] == "ok":
            b["ok"] += 1
        else:
            b["error"] += 1
        b["latency_s"] += float(r.get("latency_s", 0.0))
        b["actual_usd"] += float(r.get("est_cost_usd", 0.0))
        model = r.get("model", "")
        b["list_usd"] += LIST_PRICE_EQ_USD.get(model, 0.002) if r["status"] == "ok" else 0.0
        gpu_min = r.get("params", {}).get("gpu_minutes")
        if gpu_min:
            b["gpu_min"] += float(gpu_min)

    lines = [
        "# Measured Costs, Latency, and GPU Time",
        "",
        f"_Auto-generated from `runs.jsonl` at {utc_now_iso()}_",
        "",
        "## Per-Stage Summary",
        "",
        "| Stage | Successful Calls | Failed/Retried Calls | Total Latency (s) | Kaggle GPU Minutes | Actual Cost (USD) | List-Price Equivalent (USD) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    tot_lat = tot_gpu = tot_act = tot_list = 0.0
    for st, b in sorted(by_stage.items()):
        lines.append(
            f"| {st} | {b['ok']} | {b['error']} | {b['latency_s']:.2f} | {b['gpu_min']:.2f} | "
            f"${b['actual_usd']:.4f} | ${b['list_usd']:.4f} |"
        )
        tot_lat += float(b["latency_s"])
        tot_gpu += float(b["gpu_min"])
        tot_act += float(b["actual_usd"])
        tot_list += float(b["list_usd"])

    lines.extend(
        [
            f"| **Total** | **{sum(int(v['ok']) for v in by_stage.values())}** | "
            f"**{sum(int(v['error']) for v in by_stage.values())}** | **{tot_lat:.2f}** | "
            f"**{tot_gpu:.2f}** | **${tot_act:.4f}** | **${tot_list:.4f}** |",
            "",
            "## Free-Tier Limits Observed",
            "",
            "- **Gemini API (`gemini-3.8-flash`, `gemini-3.8-flash-tts`):** Free tier ($0) with per-project RPM/RPD caps; `v1beta` required for TTS.",
            "- **Cloudflare Workers AI (`@cf/black-forest-labs/flux-2-klein-4b`):** Free daily neurons allowance (~50–170 images/day depending on size).",
            "- **Kaggle (`2x T4`):** ~30 GPU hours/week free quota; drafting Wan 2.2 at 480p saves ~60% GPU minutes over 720p.",
            "- **FFmpeg Assembly:** $0 local compute.",
            "",
        ]
    )
    (ROOT / "COSTS.md").write_text("\n".join(lines), encoding="utf-8")
    print("[costs] Updated COSTS.md from runs.jsonl")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
