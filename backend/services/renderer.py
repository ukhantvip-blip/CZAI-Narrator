"""FFmpeg-based vertical video renderer for recap videos."""

from __future__ import annotations

import math
import os
import subprocess
import tempfile
from pathlib import Path


def _run_ffmpeg(command: list[str], operation: str) -> None:
    """Run FFmpeg and convert process failures into clear RuntimeErrors."""
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError as exc:
        raise RuntimeError("ffmpeg must be installed and available on PATH") from exc

    if result.returncode != 0:
        details = (result.stderr or result.stdout or "unknown FFmpeg error").strip()
        raise RuntimeError(f"FFmpeg {operation} failed: {details}")


def _validate_scenes(
    scene_list: list[dict], timings: list[dict] | None
) -> list[tuple[float, float, float | None]]:
    if not isinstance(scene_list, list) or not scene_list:
        raise ValueError("scene_list must contain at least one scene")

    if timings is not None:
        if not isinstance(timings, list) or len(timings) != len(scene_list):
            raise ValueError("timings must contain one entry for each scene")

    validated = []
    for index, scene in enumerate(scene_list):
        if not isinstance(scene, dict) or "start" not in scene or "end" not in scene:
            raise ValueError(f"scene_list[{index}] must contain start and end")
        try:
            start = float(scene["start"])
            end = float(scene["end"])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"scene_list[{index}] start/end must be numbers") from exc
        if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start:
            raise ValueError(f"scene_list[{index}] must have finite 0 <= start < end")

        target_duration = None
        if timings is not None:
            timing = timings[index]
            if not isinstance(timing, dict) or "start" not in timing or "end" not in timing:
                raise ValueError(f"timings[{index}] must contain start and end")
            try:
                timing_start = float(timing["start"])
                timing_end = float(timing["end"])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"timings[{index}] start/end must be numbers") from exc
            target_duration = timing_end - timing_start
            if (
                not math.isfinite(timing_start)
                or not math.isfinite(timing_end)
                or timing_start < 0
                or target_duration <= 0
            ):
                raise ValueError(f"timings[{index}] must have finite 0 <= start < end")

        validated.append((start, end, target_duration))
    return validated


def render_recap(
    video_path: str,
    scene_list: list[dict],
    audio_path: str,
    output_path: str,
    timings: list[dict] | None = None,
) -> str:
    """Cut scenes, optionally retime them, and render a 1080x1920 MP4.

    When timings are supplied, each timing entry corresponds positionally to
    one scene and its duration (end - start) becomes that clip's target length.
    """
    source_video = Path(video_path)
    source_audio = Path(audio_path)
    destination = Path(output_path)

    if not source_video.is_file():
        raise ValueError(f"video file does not exist: {video_path}")
    if not source_audio.is_file():
        raise ValueError(f"audio file does not exist: {audio_path}")
    if not str(output_path).strip():
        raise ValueError("output_path must not be empty")

    scenes = _validate_scenes(scene_list, timings)
    destination.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(
        prefix="czai_render_", dir=str(destination.parent)
    ) as work_dir:
        clip_paths = []
        for index, (start, end, target_duration) in enumerate(scenes):
            clip_path = os.path.join(work_dir, f"scene_{index:04d}.mp4")
            source_duration = end - start
            trim_filter = f"trim=start={start:.9f}:end={end:.9f}"
            if target_duration is None:
                setpts = "setpts=PTS-STARTPTS"
            else:
                speed_factor = target_duration / source_duration
                setpts = f"setpts={speed_factor:.12f}*(PTS-STARTPTS)"

            video_filter = (
                f"{trim_filter},{setpts},"
                "scale=1080:1920:force_original_aspect_ratio=decrease,"
                "pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black,"
                "setsar=1,fps=30,format=yuv420p"
            )
            _run_ffmpeg(
                [
                    "ffmpeg", "-y",
                    "-i", str(source_video),
                    "-an",
                    "-vf", video_filter,
                    "-c:v", "libx264",
                    "-preset", "veryfast",
                    "-crf", "23",
                    "-r", "30",
                    clip_path,
                ],
                f"scene {index} encoding",
            )
            clip_paths.append(clip_path)

        concat_list = os.path.join(work_dir, "concat.txt")
        with open(concat_list, "w", encoding="utf-8") as file_list:
            for clip_path in clip_paths:
                escaped_path = Path(clip_path).resolve().as_posix().replace("'", "'\\''")
                file_list.write(f"file '{escaped_path}'\\n")

        silent_video = os.path.join(work_dir, "recap_video.mp4")
        _run_ffmpeg(
            [
                "ffmpeg", "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", concat_list,
                "-c", "copy",
                silent_video,
            ],
            "scene concatenation",
        )

        _run_ffmpeg(
            [
                "ffmpeg", "-y",
                "-i", silent_video,
                "-i", str(source_audio),
                "-map", "0:v:0",
                "-map", "1:a:0",
                "-c:v", "copy",
                "-c:a", "aac",
                "-b:a", "192k",
                "-shortest",
                "-movflags", "+faststart",
                str(destination),
            ],
            "audio merge",
        )

    if not destination.is_file() or destination.stat().st_size == 0:
        raise RuntimeError(f"FFmpeg did not create a valid output file: {output_path}")

    return str(destination)
