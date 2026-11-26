"""Stage 4: Wan 2.2 TI2V-5B job export/import and FFmpeg Ken Burns fallback clips."""

from __future__ import annotations

import argparse
import json
import shutil
import time
from pathlib import Path
from typing import Any

from pipeline.common import (
    OUTPUTS_DIR,
    append_failure_note,
    cache_output_path,
    check_prompt_safety,
    compute_input_hash,
    ensure_dir,
    find_cached_output,
    log_run,
    probe_duration_s,
    run_ffmpeg,
)
from pipeline.validate import validate_storyboard


def _max_shot_duration(sb: dict[str, Any], shot: dict[str, Any]) -> float:
    sid = shot["id"]
    dur = float(shot["min_duration_s"])
    for lang_info in sb.get("timings", {}).values():
        shot_info = lang_info.get("shots", {}).get(sid)
        if shot_info:
            dur = max(dur, float(shot_info["shot_duration_s"]))
    return round(dur + 0.5, 3)


def export_wan_jobs(sb: dict[str, Any]) -> Path:
    """Write Wan 2.2 TI2V-5B 480p job manifest for Kaggle notebook execution."""
    video_dir = ensure_dir(OUTPUTS_DIR / "video")
    jobs = []
    for shot in sb["shots"]:
        sid = shot["id"]
        if shot.get("visual_mode", "keyframe_and_video") != "keyframe_and_video":
            continue
        check_prompt_safety(shot["motion_prompt"], context=f"{sid}.motion_prompt")
        kf = OUTPUTS_DIR / "keyframes" / f"{sid}.png"
        jobs.append(
            {
                "shot_id": sid,
                "keyframe": str(kf.relative_to(OUTPUTS_DIR.parent)).replace("\\", "/"),
                "motion_prompt": shot["motion_prompt"],
                "seed": int(shot["seed"]),
                "size": "832*480",
                "target_duration_s": _max_shot_duration(sb, shot),
                "output_clip": f"outputs/video/{sid}.mp4",
            }
        )
    manifest_path = video_dir / "wan22_jobs.json"
    manifest_path.write_text(json.dumps({"model": "Wan-AI/Wan2.2-TI2V-5B", "jobs": jobs}, indent=2) + "\n", encoding="utf-8")
    return manifest_path


def _zoompan_filter(direction: str, frames: int, width: int, height: int) -> str:
    # Render at 2x upscale then zoompan smoothly at 24fps to avoid jitter
    scale_w, scale_h = width * 2, height * 2
    if direction == "zoom_in":
        zp = f"z='min(zoom+0.0008,1.15)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
    elif direction == "zoom_out":
        zp = f"z='if(lte(on,1),1.15,max(1.0,zoom-0.0008))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
    elif direction == "pan_left":
        zp = f"z='1.12':x='max(0,(iw-iw/zoom)*(1-on/{max(frames,1)}))':y='ih/2-(ih/zoom/2)'"
    elif direction == "pan_right":
        zp = f"z='1.12':x='min(iw-iw/zoom,(iw-iw/zoom)*(on/{max(frames,1)}))':y='ih/2-(ih/zoom/2)'"
    elif direction == "tilt_up":
        zp = f"z='1.12':x='iw/2-(iw/zoom/2)':y='max(0,(ih-ih/zoom)*(1-on/{max(frames,1)}))'"
    else:
        zp = f"z='1.02':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
    return (
        f"scale={scale_w}:{scale_h}:force_original_aspect_ratio=increase,"
        f"crop={scale_w}:{scale_h},"
        f"zoompan={zp}:d={frames}:s={width}x{height}:fps=24,"
        "format=yuv420p"
    )


def render_ken_burns(keyframe_path: Path, out_path: Path, duration_s: float, direction: str) -> None:
    frames = max(24, int(round(duration_s * 24)))
    vf = _zoompan_filter(direction, frames=frames, width=1024, height=1024)
    run_ffmpeg(
        [
            "-loop",
            "1",
            "-i",
            str(keyframe_path),
            "-vf",
            vf,
            "-t",
            f"{duration_s:.3f}",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "18",
            "-r",
            "24",
            "-an",
            str(out_path),
        ],
        desc=f"ken_burns_{keyframe_path.stem}",
    )


