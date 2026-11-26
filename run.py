"""Cross-platform runner mirroring Makefile targets (handy on Windows without make)."""

from __future__ import annotations

import argparse
import subprocess
import sys


def run_step(args: list[str]) -> None:
    cmd = [sys.executable, "-m", *args]
    print(f"+ {' '.join(cmd)}")
    res = subprocess.run(cmd)
    if res.returncode != 0:
        raise SystemExit(res.returncode)


def main() -> int:
    parser = argparse.ArgumentParser(description="Heritage Short pipeline runner")
    parser.add_argument(
        "target",
        choices=["setup", "smoke", "validate", "script", "radio-cut", "keyframes", "shots", "music", "film", "film-all", "costs"],
    )
    parser.add_argument("--lang", default="am", help="Language code (default: am)")
    args = parser.parse_args()

    if args.target == "setup":
        subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], check=True)
        run_step(["pipeline.validate"])
    elif args.target == "smoke":
        run_step(["pipeline.smoke_test"])
    elif args.target == "validate":
        run_step(["pipeline.validate"])
    elif args.target == "script":
        run_step(["pipeline.script"])
    elif args.target == "radio-cut":
        run_step(["pipeline.validate"])
        run_step(["pipeline.script", "--langs", args.lang])
        run_step(["pipeline.narration", "--lang", args.lang])
        run_step(["pipeline.assemble", "--lang", args.lang, "--radio-cut"])
    elif args.target == "keyframes":
        run_step(["pipeline.keyframes"])
    elif args.target == "shots":
        run_step(["pipeline.shots", "--no-video"])
    elif args.target == "music":
        run_step(["pipeline.music"])
    elif args.target == "film":
        run_step(["pipeline.validate"])
        run_step(["pipeline.script", "--langs", args.lang])
        run_step(["pipeline.narration", "--lang", args.lang])
        run_step(["pipeline.keyframes"])
        run_step(["pipeline.shots", "--no-video"])
        run_step(["pipeline.music"])
        run_step(["pipeline.assemble", "--lang", args.lang])
        run_step(["pipeline.costs"])
    elif args.target == "film-all":
        run_step(["pipeline.validate"])
        run_step(["pipeline.script"])
        run_step(["pipeline.narration", "--all"])
        run_step(["pipeline.keyframes"])
        run_step(["pipeline.shots", "--no-video"])
        run_step(["pipeline.music"])
        run_step(["pipeline.assemble", "--all"])
        run_step(["pipeline.costs"])
    elif args.target == "costs":
        run_step(["pipeline.costs"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
