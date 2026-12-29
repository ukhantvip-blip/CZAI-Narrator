"""High-level orchestration for video analysis."""

import os
import subprocess

from .video_pipeline import (
    detect_scenes,
    diarize_and_transcribe,
    extract_audio,
)


def run_video_analysis(video_path: str) -> dict:
    """Extract audio, detect scenes, transcribe speakers, and read duration.

    The extracted WAV is passed to WhisperX so the source audio is decoded only
    once. The temporary WAV is removed whether analysis succeeds or fails.
    """
    temp_audio_path = None

    try:
        temp_audio_path = extract_audio(video_path)
        scenes = detect_scenes(video_path)
        transcript = diarize_and_transcribe(temp_audio_path)

        duration_result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                video_path,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if duration_result.returncode != 0:
            raise RuntimeError(
                f"Could not read video duration: {duration_result.stderr.strip()}"
            )

        try:
            duration = float(duration_result.stdout.strip())
        except ValueError as exc:
            raise RuntimeError("ffprobe returned an invalid video duration") from exc

        return {
            "transcript": transcript,
            "scenes": scenes,
            "duration": duration,
        }
    finally:
        if temp_audio_path and os.path.isfile(temp_audio_path):
            os.remove(temp_audio_path)
