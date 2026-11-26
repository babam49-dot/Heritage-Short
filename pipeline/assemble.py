"""Stage 6: Pure FFmpeg assembly (radio cut, 9:16 & 16:9 exports, subtitles, ducking, two-pass loudnorm)."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import textwrap
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from pipeline.common import (
    OUT_DIR,
    OUTPUTS_DIR,
    ROOT,
    ensure_dir,
    get_ffmpeg_exe,
    get_language_meta,
    probe_duration_s,
    run_ffmpeg,
)
from pipeline.music import resolve_score
from pipeline.validate import validate_storyboard


def _format_srt_time(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    h = ms_total // 3_600_000
    m = (ms_total % 3_600_000) // 60_000
    s = (ms_total % 60_000) // 1000
    ms = ms_total % 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _wrap_subtitle(text: str, max_chars: int = 38) -> str:
    lines = textwrap.wrap(text.strip(), width=max_chars)
    if len(lines) <= 2:
        return "\n".join(lines)
    # Re-wrap slightly wider if needed to stay at most 2 lines
    lines = textwrap.wrap(text.strip(), width=max(max_chars, len(text) // 2 + 4))
    return "\n".join(lines[:2])


def build_timeline(sb: dict[str, Any], lang: str) -> tuple[list[dict[str, Any]], float]:
    timings_map = sb.get("timings", {}).get(lang)
    timeline: list[dict[str, Any]] = []
    cursor = 0.0

    for shot in sb["shots"]:
        sid = shot["id"]
        if timings_map and sid in timings_map.get("shots", {}):
            s_info = timings_map["shots"][sid]
            dur = float(s_info["shot_duration_s"])
            nar_s = float(s_info["narration_s"])
            audio_rel = s_info.get("audio_path", "")
            audio_path = (ROOT / audio_rel) if audio_rel else None
        else:
            dur = float(sb["end_card"]["duration_s"]) if shot.get("visual_mode") == "end_card" else float(shot["min_duration_s"])
            nar_s = 0.0
            audio_path = None

        timeline.append(
            {
                "shot": shot,
                "start_s": round(cursor, 3),
                "duration_s": round(dur, 3),
                "narration_s": round(nar_s, 3),
                "audio_path": audio_path if (audio_path and audio_path.exists()) else None,
            }
        )
        cursor += dur

    return timeline, round(cursor, 3)


def write_srt(timeline: list[dict[str, Any]], out_srt: Path, sub_lang: str = "en") -> Path:
    ensure_dir(out_srt.parent)
    blocks: list[str] = []
    idx = 1
    for item in timeline:
        shot = item["shot"]
        text = shot["narration"].get(sub_lang, "").strip() or shot["narration"].get("en", "").strip()
        if not text:
            continue
        start = item["start_s"] + 0.1
        end = min(item["start_s"] + item["duration_s"] - 0.1, start + max(item["narration_s"], item["duration_s"] - 0.35))
        wrapped = _wrap_subtitle(text, max_chars=38)
        blocks.append(f"{idx}\n{_format_srt_time(start)} --> {_format_srt_time(end)}\n{wrapped}\n")
        idx += 1
    out_srt.write_text("\n".join(blocks), encoding="utf-8")
    return out_srt


def _load_font(size: int, prefer_ethiopic: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = []
    if prefer_ethiopic:
        candidates.extend(
            [
                str(ROOT / "assets" / "fonts" / "NotoSansEthiopic-Regular.ttf"),
                "C:/Windows/Fonts/ebrima.ttf",
                "C:/Windows/Fonts/nyala.ttf",
                "/usr/share/fonts/truetype/noto/NotoSansEthiopic-Regular.ttf",
            ]
        )
    candidates.extend(
        [
            str(ROOT / "assets" / "fonts" / "NotoSans-Regular.ttf"),
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/segoeui.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def render_end_card_png(sb: dict[str, Any], out_png: Path, width: int, height: int) -> Path:
    ensure_dir(out_png.parent)
    img = Image.new("RGB", (width, height), color=(14, 15, 18))
    draw = ImageDraw.Draw(img)
    title = sb["end_card"]["text"]
    sub = sb["end_card"].get("subtext", "")
    f_main = _load_font(size=max(36, width // 18))
    f_sub = _load_font(size=max(22, width // 36))

    bbox1 = draw.textbbox((0, 0), title, font=f_main)
    w1, h1 = bbox1[2] - bbox1[0], bbox1[3] - bbox1[1]
    draw.text(((width - w1) / 2, height * 0.44 - h1 / 2), title, fill=(242, 238, 230), font=f_main)

    if sub:
        bbox2 = draw.textbbox((0, 0), sub, font=f_sub)
        w2, _ = bbox2[2] - bbox2[0], bbox2[3] - bbox2[1]
        draw.text(((width - w2) / 2, height * 0.53), sub, fill=(185, 180, 172), font=f_sub)

    img.save(out_png, format="PNG")
    return out_png


def render_subtitle_overlay_png(text: str, out_png: Path, width: int, height: int, is_ethiopic: bool = False) -> Path:
    """Render a transparent PNG subtitle bar inside the safe area (works even if FFmpeg lacks libass)."""
    ensure_dir(out_png.parent)
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font_size = max(28, int(width * 0.032) if width > height else int(width * 0.042))
    font = _load_font(font_size, prefer_ethiopic=is_ethiopic)
    wrapped = _wrap_subtitle(text, max_chars=38 if width < height else 46)

    bbox = draw.multiline_textbbox((0, 0), wrapped, font=font, align="center", spacing=8)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = 26, 16
    safe_bottom = int(height * (0.16 if height > width else 0.08))
    y_top = height - safe_bottom - th - pad_y
    x_left = (width - tw) // 2

    draw.rounded_rectangle(
        [x_left - pad_x, y_top - pad_y, x_left + tw + pad_x, y_top + th + pad_y],
        radius=12,
        fill=(10, 10, 12, 165),
    )
    draw.multiline_text((x_left, y_top), wrapped, font=font, fill=(248, 246, 240, 255), align="center", spacing=8)
    img.save(out_png, format="PNG")
    return out_png


def _ffmpeg_has_filter(name: str) -> bool:
    proc = subprocess.run([get_ffmpeg_exe(), "-filters"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return bool(re.search(rf"\b{re.escape(name)}\b", proc.stdout))


def _mix_audio_two_pass(
    timeline: list[dict[str, Any]],
    score_path: Path,
    total_s: float,
    out_wav: Path,
) -> Path:
    """Mix narration stem + sidechain-ducked score, then apply two-pass EBU R128 loudnorm (-14 LUFS, -1 dB TP)."""
    ensure_dir(out_wav.parent)
    tmp_dir = ensure_dir(OUTPUTS_DIR / "tmp")
    narration_inputs: list[str] = []
    delay_filters: list[str] = []
    mix_labels: list[str] = []

    idx = 0
    for item in timeline:
        ap = item["audio_path"]
        if ap is None:
            continue
        delay_ms = int(round(item["start_s"] * 1000))
        narration_inputs.extend(["-i", str(ap)])
        delay_filters.append(f"[{idx}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,adelay={delay_ms}|{delay_ms}[n{idx}]")
        mix_labels.append(f"[n{idx}]")
        idx += 1

    raw_mix = tmp_dir / f"{out_wav.stem}_raw.wav"
    if idx == 0:
        # Pure music fallback if no narration files exist
        run_ffmpeg(
            [
                "-stream_loop",
                "-1",
                "-i",
                str(score_path),
                "-t",
                f"{total_s:.3f}",
                "-af",
                f"afade=t=in:st=0:d=1.5,afade=t=out:st={max(0.5, total_s - 2.5):.3f}:d=2.5",
                "-ar",
                "48000",
                "-ac",
                "2",
                str(raw_mix),
            ],
            desc="music_only_mix",
        )
    else:
        score_idx = idx
        narration_inputs.extend(["-stream_loop", "-1", "-i", str(score_path)])
        if idx == 1:
            nar_sum = f"{delay_filters[0].replace('[n0]', '[nar]')}"
        else:
            nar_sum = ";".join(delay_filters) + f";{''.join(mix_labels)}amix=inputs={idx}:duration=longest:normalize=0[nar]"

        fade_out_st = max(0.5, total_s - 2.5)
        filter_complex = (
            f"{nar_sum};"
            f"[nar]asplit=2[nar_sc][nar_mix];"
            f"[{score_idx}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
            f"atrim=0:{total_s:.3f},asetpts=PTS-STARTPTS,"
            f"volume=0.42,afade=t=in:st=0:d=1.5,afade=t=out:st={fade_out_st:.3f}:d=2.5[mus];"
            f"[mus][nar_sc]sidechaincompress=threshold=0.02:ratio=6:attack=300:release=1500[ducked];"
            f"[nar_mix][ducked]amix=inputs=2:duration=longest:normalize=0,atrim=0:{total_s:.3f}[mix]"
        )
        run_ffmpeg(
            [*narration_inputs, "-filter_complex", filter_complex, "-map", "[mix]", "-ar", "48000", "-ac", "2", str(raw_mix)],
            desc="sidechain_duck_mix",
        )

    # Pass 1: measure loudnorm stats
    ffmpeg = get_ffmpeg_exe()
    pass1 = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(raw_mix),
            "-af",
            "loudnorm=I=-14:TP=-1.0:LRA=11:print_format=json",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    json_match = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", pass1.stderr, re.DOTALL)
    if json_match:
        stats = json.loads(json_match.group(0))
        ln_filter = (
            f"loudnorm=I=-14:TP=-1.0:LRA=11:"
            f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
            f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
            f"offset={stats['target_offset']}:linear=true"
        )
    else:
        ln_filter = "loudnorm=I=-14:TP=-1.0:LRA=11"

    # Pass 2: apply linear loudness normalisation
    run_ffmpeg(["-i", str(raw_mix), "-af", ln_filter, "-ar", "48000", "-ac", "2", str(out_wav)], desc="loudnorm_pass2")
    return out_wav


def _build_shot_segment(
    *,
    item: dict[str, Any],
    sb: dict[str, Any],
    width: int,
    height: int,
    sub_png: Path | None,
    out_seg: Path,
    radio_cut: bool,
) -> None:
    shot = item["shot"]
    sid = shot["id"]
    dur = item["duration_s"]
    mode = shot.get("visual_mode", "keyframe_and_video")

    inputs: list[str] = []
    if radio_cut or mode == "black_screen":
        inputs.extend(["-f", "lavfi", "-i", f"color=c=0x0B0C0E:s={width}x{height}:r=24:d={dur:.3f}"])
        base_vf = "[0:v]format=yuv420p"
    elif mode == "end_card":
        ec_png = OUTPUTS_DIR / "tmp" / f"end_card_{width}x{height}.png"
        render_end_card_png(sb, ec_png, width, height)
        inputs.extend(["-loop", "1", "-t", f"{dur:.3f}", "-i", str(ec_png)])
        base_vf = "[0:v]format=yuv420p"
    else:
        clip_path = OUTPUTS_DIR / "shots" / f"{sid}.mp4"
        if not clip_path.exists():
            raise FileNotFoundError(f"Missing shot clip {clip_path}. Run `python -m pipeline.shots` first.")
        inputs.extend(["-i", str(clip_path)])
        clip_dur = probe_duration_s(clip_path)
        pad_tail = max(0.0, dur - clip_dur)
        tpad = f",tpad=stop_mode=clone:stop_duration={pad_tail:.3f}" if pad_tail > 0.02 else ""
        base_vf = (
            f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height}{tpad},trim=0:{dur:.3f},setpts=PTS-STARTPTS,fps=24,format=yuv420p"
        )

    if sub_png is not None:
        inputs.extend(["-loop", "1", "-t", f"{dur:.3f}", "-i", str(sub_png)])
        fc = f"{base_vf}[bg];[bg][1:v]overlay=0:0:shortest=1[v]"
        run_ffmpeg(
            [*inputs, "-filter_complex", fc, "-map", "[v]", "-t", f"{dur:.3f}", "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-r", "24", "-an", str(out_seg)],
            desc=f"seg_{sid}",
        )
    else:
        run_ffmpeg(
            [*inputs, "-filter_complex", f"{base_vf}[v]", "-map", "[v]", "-t", f"{dur:.3f}", "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-r", "24", "-an", str(out_seg)],
            desc=f"seg_{sid}",
        )


def assemble_version(
    *,
    sb: dict[str, Any],
    lang: str,
    width: int,
    height: int,
    ratio_label: str,
    radio_cut: bool = False,
) -> Path:
    ensure_dir(OUT_DIR)
    tmp_dir = ensure_dir(OUTPUTS_DIR / "tmp" / f"{lang}_{ratio_label}_{'radio' if radio_cut else 'film'}")
    sub_dir = ensure_dir(OUTPUTS_DIR / "subtitles")

    timeline, total_s = build_timeline(sb, lang)
    en_srt = write_srt(timeline, sub_dir / f"{lang}_en.srt", sub_lang="en")
    if lang != "en":
        write_srt(timeline, sub_dir / f"{lang}_native.srt", sub_lang=lang)
    print(f"[assemble] Subtitles written: {en_srt} (total timeline {total_s:.2f}s)")

    score_path = resolve_score(sb)
    mix_wav = tmp_dir / "master_audio.wav"
    _mix_audio_two_pass(timeline, score_path, total_s, mix_wav)

    seg_paths: list[Path] = []
    for item in timeline:
        shot = item["shot"]
        sid = shot["id"]
        sub_text = shot["narration"].get("en", "").strip()
        sub_png: Path | None = None
        if sub_text:
            sub_png = tmp_dir / f"sub_{sid}.png"
            render_subtitle_overlay_png(sub_text, sub_png, width, height, is_ethiopic=False)

        seg_path = tmp_dir / f"seg_{sid}.mp4"
        _build_shot_segment(
            item=item,
            sb=sb,
            width=width,
            height=height,
            sub_png=sub_png,
            out_seg=seg_path,
            radio_cut=radio_cut,
        )
        seg_paths.append(seg_path)

    concat_list = tmp_dir / "concat.txt"
    concat_list.write_text(
        "\n".join(f"file '{p.resolve().as_posix()}'" for p in seg_paths) + "\n",
        encoding="utf-8",
    )

    out_name = f"radio_cut_{lang}.mp4" if radio_cut else f"film_{lang}_{ratio_label}.mp4"
    out_mp4 = OUT_DIR / out_name

    run_ffmpeg(
        [
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list),
            "-i",
            str(mix_wav),
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-r",
            "24",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            "-shortest",
            str(out_mp4),
        ],
        desc=f"assemble_{out_name}",
    )
    print(f"[assemble] Exported: {out_mp4} ({out_mp4.stat().st_size / (1024 * 1024):.2f} MB)")

    if not radio_cut and ratio_label == "9x16":
        preview_mp4 = OUT_DIR / f"film_{lang}_9x16_preview.mp4"
        run_ffmpeg(
            [
                "-i",
                str(out_mp4),
                "-vf",
                "scale=540:960",
                "-c:v",
                "libx264",
                "-preset",
                "medium",
                "-crf",
                "28",
                "-maxrate",
                "750k",
                "-bufsize",
                "1500k",
                "-c:a",
                "aac",
                "-b:a",
                "96k",
                "-movflags",
                "+faststart",
                str(preview_mp4),
            ],
            desc=f"preview_{lang}",
        )
        print(f"[assemble] Preview (<10 MB target): {preview_mp4} ({preview_mp4.stat().st_size / (1024 * 1024):.2f} MB)")

    return out_mp4


def main() -> int:
    parser = argparse.ArgumentParser(description="Assemble radio cut or final 9:16 and 16:9 films with FFmpeg.")
    parser.add_argument("--lang", default="am", help="Language code to assemble (e.g. am, ti, om, en)")
    parser.add_argument("--all", action="store_true", help="Assemble all languages present in storyboard.timings")
    parser.add_argument("--radio-cut", action="store_true", help="Build Phase 1 black-screen radio cut")
    args = parser.parse_args()

    sb = validate_storyboard()
    if args.all:
        langs = [l for l, info in sb.get("timings", {}).items() if info.get("within_budget", True)]
        if not langs:
            langs = [args.lang]
    else:
        langs = [args.lang]

    for lang in langs:
        if args.radio_cut:
            assemble_version(sb=sb, lang=lang, width=720, height=1280, ratio_label="9x16", radio_cut=True)
        else:
            assemble_version(sb=sb, lang=lang, width=1080, height=1920, ratio_label="9x16", radio_cut=False)
            assemble_version(sb=sb, lang=lang, width=1920, height=1080, ratio_label="16x9", radio_cut=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
