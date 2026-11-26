# Failure Journal

Every blocker, quota limit, model failure, or language fallback encountered during development is logged here (and appended automatically by `pipeline/smoke_test.py`, `pipeline/narration.py`, `pipeline/keyframes.py`, and `pipeline/shots.py`).

## Environment check (initial setup)
- **Logged:** Initial workspace setup
- **What broke:** System did not have `ffmpeg` or `make` installed on `PATH`, and `.env` credentials were not yet configured.
- **What we fixed:** Added `imageio-ffmpeg` fallback in `pipeline/common.py` (`get_ffmpeg_exe()`) so FFmpeg works automatically inside Python, and added Pillow-based subtitle/end-card PNG overlays in `pipeline/assemble.py` so subtitle rendering does not depend on system `libass`/`libfreetype` builds.
