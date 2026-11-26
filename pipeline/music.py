"""Stage 5: ACE-Step 1.5 job export, candidate selection, and procedural ambient score fallback."""

from __future__ import annotations

import argparse
import json
import math
import shutil
import time
import wave
from pathlib import Path
from typing import Any

import numpy as np

from pipeline.common import (
    ASSETS_DIR,
    OUTPUTS_DIR,
    cache_output_path,
    compute_input_hash,
    ensure_dir,
    find_cached_output,
    log_run,
)
from pipeline.validate import validate_storyboard


def export_acestep_jobs(sb: dict[str, Any]) -> Path:
    music_dir = ensure_dir(OUTPUTS_DIR / "music")
    music_cfg = sb.get("music", {})
    job_payload = {
        "model": "ACE-Step/ACE-Step-1.5",
        "caption": music_cfg.get("caption", ""),
        "tempo_bpm": music_cfg.get("tempo_bpm", 62),
        "key": music_cfg.get("key", "D minor"),
        "time_signature": music_cfg.get("time_signature", "4/4"),
        "instrumental": music_cfg.get("instrumental", True),
        "duration_s": music_cfg.get("duration_s", 85.0),
        "selected_candidate": music_cfg.get("selected_candidate", "cand_01"),
        "candidates": music_cfg.get("candidates", []),
    }
    manifest = music_dir / "acestep_jobs.json"
    manifest.write_text(json.dumps(job_payload, indent=2) + "\n", encoding="utf-8")
    return manifest


def synthesize_ambient_fallback(out_wav: Path, duration_s: float = 90.0, bpm: int = 62) -> None:
    """Create a gentle royalty-free D-minor felt-piano + low string pad underscore in pure Python/NumPy."""
    sr = 48000
    n_samples = int(duration_s * sr)
    t = np.linspace(0.0, duration_s, n_samples, endpoint=False, dtype=np.float64)

    # Gentle D-minor chord progression: Dm -> Bbmaj7 -> Gm7 -> A7sus4 (each 4 beats at ~62 BPM)
    beat_s = 60.0 / bpm
    bar_s = beat_s * 4.0
    chords = [
        [146.83, 220.00, 261.63, 349.23],  # Dm7
        [116.54, 174.61, 220.00, 293.66],  # Bbmaj7
        [98.00, 174.61, 233.08, 293.66],   # Gm7
        [110.00, 164.81, 220.00, 293.66],  # Asus4 -> Am
    ]

    pad = np.zeros(n_samples, dtype=np.float64)
    piano = np.zeros(n_samples, dtype=np.float64)

    total_bars = int(math.ceil(duration_s / bar_s))
    for bar_idx in range(total_bars):
        start_s = bar_idx * bar_s
        end_s = min(duration_s, (bar_idx + 1) * bar_s)
        i0, i1 = int(start_s * sr), int(end_s * sr)
        if i1 <= i0:
            continue
        seg_t = t[i0:i1] - start_s
        seg_dur = end_s - start_s

        # Soft cello-like sustained swell envelope
        env_pad = np.sin(np.pi * np.clip(seg_t / max(seg_dur, 0.1), 0.0, 1.0)) ** 0.8
        freqs = chords[bar_idx % len(chords)]
        for idx, f in enumerate(freqs):
            harm = 0.7 * np.sin(2.0 * np.pi * f * seg_t) + 0.2 * np.sin(2.0 * np.pi * (f * 2.0) * seg_t)
            weight = 0.18 if idx == 0 else 0.09
            pad[i0:i1] += weight * env_pad * harm

        # Sparse felt-piano arpeggio notes (2 notes per bar, leaving generous space for voice)
        for beat_offset, note_idx in [(0.0, 1), (2.0 * beat_s, 3)]:
            n_start = start_s + beat_offset
            if n_start >= duration_s:
                break
            ni0 = int(n_start * sr)
            ni1 = min(n_samples, ni0 + int(3.2 * sr))
            nt = t[ni0:ni1] - n_start
            nf = freqs[note_idx] * (2.0 if note_idx == 3 else 1.0)
            attack = 1.0 - np.exp(-nt / 0.025)
            decay = np.exp(-nt / 1.35)
            tone = 0.85 * np.sin(2.0 * np.pi * nf * nt) + 0.15 * np.sin(2.0 * np.pi * (nf * 2.0) * nt)
            piano[ni0:ni1] += 0.16 * attack * decay * tone

    mix = pad + piano
    # Global fade in/out
    fade_in = int(2.0 * sr)
    fade_out = int(3.0 * sr)
    mix[:fade_in] *= np.linspace(0.0, 1.0, fade_in)
    mix[-fade_out:] *= np.linspace(1.0, 0.0, fade_out)

    peak = np.max(np.abs(mix)) or 1.0
    mix = mix / peak * 0.45
    stereo = np.stack([mix, mix * 0.98], axis=1)
    pcm = (np.clip(stereo, -1.0, 1.0) * 32767.0).astype(np.int16)

    ensure_dir(out_wav.parent)
    with wave.open(str(out_wav), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def resolve_score(sb: dict[str, Any], force_fallback: bool = False) -> Path:
    music_dir = ensure_dir(OUTPUTS_DIR / "music")
    music_cfg = sb.get("music", {})
    selected = music_cfg.get("selected_candidate", "cand_01")

    if not force_fallback:
        for ext in (".wav", ".mp3", ".flac"):
            cand = music_dir / f"{selected}{ext}"
            if cand.exists() and cand.stat().st_size > 0:
                shutil.copy2(cand, music_dir / f"score_active{ext}")
                print(f"[music] Using ACE-Step candidate: {cand.name}")
                return cand

    # Check assets/fallback_score.* or synthesize clean local underscore
    ensure_dir(ASSETS_DIR)
    fallback_asset = ASSETS_DIR / "fallback_score.wav"
    payload = {
        "mode": "ambient_fallback",
        "bpm": music_cfg.get("tempo_bpm", 62),
        "key": music_cfg.get("key", "D minor"),
        "dur": 92.0,
    }
    h = compute_input_hash(payload)
    cached = find_cached_output("music", "score_fallback", "shared", h)
    if cached is None:
        t0 = time.perf_counter()
        cached = cache_output_path("music", "score_fallback", "shared", h, ".wav")
        synthesize_ambient_fallback(cached, duration_s=92.0, bpm=int(music_cfg.get("tempo_bpm", 62)))
        latency = time.perf_counter() - t0
        log_run(
            stage="music",
            shot_id="score_fallback",
            lang="shared",
            model="local-ambient-dminor",
            params=payload,
            seed=1001,
            latency_s=latency,
            est_cost_usd=0.0,
            status="ok",
        )
        shutil.copy2(cached, fallback_asset)
        print(f"[music] Synthesized royalty-free ambient fallback score: {cached.name}")
    else:
        print(f"[music] Using cached ambient fallback score: {cached.name}")

    active = music_dir / "score_active.wav"
    shutil.copy2(cached, active)
    return active


def main() -> int:
    parser = argparse.ArgumentParser(description="Export ACE-Step jobs and resolve active film score.")
    parser.add_argument("--fallback", action="store_true", help="Force royalty-free local ambient score fallback")
    args = parser.parse_args()

    sb = validate_storyboard()
    manifest = export_acestep_jobs(sb)
    print(f"[music] Wrote ACE-Step 1.5 job manifest: {manifest}")
    active = resolve_score(sb, force_fallback=args.fallback)
    print(f"[music] Active score ready: {active}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
