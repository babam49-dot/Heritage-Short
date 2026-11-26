# Failure Journal

Every blocker, quota limit, model failure, or language fallback encountered during development is logged here (and appended automatically by `pipeline/smoke_test.py`, `pipeline/narration.py`, `pipeline/keyframes.py`, and `pipeline/shots.py`).

## Environment check (initial setup)
- **Logged:** Initial workspace setup
- **What broke:** System did not have `ffmpeg` or `make` installed on `PATH`, and `.env` credentials were not yet configured.
- **What we fixed:** Added `imageio-ffmpeg` fallback in `pipeline/common.py` (`get_ffmpeg_exe()`) so FFmpeg works automatically inside Python, and added Pillow-based subtitle/end-card PNG overlays in `pipeline/assemble.py` so subtitle rendering does not depend on system `libass`/`libfreetype` builds.

## Gemini 3.8 Flash text 503/timeout & google-genai httpx2 stall
- **What broke:** `gemini-3.8-flash` returned HTTP 503 (`UNAVAILABLE` high demand) or read timeouts (>35s), and `google-genai` `httpx2` hung without short request timeouts.
- **What we fixed:** Added `gemini_rest_generate()` in `pipeline/common.py` using `requests` with bounded timeouts and automatic fallback from `gemini-3.8-flash` to `gemini-3.5-flash-lite` and `gemini-2.5-flash`.

## Gemini 3.8 Flash TTS 429 RPM quota & spoken wrapper instructions
- **What broke:**
  1. Bursting 10+ consecutive TTS requests hit `429 RESOURCE_EXHAUSTED` on `gemini-3.8-flash-tts`.
  2. Sending a natural-language prompt wrapper (`"Speak the following Amharic narration line..."`) caused Gemini TTS to speak the English instructions aloud, inflating `shot_07` from 5.67s to 22.98s and exceeding the 90s budget (105.14s total).
  3. Sending `systemInstruction` to `gemini-3.8-flash-lite-tts` failed with HTTP 400 (`Developer instruction is not enabled for this model`).
- **What we fixed:** Added 2.5s request pacing + `gemini-3.8-flash-lite-tts` fallback in `pipeline/narration.py`, and changed `contents` to pass only the target-language transcript text.

