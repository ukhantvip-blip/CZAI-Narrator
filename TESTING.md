# CZAI Testing & Local Development Guide

This guide explains how to set up the CZAI backend and Flutter app, run automated checks, and manually verify the end-to-end recap flow.

## 1. Prerequisites

Install these tools on your development machine:

- Git
- Python 3.11 (recommended for the pinned WhisperX/pyannote dependencies)
- FFmpeg, including `ffmpeg` and `ffprobe`, available on your system `PATH`
- Flutter SDK (compatible with the Flutter constraints in `app/pubspec.yaml`)
- Android Studio with an Android SDK, or a supported Android device/emulator

The backend's speech recognition and diarization stack can require substantial disk space, memory, and compatible PyTorch/system dependencies. A CUDA-capable GPU is optional; CPU execution may be considerably slower.

## 2. Backend setup

From the repository root:

### Create and activate a virtual environment

**Windows PowerShell**

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Linux / macOS**

```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
```

### Install Python dependencies

With the virtual environment activated and your current directory set to `backend/`:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

This command is documented for local setup only. It is not run as part of the repository implementation or documentation commit.

### Configure environment variables

Copy `backend/.env.example` to `backend/.env` and add your own credentials:

**Windows PowerShell (from repository root)**

```powershell
Copy-Item backend/.env.example backend/.env
```

**Linux / macOS (from repository root)**

```bash
cp backend/.env.example backend/.env
```

Set the following values in `backend/.env`:

| Variable | Required for | Description |
|---|---|---|
| `GEMINI_API_KEY` | Script generation | Your Gemini API key. The script generator requires it when a real recap job is processed. |
| `HF_TOKEN` | WhisperX/pyannote diarization | Hugging Face access token accepted by the diarization model. |
| `GEMINI_MODEL` | Optional | Gemini model override. If omitted, the code uses its configured default. |

Never commit `backend/.env`, paste credentials into source code, or share tokens in logs/issues. The example file contains blank values and is safe to commit.

## 3. Run backend tests

Run from the **repository root**, with the backend virtual environment activated:

```bash
python -m pytest backend/tests -v
```

The tests are designed to mock external AI/TTS operations where applicable. Tests that need local media tooling may skip when FFmpeg is unavailable. The test suite does not prove that external model credentials or production model downloads are configured correctly.

## 4. Run the backend server

From the `backend/` directory, with the virtual environment activated:

```bash
uvicorn main:app --reload
```

Useful local endpoints:

- Health: http://127.0.0.1:8000/health
- Interactive API documentation: http://127.0.0.1:8000/docs

Keep the server running while testing the Flutter app. For an Android emulator, the app's default backend URL is `http://10.0.2.2:8000`. For a physical device, configure a backend URL reachable from that device using the Settings screen (for example, the development computer's LAN address).

## 5. Flutter setup

Open a second terminal at the repository root:

```bash
cd app
flutter pub get
flutter run
```

Select an Android emulator or connected device when prompted. The app's Settings screen lets you change the backend base URL; the current implementation stores that value in memory for the active app session only.

## 6. Run Flutter checks

From the `app/` directory:

```bash
flutter test
flutter analyze
```

Flutter tests use local mocks/fakes for HTTP and model-download behavior. They should not require a live CZAI backend or paid AI API calls. `flutter pub get` resolves the dependencies declared in the project and requires the normal package registry access on the developer's machine.

## 7. Manual end-to-end checklist

Use a short test video with a supported format and an audio track. A full real-backend run may require valid Gemini and Hugging Face credentials and local FFmpeg/model setup.

- [ ] **Pick and upload:** Open CZAI, choose a local video, and start upload. Confirm the app displays progress and receives a job ID.
- [ ] **Analyze and inspect speakers:** Wait for analysis to finish. Confirm the app reaches the voice-mapping screen and displays each detected/script speaker with gender and suggested Nara voice/speed.
- [ ] **Choose voices:** Change one or more speaker voices and speed values. Use Preview where available, then confirm the assignments and start rendering.
- [ ] **Wait for rendering:** Confirm the preview screen polls the job and presents a clear error if the backend reports `error`; otherwise it proceeds when the job reports `done`.
- [ ] **Download and play:** Confirm the rendered MP4 downloads to the device and can be played, paused, and looped in the preview screen.

## 8. Known limitations and fallbacks

1. **Backend Nara TTS fallback:** The backend TTS service currently falls back to Edge TTS when its Nara backend model is absent/unavailable. Edge TTS requires network access at runtime; this is not an offline Nara backend implementation.
2. **Flutter Nara preview fallback:** Until the native Android ONNX MethodChannel plugin is implemented and connected, Flutter's Nara preview returns a generated silent/mock WAV file. It does not synthesize real Nara speech.
3. **Large model assets:** Nara Mini v1 model binaries are approximately 165 MB and are not committed to GitHub. The app service is structured to download missing model files on first use, but the current model URL constants are placeholders and must be replaced with valid published asset URLs before a real download can work. No model binaries are included in this repository.
4. **In-memory job storage:** Backend recap jobs are held in an in-memory dictionary. Restarting the FastAPI server clears job status and any unfinished job state; this is not persistent production storage.
5. **External credentials and model access:** Real analysis/script generation needs the configured Hugging Face and Gemini credentials. Model access, hardware compatibility, and third-party service availability can affect runtime behavior.
6. **Settings persistence:** The Flutter backend base URL is held in memory for the current app session; it is not persisted across app restarts.

## 9. Security and cost reminders

- Keep real credentials only in your local `backend/.env` file.
- Do not commit API keys, access tokens, private videos, or generated user content.
- Real recap processing can access external model services depending on configuration. Use test fixtures/mocks for offline development and avoid submitting sensitive media.
- No packages, model binaries, or paid API calls are executed by this documentation change.