def import_kaggle_clips(import_dir: Path, gpu_minutes_per_clip: float) -> None:
    video_dir = ensure_dir(OUTPUTS_DIR / "video")
    for mp4 in sorted(import_dir.glob("shot_*.mp4")):
        dst = video_dir / mp4.name
        shutil.copy2(mp4, dst)
        log_run(
            stage="shots",
            shot_id=mp4.stem,
            lang="shared",
            model="Wan-AI/Wan2.2-TI2V-5B",
            params={"source": "kaggle_import", "resolution": "480p", "gpu_minutes": gpu_minutes_per_clip},
            seed=None,
            latency_s=round(gpu_minutes_per_clip * 60.0, 2),
            est_cost_usd=0.0,
            status="ok",
        )
        print(f"[shots] Imported Kaggle Wan 2.2 clip: {dst.name}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare Wan 2.2 jobs and build/fallback moving shots.")
    parser.add_argument("--no-video", action="store_true", help="Skip Wan 2.2 lookup and render Ken Burns fallback directly")
    parser.add_argument("--import-kaggle-dir", type=Path, help="Import generated Wan 2.2 shot_*.mp4 clips from folder")
    parser.add_argument("--gpu-minutes", type=float, default=3.5, help="Measured Kaggle GPU minutes per imported clip")
    parser.add_argument("--shot", help="Process only one shot id")
    args = parser.parse_args()

    sb = validate_storyboard()
    if args.import_kaggle_dir:
        import_kaggle_clips(args.import_kaggle_dir, args.gpu_minutes)

    manifest = export_wan_jobs(sb)
    print(f"[shots] Wrote Wan 2.2 Kaggle job manifest: {manifest}")

    shots_dir = ensure_dir(OUTPUTS_DIR / "shots")
    video_dir = ensure_dir(OUTPUTS_DIR / "video")

    for shot in sb["shots"]:
        sid = shot["id"]
        if args.shot and sid != args.shot:
            continue
        if shot.get("visual_mode", "keyframe_and_video") != "keyframe_and_video":
            continue

        kf_path = OUTPUTS_DIR / "keyframes" / f"{sid}.png"
        if not kf_path.exists():
            raise FileNotFoundError(f"Missing keyframe {kf_path}. Run `python -m pipeline.keyframes` first.")

        dur_s = _max_shot_duration(sb, shot)
        direction = shot.get("ken_burns_direction", "zoom_in")
        wan_clip = video_dir / f"{sid}.mp4"

        if not args.no_video and wan_clip.exists() and wan_clip.stat().st_size > 0:
            clip_dur = probe_duration_s(wan_clip)
            payload = {"mode": "wan22", "clip_size": wan_clip.stat().st_size, "dur": dur_s, "kf": compute_input_hash(kf_path.name)}
            h = compute_input_hash(payload)
            cached = find_cached_output("shots", sid, "shared", h)
            if cached is None:
                cached = cache_output_path("shots", sid, "shared", h, ".mp4")
                if clip_dur >= dur_s:
                    run_ffmpeg(["-i", str(wan_clip), "-t", f"{dur_s:.3f}", "-c:v", "libx264", "-r", "24", "-an", str(cached)], desc=f"trim_{sid}")
                else:
                    # Slow gentle tpad/setpts stretch if Wan clip is slightly shorter than narration
                    factor = min(1.35, dur_s / max(clip_dur, 0.5))
                    run_ffmpeg(
                        [
                            "-i",
                            str(wan_clip),
                            "-vf",
                            f"setpts={factor:.4f}*PTS,tpad=stop_mode=clone:stop_duration={max(0.0, dur_s - clip_dur*factor):.3f}",
                            "-t",
                            f"{dur_s:.3f}",
                            "-c:v",
                            "libx264",
                            "-r",
                            "24",
                            "-an",
                            str(cached),
                        ],
                        desc=f"fit_{sid}",
                    )
            shutil.copy2(cached, shots_dir / f"{sid}.mp4")
            print(f"[shots] {sid}: using Wan 2.2 clip ({clip_dur:.2f}s -> {dur_s:.2f}s)")
            continue

        # Ken Burns fallback
        kf_hash = compute_input_hash({"bytes": kf_path.stat().st_size, "mtime": int(kf_path.stat().st_mtime)})
        payload = {"mode": "ken_burns", "direction": direction, "dur_s": dur_s, "kf_hash": kf_hash}
        h = compute_input_hash(payload)
        cached = find_cached_output("shots", sid, "shared", h)
        if cached is None:
            t0 = time.perf_counter()
            cached = cache_output_path("shots", sid, "shared", h, ".mp4")
            render_ken_burns(kf_path, cached, dur_s, direction)
            latency = time.perf_counter() - t0
            log_run(
                stage="shots",
                shot_id=sid,
                lang="shared",
                model="ffmpeg-ken-burns",
                params={"direction": direction, "duration_s": dur_s},
                seed=int(shot["seed"]),
                latency_s=latency,
                est_cost_usd=0.0,
                status="ok",
            )
            if not args.no_video:
                append_failure_note(
                    "Wan 2.2 video clip unavailable locally — Ken Burns fallback active",
                    f"- **Shot:** `{sid}`\n"
                    "- **Reason:** No Kaggle Wan 2.2 output found at `outputs/video/shot_*.mp4`.\n"
                    "- **Fallback:** Used deterministic FFmpeg `zoompan` Ken Burns motion so the pipeline completes cleanly.",
                )
            print(f"[shots] {sid}: rendered Ken Burns ({direction}, {dur_s:.2f}s)")
        else:
            print(f"[shots] {sid}: cached Ken Burns ({cached.name})")

        shutil.copy2(cached, shots_dir / f"{sid}.mp4")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
