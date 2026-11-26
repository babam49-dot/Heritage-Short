"""Stage 3: Generate character/style reference sheet and shot keyframes via Cloudflare Workers AI FLUX."""

from __future__ import annotations

import argparse
import base64
import io
import os
import shutil
from pathlib import Path
from typing import Any

import requests
from PIL import Image

from pipeline.common import (
    OUTPUTS_DIR,
    append_failure_note,
    cache_output_path,
    call_model,
    check_prompt_safety,
    compute_input_hash,
    ensure_dir,
    find_cached_output,
)
from pipeline.validate import validate_storyboard


def _cf_generate_image(
    *,
    prompt: str,
    seed: int,
    width: int,
    height: int,
    shot_id: str,
    stage: str,
    model_id: str,
    ref_image_paths: list[Path] | None = None,
) -> bytes:
    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    if not account_id or not token:
        raise RuntimeError("CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN are required.")

    headers = {"Authorization": f"Bearer {token}"}

    def _extract_image_bytes(resp: requests.Response) -> bytes:
        ctype = resp.headers.get("content-type", "")
        if "application/json" in ctype:
            payload = resp.json()
            if not payload.get("success", True):
                raise RuntimeError(f"Cloudflare API error: {payload}")
            result = payload.get("result", payload)
            b64 = result.get("image") or result.get("data")
            if not b64:
                raise RuntimeError(f"Unexpected Cloudflare JSON response keys: {list(result.keys())}")
            return base64.b64decode(b64)
        return resp.content

    def _run_once(cur_model: str, cur_seed: int, use_refs: list[Path] | None) -> bytes:
        url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{cur_model}"

        def _call() -> bytes:
            if "flux-2" in cur_model:
                multipart_fields: list[tuple[str, tuple[str | None, Any, str] | tuple[None, str]]] = [
                    ("prompt", (None, prompt)),
                    ("width", (None, str(width))),
                    ("height", (None, str(height))),
                    ("seed", (None, str(cur_seed))),
                ]
                opened = []
                try:
                    if use_refs:
                        for idx, rpath in enumerate(use_refs[:4]):
                            fobj = rpath.open("rb")
                            opened.append(fobj)
                            field = "input_image_0" if idx == 0 else f"input_image_{idx}"
                            multipart_fields.append((field, (rpath.name, fobj, "image/png")))
                    resp = requests.post(url, headers=headers, files=multipart_fields, timeout=120)
                finally:
                    for fobj in opened:
                        fobj.close()

                if resp.status_code == 400 and use_refs and "3030" not in resp.text:
                    append_failure_note(
                        f"Cloudflare {cur_model} reference image input rejected",
                        f"- **What broke:** HTTP 400 when sending `input_image_0` on `{cur_model}` (`{resp.text[:300]}`).\n"
                        "- **Workaround:** Retried using text-conditioned character description + shared `style_block` + fixed seed.",
                    )
                    text_only_fields = [f for f in multipart_fields if not f[0].startswith("input_image")]
                    resp = requests.post(url, headers=headers, files=text_only_fields, timeout=120)
            else:
                resp = requests.post(
                    url,
                    headers={**headers, "Content-Type": "application/json"},
                    json={"prompt": prompt, "num_steps": 4, "seed": cur_seed, "width": width, "height": height},
                    timeout=120,
                )
            if not resp.ok:
                raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:400]}")
            return _extract_image_bytes(resp)

        return call_model(
            stage=stage,
            shot_id=shot_id,
            lang="shared",
            model=cur_model,
            params={"width": width, "height": height, "refs": len(use_refs or [])},
            seed=cur_seed,
            est_cost_usd=0.0,
            fn=_call,
        )

    raw_bytes: bytes | None = None
    attempts: list[tuple[str, int, list[Path] | None]] = [
        (model_id, seed, ref_image_paths),
        (model_id, seed + 17, ref_image_paths),
        (model_id, seed + 53, None),
        ("@cf/black-forest-labs/flux-1-schnell", seed, None),
    ]
    last_exc: Exception | None = None
    for cur_model, cur_seed, use_refs in attempts:
        try:
            raw_bytes = _run_once(cur_model, cur_seed, use_refs)
            break
        except Exception as exc:
            last_exc = exc
            if "3030" in str(exc) or "flagged" in str(exc).lower() or "400" in str(exc):
                append_failure_note(
                    f"Cloudflare FLUX output flag on {shot_id}",
                    f"- **What broke:** `{cur_model}` (seed={cur_seed}) returned `{str(exc)[:220]}`.\n"
                    "- **Workaround:** Retried with shifted seed / text-only conditioning / `flux-1-schnell` fallback.",
                )
                continue
            raise
    if raw_bytes is None:
        assert last_exc is not None
        raise last_exc

    img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def generate_references(sb: dict[str, Any], model_id: str) -> dict[str, Path]:
    style = sb["style_block"]
    ref_dir = ensure_dir(OUTPUTS_DIR / "references")
    ref_map: dict[str, Path] = {}

    for ref in sb["character_sheet"]["reference_prompts"]:
        rid = ref["id"]
        full_prompt = f"{ref['prompt']}. {style}"
        check_prompt_safety(full_prompt, context=f"reference.{rid}")
        h = compute_input_hash({"prompt": full_prompt, "seed": ref["seed"], "model": model_id, "w": 1024, "h": 1024})
        cached = find_cached_output("references", rid, "shared", h)
        if cached is None:
            print(f"[keyframes] Generating reference sheet '{rid}' (seed={ref['seed']})...")
            png_bytes = _cf_generate_image(
                prompt=full_prompt,
                seed=int(ref["seed"]),
                width=1024,
                height=1024,
                shot_id=rid,
                stage="references",
                model_id=model_id,
            )
            cached = cache_output_path("references", rid, "shared", h, ".png")
            cached.write_bytes(png_bytes)
        else:
            print(f"[keyframes] Reference '{rid}': cached ({cached.name})")

        alias = ref_dir / f"{rid}.png"
        shutil.copy2(cached, alias)
        ref_map[rid] = cached
    return ref_map


