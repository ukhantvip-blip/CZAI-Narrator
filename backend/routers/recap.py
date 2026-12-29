"""Recap job submission, speaker selection, and rendering endpoints."""
from __future__ import annotations

import shutil
import tempfile
import threading
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Body, File, HTTPException, UploadFile

from ..services.pipeline import run_video_analysis
from ..services.renderer import render_recap
from ..services.script_generator import generate_script
from ..services.tts_service import synthesize_script
from ..services.voice_mapper import VoiceMapper

router = APIRouter()
JOBS: dict[str, dict[str, Any]] = {}
_JOBS_LOCK = threading.Lock()

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_UPLOAD_ROOT = _BACKEND_DIR / "temp"
_OUTPUT_ROOT = _BACKEND_DIR / "outputs"
_ALLOWED_VOICES = {"Ko Banyar", "Htet Myat", "Shoon", "Thazin"}


def _set_job(job_id: str, **updates: Any) -> None:
    with _JOBS_LOCK:
        if job_id in JOBS:
            JOBS[job_id].update(updates)


def _cleanup_job_temp(job_temp_dir: str | None) -> None:
    if job_temp_dir:
        shutil.rmtree(job_temp_dir, ignore_errors=True)


def _process_analysis(job_id: str, video_path: str, job_temp_dir: str) -> None:
    """Analyze the uploaded video and pause until the user confirms voices."""
    try:
        analysis = run_video_analysis(video_path)
        script = generate_script(analysis["transcript"], analysis["scenes"])
        mapped_script = VoiceMapper().map_script(script)

        speakers: list[dict[str, Any]] = []
        seen: set[str] = set()
        for line in mapped_script:
            speaker = str(line["speaker"])
            key = speaker.casefold()
            if key in seen:
                continue
            seen.add(key)
            speakers.append({
                "speaker": speaker,
                "gender": str(line["gender"]),
                "voice": line["voice"],
                "speed": float(line["speed"]),
            })
        if not speakers:
            raise ValueError("Script generation returned no speakers.")

        _set_job(
            job_id,
            status="awaiting_voices",
            speakers=speakers,
            script=mapped_script,
            scenes=analysis["scenes"],
            video_path=video_path,
            job_temp_dir=job_temp_dir,
            error=None,
        )
    except Exception as exc:
        _set_job(job_id, status="error", result_url=None, error=str(exc))
        _cleanup_job_temp(job_temp_dir)


def _normalize_voice_map(payload: Any, speakers: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    if isinstance(payload, dict) and "voices" in payload:
        payload = payload["voices"]
    if isinstance(payload, list):
        assignments = {
            str(item.get("speaker", "")): item
            for item in payload
            if isinstance(item, dict)
        }
    elif isinstance(payload, dict):
        assignments = payload
    else:
        raise ValueError("Voice map must be a list or an object.")

    expected = {item["speaker"] for item in speakers}
    if set(assignments) != expected:
        raise ValueError("Voice map must contain exactly one assignment for every speaker.")

    normalized: dict[str, dict[str, Any]] = {}
    for speaker, assignment in assignments.items():
        if not isinstance(assignment, dict):
            raise ValueError(f"Voice assignment for {speaker} must be an object.")
        voice = assignment.get("voice")
        speed = assignment.get("speed", 1.0)
        if voice not in _ALLOWED_VOICES:
            raise ValueError(f"Unsupported Nara voice for {speaker}.")
        try:
            speed = float(speed)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid speed for {speaker}.") from exc
        if not 0.5 <= speed <= 2.0:
            raise ValueError(f"Speed for {speaker} must be between 0.5 and 2.0.")
        normalized[speaker] = {"voice": voice, "speed": speed}
    return normalized


def _process_render(job_id: str) -> None:
    with _JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job:
            return
        video_path = job.get("video_path")
        job_temp_dir = job.get("job_temp_dir")
        script = job.get("script", [])
        scenes = job.get("scenes", [])
    _set_job(job_id, status="processing", error=None)
    try:
        if not video_path or not job_temp_dir:
            raise RuntimeError("Recap job is missing temporary input files.")
        tts_result = synthesize_script(script, job_temp_dir)
        output_path = _OUTPUT_ROOT / f"{job_id}.mp4"
        render_recap(
            video_path=video_path,
            scene_list=scenes,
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
        _cleanup_job_temp(job_temp_dir)
        _set_job(job_id, video_path=None, job_temp_dir=None)


@router.post("/api/recap")
async def create_recap(
    background_tasks: BackgroundTasks,
    video: UploadFile = File(...),
):
    """Upload a video and queue analysis through script/voice suggestions."""
    job_id = str(uuid.uuid4())
    _UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    job_temp_dir = tempfile.mkdtemp(prefix=f"{job_id}_", dir=str(_UPLOAD_ROOT))
    suffix = Path(video.filename or "upload.mp4").suffix or ".mp4"
    video_path = str(Path(job_temp_dir) / f"input{suffix}")
    try:
        with open(video_path, "wb") as destination:
            shutil.copyfileobj(video.file, destination)
    except Exception:
        _cleanup_job_temp(job_temp_dir)
        raise
    finally:
        await video.close()

    with _JOBS_LOCK:
        JOBS[job_id] = {
            "status": "queued",
            "result_url": None,
            "error": None,
            "speakers": [],
            "script": [],
            "scenes": [],
            "video_path": video_path,
            "job_temp_dir": job_temp_dir,
        }
    background_tasks.add_task(_process_analysis, job_id, video_path, job_temp_dir)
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
            "result_url": job.get("result_url"),
            "error": job.get("error"),
        }


@router.get("/api/recap/{job_id}/speakers")
async def get_recap_speakers(job_id: str):
    """Return speakers and their suggested Nara voice/speed settings."""
    with _JOBS_LOCK:
        job = JOBS.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Recap job not found")
        if job["status"] not in {"awaiting_voices", "processing", "done"}:
            raise HTTPException(status_code=409, detail="Speakers are not ready yet")
        return {"speakers": job.get("speakers", [])}


@router.post("/api/recap/{job_id}/voices")
async def submit_recap_voices(
    job_id: str,
    background_tasks: BackgroundTasks,
    payload: Any = Body(...),
):
    """Accept confirmed speaker assignments and queue TTS/rendering."""
    with _JOBS_LOCK:
        job = JOBS.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Recap job not found")
        if job["status"] != "awaiting_voices":
            raise HTTPException(status_code=409, detail="Job is not awaiting voice selection")
        speakers = list(job.get("speakers", []))
        script = list(job.get("script", []))
        try:
            assignments = _normalize_voice_map(payload, speakers)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        updated_script = [
            {**line, **assignments[str(line["speaker"])]}
            for line in script
        ]
        job["script"] = updated_script
        job["speakers"] = [
            {**speaker, **assignments[speaker["speaker"]]}
            for speaker in speakers
        ]
        job["status"] = "processing"
        job["error"] = None

    background_tasks.add_task(_process_render, job_id)
    return {"job_id": job_id, "status": "processing"}
