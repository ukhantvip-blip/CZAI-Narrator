# CZAI Narrator

CZAI is a Myanmar-focused AI movie recap application. It is designed to take a user's video, analyze its speech and scenes, generate a Burmese recap script, assign voices per character, and render a vertical recap video for preview.

## Project overview

- **Flutter Android app:** video selection, upload/progress, per-speaker voice selection, and rendered-video preview.
- **Python FastAPI backend:** recap job API and orchestration of analysis, script generation, TTS, and rendering.
- **Speech recognition and speaker diarization:** WhisperX with pyannote.
- **Recap script generation:** Gemini API.
- **Voice generation:** Nara Mini v1 is the target Burmese TTS engine. Current backend and Flutter fallbacks are documented in [TESTING.md](TESTING.md).
- **Video processing:** FFmpeg and PySceneDetect.

## Architecture

```text
Flutter Android App
  1. Pick video
  2. Upload video ───────────────────────┐
  3. Poll until speakers are ready       │
  4. Select voice + speed per speaker    │
  5. Submit voice map                    │
  6. Poll, download, and preview MP4     │
                                        ▼
                              FastAPI Backend
                         POST /api/recap
                                        │
                         Video analysis pipeline
                         ├─ FFmpeg audio extraction
                         ├─ Scene detection
                         └─ WhisperX + pyannote
                                        │
                              Gemini recap script
                                        │
                           VoiceMapper suggestions
                                        │
                           awaiting_voices status
                                        │
                   GET /api/recap/{job_id}/speakers
                                        │
                   POST /api/recap/{job_id}/voices
                                        │
                              TTS generation
                                        │
                              FFmpeg renderer
                                        │
                           GET /api/recap/{job_id}
                                        │
                              Rendered MP4
```

### Main components

| Location | Responsibility |
|---|---|
| `backend/routers/recap.py` | Upload, job status, speaker list, voice submission, and background render endpoints |
| `backend/services/video_pipeline.py` | Audio extraction, scene detection, transcription, and diarization |
| `backend/services/pipeline.py` | Coordinates video analysis |
| `backend/services/script_generator.py` | Generates and validates the recap script |
| `backend/services/voice_mapper.py` | Suggests a Nara voice and speed for each character |
| `backend/services/tts_service.py` | Generates speech using the configured TTS path/fallback |
| `backend/services/renderer.py` | Renders the vertical recap MP4 |
| `app/lib/screens/` | Flutter home, voice mapping, preview, and settings screens |
| `app/lib/services/` | Backend API client, app settings, and Nara service bridge |

## Quick start

1. Install Python 3.11, FFmpeg, Flutter, and the Android development tools.
2. Set up the backend virtual environment and dependencies from `backend/`.
3. Copy `backend/.env.example` to `backend/.env` and configure the required credentials.
4. Start the backend with `uvicorn main:app --reload` from `backend/`.
5. In a second terminal, run `cd app && flutter pub get && flutter run`.
6. Run backend and Flutter automated checks before manual testing.

**Detailed commands, platform-specific setup, test instructions, manual E2E checklist, and known limitations:** see [TESTING.md](TESTING.md).

## Environment variables

The backend reads environment variables from the process environment. For local development, use the template at [backend/.env.example](backend/.env.example):

| Variable | Purpose |
|---|---|
| `GEMINI_API_KEY` | Required when generating the recap script with Gemini |
| `HF_TOKEN` | Required for WhisperX/pyannote speaker diarization |
| `GEMINI_MODEL` | Optional Gemini model override; code default applies when omitted |

Do not commit your real `backend/.env` file or expose API credentials.

## Current MVP scope and limitations

CZAI is an MVP. In particular, the backend job store is in-memory, the Flutter settings URL is session-only, and the native ONNX TTS integration is not yet complete. Backend Edge TTS and Flutter mock-WAV fallback behavior, plus the model download URL limitation, are described in detail in [TESTING.md](TESTING.md).
