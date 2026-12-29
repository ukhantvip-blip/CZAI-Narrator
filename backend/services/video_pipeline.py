"""Audio extraction and scene detection utilities for video files."""

import os
import subprocess
import tempfile

from scenedetect import SceneManager, open_video
from scenedetect.detectors import ContentDetector


def extract_audio(video_path: str) -> str:
    """Extract the first audio stream as a temporary 16 kHz mono WAV file.

    The returned file is not automatically deleted; the caller is responsible
    for removing it when it is no longer needed.

    Raises:
        RuntimeError: If the input has no audio stream or FFmpeg fails.
    """
    try:
        probe = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "a:0",
                "-show_entries",
                "stream=index",
                "-of",
                "csv=p=0",
                video_path,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError as exc:
        raise RuntimeError("ffprobe and ffmpeg must be installed and available on PATH") from exc

    if probe.returncode != 0:
        raise RuntimeError(f"Could not inspect video audio streams: {probe.stderr.strip()}")
    if not probe.stdout.strip():
        raise RuntimeError(f"No audio track found in video: {video_path}")

    temp_file = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    wav_path = temp_file.name
    temp_file.close()

    try:
        result = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                video_path,
                "-map",
                "0:a:0",
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-c:a",
                "pcm_s16le",
                wav_path,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError(f"FFmpeg audio extraction failed: {result.stderr.strip()}")
    except FileNotFoundError as exc:
        raise RuntimeError("ffmpeg must be installed and available on PATH") from exc
    except Exception:
        if os.path.exists(wav_path):
            os.remove(wav_path)
        raise

    return wav_path


def detect_scenes(video_path: str, threshold: float = 27.0) -> list[dict]:
    """Detect scene boundaries and return start/end times in seconds."""
    video = open_video(video_path)
    scene_manager = SceneManager()
    scene_manager.add_detector(ContentDetector(threshold=threshold))
    scene_manager.detect_scenes(video=video)

    return [
        {"start": start.get_seconds(), "end": end.get_seconds()}
        for start, end in scene_manager.get_scene_list()
    ]
