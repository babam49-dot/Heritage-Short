"""Shared configuration, caching, retries, logging, and safety utilities."""

from __future__ import annotations

import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, TypeVar

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "schema" / "storyboard.schema.json"
STORYBOARD_PATH = ROOT / "storyboard.json"
LANGUAGES_PATH = ROOT / "languages.json"
OUTPUTS_DIR = ROOT / "outputs"
ASSETS_DIR = ROOT / "assets"
OUT_DIR = ROOT / "out"
RUNS_LOG = ROOT / "runs.jsonl"
FAILURES_MD = ROOT / "FAILURES.md"

load_dotenv(ROOT / ".env")

T = TypeVar("T")

BANNED_PROMPT_TERMS = [
    "unconscious",
    "coma",
    "seizure",
    "epilepsy",
    "epileptic",
    "convulsion",
    "stroke",
    "diagnosis",
    "cardiac",
    "icu monitor",
    "ventilator",
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_ffmpeg_exe() -> str:
    """Return path to ffmpeg executable (PATH first, then imageio-ffmpeg)."""
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:
        raise RuntimeError(
            "ffmpeg not found on PATH and imageio-ffmpeg is not installed. "
            "Run `pip install -r requirements.txt` or install ffmpeg."
        ) from exc


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, data: dict[str, Any]) -> None:
    ensure_dir(path.parent)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    tmp.replace(path)


def load_storyboard() -> dict[str, Any]:
    return load_json(STORYBOARD_PATH)


def save_storyboard(data: dict[str, Any]) -> None:
    save_json(STORYBOARD_PATH, data)


def load_languages() -> dict[str, Any]:
    return load_json(LANGUAGES_PATH)


def get_language_meta(lang_code: str) -> dict[str, Any]:
    langs = load_languages()
    for group in ("primary", "optional_tests"):
        for item in langs.get(group, []):
            if item["code"] == lang_code:
                return item
    ref = langs.get("reference")
    if ref and ref["code"] == lang_code:
        return ref
    return {
        "code": lang_code,
        "name": lang_code,
        "native_name": lang_code,
        "script": "Latin",
        "font": "Noto Sans",
        "tts_test_line": "This is a short film voice test.",
        "fallback_chain": [lang_code, "am", "en"],
    }


def compute_input_hash(payload: Any) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def find_cached_output(stage: str, shot_id: str, lang: str, input_hash: str) -> Path | None:
    stage_dir = OUTPUTS_DIR / stage
    if not stage_dir.exists():
        return None
    prefix = f"{shot_id}_{lang}_{input_hash}"
    for candidate in sorted(stage_dir.glob(f"{prefix}.*")):
        if candidate.suffix in {".tmp", ".part"}:
            continue
        if candidate.is_file() and candidate.stat().st_size > 0:
            return candidate
    return None


def cache_output_path(stage: str, shot_id: str, lang: str, input_hash: str, ext: str) -> Path:
    stage_dir = ensure_dir(OUTPUTS_DIR / stage)
    ext_clean = ext if ext.startswith(".") else f".{ext}"
    return stage_dir / f"{shot_id}_{lang}_{input_hash}{ext_clean}"


def check_prompt_safety(text: str, context: str = "prompt") -> None:
    lowered = text.lower()
    for term in BANNED_PROMPT_TERMS:
        if re.search(rf"\b{re.escape(term)}\b", lowered):
            raise ValueError(
                f"Prompt safety violation in {context}: banned medical term '{term}' found. "
                "Use only 'resting', 'asleep', 'hospital room', 'hospital corridor', or 'emergency'."
            )


