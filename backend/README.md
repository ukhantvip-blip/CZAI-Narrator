# CZAI Backend

FastAPI backend for the CZAI MVP.

## Requirements

- Python 3.11 (recommended)
- Git
- FFmpeg installed and available on `PATH` for media processing

## Create a virtual environment

Run these commands from the repository's `backend/` directory.

### Windows (PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Linux / macOS

```bash
python3.11 -m venv .venv
source .venv/bin/activate
```

## Install backend dependencies

With the virtual environment activated:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Configure environment variables

Copy `.env.example` to `.env` inside `backend/` and add your own credentials:

- `GEMINI_API_KEY`
- `HF_TOKEN`

Never commit the real `.env` file or expose API keys.

## Run the API

From the `backend/` directory, with the virtual environment activated:

```bash
uvicorn main:app --reload
```

Health check: http://127.0.0.1:8000/health

Interactive API docs: http://127.0.0.1:8000/docs

## Notes

WhisperX and pyannote.audio require compatible PyTorch, audio, and system-level dependencies. Review their platform-specific installation guidance before setting up production or GPU environments.
