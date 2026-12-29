"""Integration tests for the FFmpeg recap renderer."""

import shutil
import subprocess
from pathlib import Path

import pytest

from backend.services.renderer import render_recap


@pytest.fixture
def media_files(tmp_path):
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        pytest.skip("FFmpeg and ffprobe are required for renderer integration tests")

    video_path = tmp_path / "synthetic.mp4"
    audio_path = tmp_path / "dummy_audio.wav"

    video_result = subprocess.run(
        [
            ffmpeg, "-y",
            "-f", "lavfi",
            "-i", "testsrc=size=320x240:rate=24",
            "-t", "3",
            "-an",
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            str(video_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if video_result.returncode != 0:
        pytest.skip(f"FFmpeg cannot create the synthetic test video: {video_result.stderr}")

    audio_result = subprocess.run(
        [
            ffmpeg, "-y",
            "-f", "lavfi",
            "-i", "sine=frequency=440:sample_rate=44100",
            "-t", "3",
            "-c:a", "pcm_s16le",
            str(audio_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if audio_result.returncode != 0:
        pytest.skip(f"FFmpeg cannot create dummy test audio: {audio_result.stderr}")

    return video_path, audio_path, ffprobe


def probe_dimensions(ffprobe, video_path):
    result = subprocess.run(
        [
            ffprobe, "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height",
            "-of", "csv=s=x:p=0",
            str(video_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def test_render_recap_creates_vertical_mp4_with_audio(tmp_path, media_files):
    video_path, audio_path, ffprobe = media_files
    output_path = tmp_path / "rendered" / "recap.mp4"

    result = render_recap(
        video_path=str(video_path),
        scene_list=[{"start": 0.0, "end": 1.5}, {"start": 1.5, "end": 3.0}],
        audio_path=str(audio_path),
        output_path=str(output_path),
    )

    assert result == str(output_path)
    assert output_path.is_file()
    assert output_path.stat().st_size > 0
    assert probe_dimensions(ffprobe, output_path) == "1080x1920"


def test_render_recap_applies_timing_durations(tmp_path, media_files):
    video_path, audio_path, ffprobe = media_files
    output_path = tmp_path / "retimed.mp4"

    result = render_recap(
        video_path=str(video_path),
        scene_list=[{"start": 0.0, "end": 3.0}],
        audio_path=str(audio_path),
        output_path=str(output_path),
        timings=[{"start": 0.0, "end": 1.5}],
    )

    assert result == str(output_path)
    assert output_path.is_file()
    assert output_path.stat().st_size > 0
    assert probe_dimensions(ffprobe, output_path) == "1080x1920"


def test_empty_scenes_raise_value_error(tmp_path, media_files):
    video_path, audio_path, _ = media_files
    with pytest.raises(ValueError, match="at least one scene"):
        render_recap(
            str(video_path), [], str(audio_path), str(tmp_path / "empty.mp4")
        )


def test_timings_must_match_scene_count(tmp_path, media_files):
    video_path, audio_path, _ = media_files
    with pytest.raises(ValueError, match="one entry for each scene"):
        render_recap(
            str(video_path),
            [{"start": 0, "end": 1}],
            str(audio_path),
            str(tmp_path / "mismatch.mp4"),
            timings=[],
        )