def log_run(
    *,
    stage: str,
    shot_id: str,
    lang: str,
    model: str,
    params: dict[str, Any],
    seed: int | None,
    latency_s: float,
    est_cost_usd: float,
    status: str,
    error: str | None = None,
) -> None:
    entry = {
        "timestamp": utc_now_iso(),
        "stage": stage,
        "shot_id": shot_id,
        "lang": lang,
        "model": model,
        "params": params,
        "seed": seed,
        "latency_s": round(latency_s, 3),
        "est_cost_usd": round(est_cost_usd, 6),
        "status": status,
        "error": error,
    }
    with RUNS_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _is_retryable(exc: Exception) -> bool:
    msg = str(exc).lower()
    non_retryable = ("api_key", "unauthorized", "invalid argument", "prompt safety", "401", "403")
    if any(tok in msg for tok in non_retryable):
        return False
    retryable = ("429", "500", "502", "503", "504", "timeout", "timed out", "rate", "resource_exhausted", "connection")
    return any(tok in msg for tok in retryable) or isinstance(exc, (TimeoutError, ConnectionError))


def call_model(
    *,
    stage: str,
    shot_id: str,
    lang: str,
    model: str,
    params: dict[str, Any],
    seed: int | None,
    est_cost_usd: float,
    fn: Callable[[], T],
    max_retries: int = 4,
    base_delay_s: float = 2.0,
) -> T:
    """Execute a model API call with exponential backoff retries and runs.jsonl logging."""
    last_exc: Exception | None = None
    for attempt in range(1, max_retries + 1):
        t0 = time.perf_counter()
        try:
            result = fn()
            latency = time.perf_counter() - t0
            log_run(
                stage=stage,
                shot_id=shot_id,
                lang=lang,
                model=model,
                params={**params, "attempt": attempt},
                seed=seed,
                latency_s=latency,
                est_cost_usd=est_cost_usd,
                status="ok",
                error=None,
            )
            return result
        except Exception as exc:
            latency = time.perf_counter() - t0
            last_exc = exc
            log_run(
                stage=stage,
                shot_id=shot_id,
                lang=lang,
                model=model,
                params={**params, "attempt": attempt},
                seed=seed,
                latency_s=latency,
                est_cost_usd=0.0,
                status="error",
                error=f"{type(exc).__name__}: {exc}",
            )
            if attempt >= max_retries or not _is_retryable(exc):
                raise
            sleep_s = base_delay_s * (2 ** (attempt - 1)) + random.uniform(0.1, 0.8)
            print(f"[retry {attempt}/{max_retries}] {stage}/{shot_id}/{lang} failed ({exc}); sleeping {sleep_s:.1f}s")
            time.sleep(sleep_s)
    assert last_exc is not None
    raise last_exc


def append_failure_note(title: str, details: str) -> None:
    """Append a structured failure note to FAILURES.md if not already recorded with same title."""
    if not FAILURES_MD.exists():
        FAILURES_MD.write_text("# Failure Journal\n\n", encoding="utf-8")
    existing = FAILURES_MD.read_text(encoding="utf-8")
    if f"## {title}" in existing:
        return
    block = f"\n## {title}\n- **Logged:** {utc_now_iso()}\n{details.strip()}\n"
    with FAILURES_MD.open("a", encoding="utf-8") as f:
        f.write(block)


def run_ffmpeg(args: list[str], desc: str = "ffmpeg") -> subprocess.CompletedProcess[str]:
    ffmpeg = get_ffmpeg_exe()
    cmd = [ffmpeg, "-y", *args]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"{desc} failed (exit {proc.returncode}):\n{proc.stderr[-1500:]}")
    return proc


def probe_duration_s(media_path: Path) -> float:
    """Measure audio/video duration in seconds using wave (for WAV) or ffmpeg -i stderr."""
    if media_path.suffix.lower() == ".wav":
        import wave

        with wave.open(str(media_path), "rb") as w:
            frames = w.getnframes()
            rate = w.getframerate()
            if rate > 0:
                return frames / float(rate)

    ffmpeg = get_ffmpeg_exe()
    proc = subprocess.run(
        [ffmpeg, "-i", str(media_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr)
    if not match:
        raise RuntimeError(f"Could not probe duration of {media_path}")
    h, m, s = int(match.group(1)), int(match.group(2)), float(match.group(3))
    return h * 3600 + m * 60 + s