def generate_keyframes(
    sb: dict[str, Any],
    model_id: str,
    ref_map: dict[str, Path],
    only_shot: str | None = None,
) -> dict[str, Path]:
    style = sb["style_block"]
    protagonist = sb["character_sheet"]["protagonist_description"]
    approved = set(sb["character_sheet"].get("approved_reference_ids", []))
    kf_dir = ensure_dir(OUTPUTS_DIR / "keyframes")
    out_map: dict[str, Path] = {}

    for shot in sb["shots"]:
        sid = shot["id"]
        if only_shot and sid != only_shot:
            continue
        if shot.get("visual_mode", "keyframe_and_video") != "keyframe_and_video":
            continue

        ref_ids = shot.get("reference_ids", [])
        use_refs = [ref_map[r] for r in ref_ids if r in ref_map and (not approved or r in approved or r.startswith("ref_"))]
        includes_protagonist = any("protagonist" in r for r in ref_ids)
        parts = [shot["image_prompt"]]
        if includes_protagonist:
            parts.append(f"Main character consistency: {protagonist}")
        parts.append(style)
        full_prompt = ". ".join(p.strip().rstrip(".") for p in parts if p.strip())
        check_prompt_safety(full_prompt, context=f"{sid}.full_prompt")

        # 1024x1024 square center-safe composition crops cleanly to both 9:16 and 16:9
        payload = {
            "prompt": full_prompt,
            "seed": int(shot["seed"]),
            "model": model_id,
            "w": 1024,
            "h": 1024,
            "refs": [p.name for p in use_refs],
        }
        h = compute_input_hash(payload)
        cached = find_cached_output("keyframes", sid, "shared", h)
        if cached is None:
            print(f"[keyframes] Generating {sid} (seed={shot['seed']})...")
            png_bytes = _cf_generate_image(
                prompt=full_prompt,
                seed=int(shot["seed"]),
                width=1024,
                height=1024,
                shot_id=sid,
                stage="keyframes",
                model_id=model_id,
                ref_image_paths=use_refs,
            )
            cached = cache_output_path("keyframes", sid, "shared", h, ".png")
            cached.write_bytes(png_bytes)
        else:
            print(f"[keyframes] {sid}: cached ({cached.name})")

        alias = kf_dir / f"{sid}.png"
        shutil.copy2(cached, alias)
        out_map[sid] = cached
    return out_map


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate reference sheet and shot keyframes.")
    parser.add_argument("--refs-only", action="store_true", help="Only generate character/style reference options")
    parser.add_argument("--shot", help="Only generate/regenerate one shot id (e.g. shot_05)")
    args = parser.parse_args()

    sb = validate_storyboard()
    model_id = os.getenv("CLOUDFLARE_FLUX_MODEL", "@cf/black-forest-labs/flux-2-klein-4b")

    ref_map = generate_references(sb, model_id)
    if args.refs_only:
        print("[keyframes] Reference sheet candidates ready in outputs/references/. Pick approved IDs in storyboard.json.")
        return 0

    generate_keyframes(sb, model_id, ref_map, only_shot=args.shot)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