## Tigrinya translation mixed-script artifact & TTS finishReason OTHER
- **What broke:**
  1. `gemini-3.5-flash-lite` generated a mixed-script typo (`መ صለሊ`, mixing Arabic `ص` into Ge'ez) in `shot_06.narration.ti`.
  2. `gemini-2.5-flash-preview-tts` returned `finishReason: OTHER` with empty `content` on `shot_05/ti` (`"ክትንስእ ኣይዝክርን እየ። ካብቲ ክፍሊ ክወጽእ ኣይዝክርን እየ።"`).
- **What we fixed:** Replaced the mixed-script word in `storyboard.json` with Ge'ez (`ኮሪደር፣ መደያይቦ፣ ደገ`), added `gemini-2.5-pro-preview-tts` to the fallback list, and logged the language-specific TTS failure cleanly.

## Gemini 3.8 TTS free-tier daily cap (10 RPD)

- **What broke:** Both `gemini-3.8-flash-tts` and `gemini-3.8-flash-lite-tts` enforce a strict **10 requests per day (`generate_content_free_tier_requests`, limit: 10)** cap on Free Tier, causing `shot_09` and `shot_10` to fail with `HTTP 429` (`Please retry in 10h34m...`). In addition, `gemini-3.1-flash-tts-preview` and `gemini-2.5-flash-preview-tts` reject the 3.8 voice name `Veda` (`HTTP 400`).
- **What we fixed:**
  1. Updated `_is_retryable()` in `pipeline/common.py` to fail fast on daily (`per day limit exceeded` / `retry in \d+h`) 429s instead of sleeping across retry loops.
  2. Extended `pipeline/narration.py` fallback chain to `gemini-3.1-flash-tts-preview` and `gemini-2.5-flash-preview-tts` using the supported voice `charon`, with automatic s16le-PCM-to-WAV conversion via FFmpeg.



## Gemini text model fallback from gemini-3.8-flash
- **Logged:** 2026-11-26T20:58:28+00:00
- **What broke:** `gemini-3.8-flash` failed or timed out (`HTTPSConnectionPool(host='generativelanguage.googleapis.com', port=443): Read timed out. (read timeout=20)`).
- **Workaround:** Falling back to next free-tier Gemini Flash model.

## Translation fallback from gemini-3.8-flash (am)
- **Logged:** 2026-11-26T20:59:21+00:00
- **What broke:** `gemini-3.8-flash` failed during translation (`HTTP 503 (gemini-3.8-flash): {
  "error": {
    "code": 503,
    "message": "This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.",
    "status": "UNAVAILABLE"
  }
}
`).
- **Workaround:** Switched to next Gemini Flash model in fallback list.

## Translation fallback from gemini-3.8-flash (ti)
- **Logged:** 2026-11-26T21:01:02+00:00
- **What broke:** `gemini-3.8-flash` failed during translation (`HTTPSConnectionPool(host='generativelanguage.googleapis.com', port=443): Read timed out. (read timeout=35)`).
- **Workaround:** Switched to next Gemini Flash model in fallback list.

## Translation fallback from gemini-3.8-flash (om)
- **Logged:** 2026-11-26T21:02:11+00:00
- **What broke:** `gemini-3.8-flash` failed during translation (`HTTPSConnectionPool(host='generativelanguage.googleapis.com', port=443): Read timed out. (read timeout=35)`).
- **Workaround:** Switched to next Gemini Flash model in fallback list.

## TTS language check: am (Amharic)
- **Logged:** 2026-11-26T21:02:48+00:00
- **Result:** Supported on `gemini-3.8-flash-tts` (15.03s for test line).
- **Quality note:** Pronunciation and prosody marked `needs native review`.

## TTS fallback from gemini-3.8-flash-tts (shot_10/am)
- **Logged:** 2026-11-26T21:09:57+00:00
- **What broke:** `gemini-3.8-flash-tts` hit error (`HTTP 429 (gemini-3.8-flash-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/ge`).
- **Workaround:** Switched to fallback TTS model `gemini-3.8-flash-lite-tts`.

## TTS fallback from gemini-3.8-flash-tts (tts_probe/am)
- **Logged:** 2026-11-26T21:13:31+00:00
- **What broke:** `gemini-3.8-flash-tts` hit error (`HTTP 429 (gemini-3.8-flash-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/ge`).
- **Workaround:** Switched to fallback TTS model `gemini-3.8-flash-lite-tts`.

## TTS fallback from gemini-3.8-flash-tts (shot_02/am)
- **Logged:** 2026-11-26T21:14:08+00:00
- **What broke:** `gemini-3.8-flash-tts` hit error (`HTTP 429 (gemini-3.8-flash-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/ge`).
- **Workaround:** Switched to fallback TTS model `gemini-3.8-flash-lite-tts`.

## TTS fallback from gemini-3.8-flash-tts (shot_03/am)
- **Logged:** 2026-11-26T21:14:36+00:00
- **What broke:** `gemini-3.8-flash-tts` hit error (`HTTP 429 (gemini-3.8-flash-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/ge`).
- **Workaround:** Switched to fallback TTS model `gemini-3.8-flash-lite-tts`.

## TTS fallback from gemini-3.8-flash-tts (shot_05/am)
- **Logged:** 2026-11-26T21:15:29+00:00
- **What broke:** `gemini-3.8-flash-tts` hit error (`HTTP 429 (gemini-3.8-flash-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/ge`).
- **Workaround:** Switched to fallback TTS model `gemini-3.8-flash-lite-tts`.

## TTS fallback from gemini-3.8-flash-tts (shot_06/am)
- **Logged:** 2026-11-26T21:16:15+00:00
- **What broke:** `gemini-3.8-flash-tts` hit error (`HTTP 429 (gemini-3.8-flash-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/ge`).
- **Workaround:** Switched to fallback TTS model `gemini-3.8-flash-lite-tts`.

## TTS fallback from gemini-3.8-flash-tts (shot_07/am)
- **Logged:** 2026-11-26T21:16:43+00:00
- **What broke:** `gemini-3.8-flash-tts` hit error (`HTTP 429 (gemini-3.8-flash-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/ge`).
- **Workaround:** Switched to fallback TTS model `gemini-3.8-flash-lite-tts`.

## TTS fallback from gemini-3.8-flash-tts (shot_08/am)
- **Logged:** 2026-11-26T21:17:25+00:00
- **What broke:** `gemini-3.8-flash-tts` hit error (`HTTP 429 (gemini-3.8-flash-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/ge`).
- **Workaround:** Switched to fallback TTS model `gemini-3.8-flash-lite-tts`.

## TTS fallback from gemini-3.8-flash-lite-tts (shot_08/am)
- **Logged:** 2026-11-26T21:17:45+00:00
- **What broke:** `gemini-3.8-flash-lite-tts` hit error (`HTTP 429 (gemini-3.8-flash-lite-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/ge`).
- **Workaround:** Switched to fallback TTS model `gemini-3.8-flash-lite-tts`.

## TTS fallback from gemini-3.8-flash-tts (shot_09/am)
- **Logged:** 2026-11-26T21:19:18+00:00
- **What broke:** `gemini-3.8-flash-tts` hit error (`HTTP 429 (gemini-3.8-flash-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/ge`).
- **Workaround:** Switched to next available Gemini TTS model.

## TTS fallback from gemini-3.8-flash-lite-tts (shot_09/am)
- **Logged:** 2026-11-26T21:20:05+00:00
- **What broke:** `gemini-3.8-flash-lite-tts` hit error (`HTTP 429 (gemini-3.8-flash-lite-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/ge`).
- **Workaround:** Switched to next available Gemini TTS model.

## TTS fallback from gemini-3.1-flash-tts-preview (shot_09/am)
- **Logged:** 2026-11-26T21:20:07+00:00
- **What broke:** `gemini-3.1-flash-tts-preview` hit error (`HTTP 400 (gemini-3.1-flash-tts-preview): {
  "error": {
    "code": 400,
    "message": "No matching speaker voice found for name: Veda and language:",
    "status": "INVALID_ARGUMENT"
  }
}
`).
- **Workaround:** Switched to next available Gemini TTS model.

## TTS fallback from gemini-2.5-flash-preview-tts (shot_09/am)
- **Logged:** 2026-11-26T21:21:20+00:00
- **What broke:** `gemini-2.5-flash-preview-tts` hit error (`'content'`).
- **Workaround:** Switched to next available Gemini TTS model.

## TTS fallback from gemini-3.8-flash-lite-tts (shot_10/am)
- **Logged:** 2026-11-26T21:27:19+00:00
- **What broke:** `gemini-3.8-flash-lite-tts` hit error (`HTTP 429 (gemini-3.8-flash-lite-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 10, model: gemini-3.8-flash-lite-tts, description: Generate content requests per day limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\nPlease retry in 10h32m39.374137356s.",
    "status": "RESOURCE_EXHAUSTED",
    "details": [
      {
        "@type": "type.googleapis.com/google.rpc.Help",
        "links": [
          {
            "description": "Learn more about Gemini API quotas",
            "url": "https://aistudio.google.com/docs/rate-limits"
          }
        ]
   `).
- **Workaround:** Switched to next available Gemini TTS model.

## Smoke test failure: Gemini TTS
- **Logged:** 2026-11-26T21:37:03+00:00
- **What broke:** HTTP 429 (gemini-3.8-flash-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 10, model: gemini-3.8-flash-tts, description: Generate content requests per day limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\nPlease retry in 10h22m55.13689428s.",
    "status": "RESOURCE_EXHAUSTED",
    "details": [
      {
        "@type": "type.googleapis.com/google.rpc.Help",
        "links": [
          {
            "description": "Learn more about Gemini API quotas",
            "url": "https://aistudio.google.com/docs/rate-limits"
          }
        ]
      },

- **Next step:** Check model ID and API credentials in `.env`.

## TTS fallback from gemini-3.8-flash-tts (tts_probe/so)
- **Logged:** 2026-11-26T22:06:07+00:00
- **What broke:** `gemini-3.8-flash-tts` hit error (`HTTP 429 (gemini-3.8-flash-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 10, model: gemini-3.8-flash-tts, description: Generate content requests per day limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\nPlease retry in 9h53m51.639907217s.",
    "status": "RESOURCE_EXHAUSTED",
    "details": [
      {
        "@type": "type.googleapis.com/google.rpc.Help",
        "links": [
          {
            "description": "Learn more about Gemini API quotas",
            "url": "https://aistudio.google.com/docs/rate-limits"
          }
        ]
      },
`).
- **Workaround:** Switched to next available Gemini TTS model.

## TTS fallback from gemini-3.8-flash-lite-tts (tts_probe/so)
- **Logged:** 2026-11-26T22:06:09+00:00
- **What broke:** `gemini-3.8-flash-lite-tts` hit error (`HTTP 429 (gemini-3.8-flash-lite-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 10, model: gemini-3.8-flash-lite-tts, description: Generate content requests per day limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\nPlease retry in 9h53m49.703590181s.",
    "status": "RESOURCE_EXHAUSTED",
    "details": [
      {
        "@type": "type.googleapis.com/google.rpc.Help",
        "links": [
          {
            "description": "Learn more about Gemini API quotas",
            "url": "https://aistudio.google.com/docs/rate-limits"
          }
        ]
    `).
- **Workaround:** Switched to next available Gemini TTS model.

## TTS language check: so (Somali)
- **Logged:** 2026-11-26T22:06:28+00:00
- **Result:** Supported on `gemini-3.8-flash-tts` (7.92s for test line).
- **Quality note:** Pronunciation and prosody marked `needs native review`.

## TTS language check: aa (Afar)
- **Logged:** 2026-11-26T22:06:44+00:00
- **Result:** Supported on `gemini-3.8-flash-tts` (6.88s for test line).
- **Quality note:** Pronunciation and prosody marked `needs native review`.

## TTS language check: sid (Sidaamu Afoo)
- **Logged:** 2026-11-26T22:07:00+00:00
- **Result:** Supported on `gemini-3.8-flash-tts` (5.68s for test line).
- **Quality note:** Pronunciation and prosody marked `needs native review`.

## TTS language check: wal (Wolaytta)
- **Logged:** 2026-11-26T22:07:13+00:00
- **Result:** Supported on `gemini-3.8-flash-tts` (7.12s for test line).
- **Quality note:** Pronunciation and prosody marked `needs native review`.

## TTS fallback from gemini-3.8-flash-tts (tts_probe/ti)
- **Logged:** 2026-11-26T22:07:17+00:00
- **What broke:** `gemini-3.8-flash-tts` hit error (`HTTP 429 (gemini-3.8-flash-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 10, model: gemini-3.8-flash-tts, description: Generate content requests per day limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\nPlease retry in 9h52m40.947478718s.",
    "status": "RESOURCE_EXHAUSTED",
    "details": [
      {
        "@type": "type.googleapis.com/google.rpc.Help",
        "links": [
          {
            "description": "Learn more about Gemini API quotas",
            "url": "https://aistudio.google.com/docs/rate-limits"
          }
        ]
      },
`).
- **Workaround:** Switched to next available Gemini TTS model.

## TTS fallback from gemini-3.8-flash-lite-tts (tts_probe/ti)
- **Logged:** 2026-11-26T22:07:19+00:00
- **What broke:** `gemini-3.8-flash-lite-tts` hit error (`HTTP 429 (gemini-3.8-flash-lite-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 10, model: gemini-3.8-flash-lite-tts, description: Generate content requests per day limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\nPlease retry in 9h52m39.59214621s.",
    "status": "RESOURCE_EXHAUSTED",
    "details": [
      {
        "@type": "type.googleapis.com/google.rpc.Help",
        "links": [
          {
            "description": "Learn more about Gemini API quotas",
            "url": "https://aistudio.google.com/docs/rate-limits"
          }
        ]
     `).
- **Workaround:** Switched to next available Gemini TTS model.

## TTS language check: ti (Tigrinya)
- **Logged:** 2026-11-26T22:07:33+00:00
- **Result:** Supported on `gemini-3.8-flash-tts` (6.88s for test line).
- **Quality note:** Pronunciation and prosody marked `needs native review`.

## TTS fallback from gemini-3.1-flash-tts-preview (shot_04/ti)
- **Logged:** 2026-11-26T22:08:19+00:00
- **What broke:** `gemini-3.1-flash-tts-preview` hit error (`HTTP 429 (gemini-3.1-flash-tts-preview): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 10, model: gemini-3.1-flash-tts, description: Generate content requests per day limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\nPlease retry in 9h51m39.047359399s.",
    "status": "RESOURCE_EXHAUSTED",
    "details": [
      {
        "@type": "type.googleapis.com/google.rpc.Help",
        "links": [
          {
            "description": "Learn more about Gemini API quotas",
            "url": "https://aistudio.google.com/docs/rate-limits"
          }
        ]
      },
`).
- **Workaround:** Switched to next available Gemini TTS model.

## TTS fallback from gemini-2.5-flash-preview-tts (shot_05/ti)
- **Logged:** 2026-11-26T22:10:20+00:00
- **What broke:** `gemini-2.5-flash-preview-tts` hit error (`Gemini TTS returned no content: {'candidates': [{'finishReason': 'OTHER', 'index': 0}], 'usageMetadata': {'promptTokenCount': 27, 'totalTokenCount': 27, 'promptTokensDetails': [{'modality': 'TEXT', 'tokenCount': 27}], 'serviceTier': 'standard'}, 'modelVersion': 'gemini-2.5-flash-pr`).
- **Workaround:** Switched to next available Gemini TTS model.

## TTS fallback from gemini-3.8-flash-tts (tts_probe/om)
- **Logged:** 2026-11-26T22:10:24+00:00
- **What broke:** `gemini-3.8-flash-tts` hit error (`HTTP 429 (gemini-3.8-flash-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 10, model: gemini-3.8-flash-tts, description: Generate content requests per day limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\nPlease retry in 9h49m34.310437341s.",
    "status": "RESOURCE_EXHAUSTED",
    "details": [
      {
        "@type": "type.googleapis.com/google.rpc.Help",
        "links": [
          {
            "description": "Learn more about Gemini API quotas",
            "url": "https://aistudio.google.com/docs/rate-limits"
          }
        ]
      },
`).
- **Workaround:** Switched to next available Gemini TTS model.

## TTS fallback from gemini-3.8-flash-lite-tts (tts_probe/om)
- **Logged:** 2026-11-26T22:10:25+00:00
- **What broke:** `gemini-3.8-flash-lite-tts` hit error (`HTTP 429 (gemini-3.8-flash-lite-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 10, model: gemini-3.8-flash-lite-tts, description: Generate content requests per day limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\nPlease retry in 9h49m32.808338347s.",
    "status": "RESOURCE_EXHAUSTED",
    "details": [
      {
        "@type": "type.googleapis.com/google.rpc.Help",
        "links": [
          {
            "description": "Learn more about Gemini API quotas",
            "url": "https://aistudio.google.com/docs/rate-limits"
          }
        ]
    `).
- **Workaround:** Switched to next available Gemini TTS model.

## TTS fallback from gemini-3.1-flash-tts-preview (tts_probe/om)
- **Logged:** 2026-11-26T22:10:26+00:00
- **What broke:** `gemini-3.1-flash-tts-preview` hit error (`HTTP 429 (gemini-3.1-flash-tts-preview): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 10, model: gemini-3.1-flash-tts, description: Generate content requests per day limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\nPlease retry in 9h49m31.775654636s.",
    "status": "RESOURCE_EXHAUSTED",
    "details": [
      {
        "@type": "type.googleapis.com/google.rpc.Help",
        "links": [
          {
            "description": "Learn more about Gemini API quotas",
            "url": "https://aistudio.google.com/docs/rate-limits"
          }
        ]
      },
`).
- **Workaround:** Switched to next available Gemini TTS model.

## TTS fallback from gemini-3.8-flash-tts (shot_05/ti)
- **Logged:** 2026-11-26T22:10:58+00:00
- **What broke:** `gemini-3.8-flash-tts` hit error (`HTTP 429 (gemini-3.8-flash-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 10, model: gemini-3.8-flash-tts, description: Generate content requests per day limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\nPlease retry in 9h48m59.906472731s.",
    "status": "RESOURCE_EXHAUSTED",
    "details": [
      {
        "@type": "type.googleapis.com/google.rpc.Help",
        "links": [
          {
            "description": "Learn more about Gemini API quotas",
            "url": "https://aistudio.google.com/docs/rate-limits"
          }
        ]
      },
`).
- **Workaround:** Switched to next available Gemini TTS model.

## TTS fallback from gemini-3.8-flash-lite-tts (shot_05/ti)
- **Logged:** 2026-11-26T22:11:01+00:00
- **What broke:** `gemini-3.8-flash-lite-tts` hit error (`HTTP 429 (gemini-3.8-flash-lite-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 10, model: gemini-3.8-flash-lite-tts, description: Generate content requests per day limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\nPlease retry in 9h48m57.69588034s.",
    "status": "RESOURCE_EXHAUSTED",
    "details": [
      {
        "@type": "type.googleapis.com/google.rpc.Help",
        "links": [
          {
            "description": "Learn more about Gemini API quotas",
            "url": "https://aistudio.google.com/docs/rate-limits"
          }
        ]
     `).
- **Workaround:** Switched to next available Gemini TTS model.

## TTS fallback from gemini-3.1-flash-tts-preview (shot_05/ti)
- **Logged:** 2026-11-26T22:11:02+00:00
- **What broke:** `gemini-3.1-flash-tts-preview` hit error (`HTTP 429 (gemini-3.1-flash-tts-preview): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 10, model: gemini-3.1-flash-tts, description: Generate content requests per day limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\nPlease retry in 9h48m55.890343056s.",
    "status": "RESOURCE_EXHAUSTED",
    "details": [
      {
        "@type": "type.googleapis.com/google.rpc.Help",
        "links": [
          {
            "description": "Learn more about Gemini API quotas",
            "url": "https://aistudio.google.com/docs/rate-limits"
          }
        ]
      },
`).
- **Workaround:** Switched to next available Gemini TTS model.

## TTS fallback from gemini-2.5-pro-preview-tts (shot_05/ti)
- **Logged:** 2026-11-26T22:11:19+00:00
- **What broke:** `gemini-2.5-pro-preview-tts` hit error (`HTTP 429 (gemini-2.5-pro-preview-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 0, model: gemini-2.5-pro-tts, description: Generate content requests per day limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 0, model: gemini-2.5-pro-tts, description: Generate content requests per minute limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free`).
- **Workaround:** Switched to next available Gemini TTS model.

## TTS language check: om (Afaan Oromo)
- **Logged:** 2026-11-26T22:11:36+00:00
- **Result:** Supported on `gemini-3.8-flash-tts` (5.73s for test line).
- **Quality note:** Pronunciation and prosody marked `needs native review`.

## TTS fallback from gemini-2.5-flash-preview-tts (shot_01/om)
- **Logged:** 2026-11-26T22:11:39+00:00
- **What broke:** `gemini-2.5-flash-preview-tts` hit error (`HTTP 429 (gemini-2.5-flash-preview-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 10, model: gemini-2.5-flash-tts, description: Generate content requests per day limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\nPlease retry in 9h48m19.56857597s.",
    "status": "RESOURCE_EXHAUSTED",
    "details": [
      {
        "@type": "type.googleapis.com/google.rpc.Help",
        "links": [
          {
            "description": "Learn more about Gemini API quotas",
            "url": "https://aistudio.google.com/docs/rate-limits"
          }
        ]
      },
 `).
- **Workaround:** Switched to next available Gemini TTS model.

## TTS fallback from gemini-2.5-pro-preview-tts (shot_01/om)
- **Logged:** 2026-11-26T22:11:40+00:00
- **What broke:** `gemini-2.5-pro-preview-tts` hit error (`HTTP 429 (gemini-2.5-pro-preview-tts): {
  "error": {
    "code": 429,
    "message": "You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 0, model: gemini-2.5-pro-tts, description: Generate content requests per day limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 0, model: gemini-2.5-pro-tts, description: Generate content requests per minute limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free`).
- **Workaround:** Switched to next available Gemini TTS model.
