"""Tests for the video pipeline utilities."""

import os
import subprocess

import pytest

from backend.services.video_pipeline import detect_scenes, extract_audio


@pytest.fixture
def test_video(tmp_path):
    """Generate a short video with two contrasting scenes and an audio track."""
    video_path = tmp_path / "sample_with_audio.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=black:s=160x120:r=10:d=1",
            "-f",
            "lavfi",
            "-i",
            "color=c=white:s=160x120:r=10:d=1",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=1000:sample_rate=44100:duration=2",
            "-filter_complex",
            "[0:v][1:v]concat=n=2:v=1:a=0[v]",
            "-map",
            "[v]",
            "-map",
            "2:a:0",
            "-c:v",
            "mpeg4",
            "-c:a",
            "aac",
            "-shortest",
            str(video_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return str(video_path)


@pytest.fixture
def silent_video(tmp_path):
    """Generate a short video without an audio stream."""
    video_path = tmp_path / "sample_without_audio.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=black:s=160x120:r=10:d=1",
            "-c:v",
            "mpeg4",
            str(video_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return str(video_path)


def test_extract_audio_creates_16khz_mono_wav(test_video):
    wav_path = extract_audio(test_video)
    try:
        assert os.path.isfile(wav_path)
        probe = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "a:0",
                "-show_entries",
                "stream=sample_rate,channels",
                "-of",
                "default=noprint_wrappers=1",
                wav_path,
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        assert "sample_rate=16000" in probe.stdout
        assert "channels=1" in probe.stdout
    finally:
        if os.path.exists(wav_path):
            os.remove(wav_path)


def test_extract_audio_raises_when_video_has_no_audio(silent_video):
    with pytest.raises(RuntimeError, match="No audio track"):
        extract_audio(silent_video)


def test_detect_scenes_returns_seconds(test_video):
    scenes = detect_scenes(test_video)

    assert isinstance(scenes, list)
    assert scenes
    for scene in scenes:
        assert set(scene) == {"start", "end"}
        assert isinstance(scene["start"], float)
        assert isinstance(scene["end"], float)
        assert scene["start"] >= 0
        assert scene["end"] >= scene["start"]
