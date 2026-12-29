"""Recap job submission and status endpoints."""

from __future__ import annotations

import shutil
import tempfile
import threading
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile

from ..services.pipeline import run_video_analysis
from ..services.renderer import render_recap
from ..services.script_generator import generate_script
from ..services.tts_service import synthesize_script
from ..services.voice_mapper import VoiceMapper

router = APIRouter()
JOBS: dict[str, dict] = {}
_JOBS_LOCK = threading.Lock()

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_UPLOAD_ROOT = _BACKEND_DIR / "temp"
_OUTPUT_ROOT = _BACKEND_DIR / "outputs"


def _set_job(job_id: str, **updates) -> None:
    with _JOBS_LOCK:
        if job_id in JOBS:
            JOBS[job_id].update(updates)


def _process_recap(job_id: str, video_path: str, job_temp_dir: str) -> None:
    """Run the full recap pipeline and persist the final result."""
    _set_job(job_id, status="processing")
    try:
        analysis = run_video_analysis(video_path)
        script = generate_script(analysis["transcript"], analysis["scenes"])
        mapped_script = VoiceMapper().map_script(script)
        tts_result = synthesize_script(mapped_script, job_temp_dir)

        output_path = _OUTPUT_ROOT / f"{job_id}.mp4"
        # TTS timings describe narration lines, not detected video scenes.
        # Keep each detected scene's source duration until a scene-to-line
        # alignment model is introduced; the renderer trims/pads audio cleanly.
        render_recap(
            video_path=video_path,
            scene_list=analysis["scenes"],
            audio_path=tts_result["audio_path"],
            output_path=str(output_path),
        )
        _set_job(
            job_id,
            status="done",
            result_url=f"/outputs/{job_id}.mp4",
            error=None,
        )
    except Exception as exc:
        _set_job(job_id, status="error", result_url=None, error=str(exc))
    finally:
        shutil.rmtree(job_temp_dir, ignore_errors=True)


@router.post("/api/recap")
async def create_recap(
    background_tasks: BackgroundTasks,
    video: UploadFile = File(...),
):
    """Accept a video upload and queue recap generation."""
    job_id = str(uuid.uuid4())
    _UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    job_temp_dir = tempfile.mkdtemp(prefix=f"{job_id}_", dir=str(_UPLOAD_ROOT))
    suffix = Path(video.filename or "upload.mp4").suffix or ".mp4"
    video_path = str(Path(job_temp_dir) / f"input{suffix}")

    try:
        with open(video_path, "wb") as destination:
            shutil.copyfileobj(video.file, destination)
    except Exception:
        shutil.rmtree(job_temp_dir, ignore_errors=True)
        raise
    finally:
        await video.close()

    with _JOBS_LOCK:
        JOBS[job_id] = {
            "status": "queued",
            "result_url": None,
            "error": None,
        }

    background_tasks.add_task(_process_recap, job_id, video_path, job_temp_dir)
    return {"job_id": job_id, "status": "queued"}


@router.get("/api/recap/{job_id}")
async def get_recap_status(job_id: str):
    """Return the current state of a recap job."""
    with _JOBS_LOCK:
        job = JOBS.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Recap job not found")
        return {
            "status": job["status"],
            "result_url": job["result_url"],
            "error": job["error"],
        }
