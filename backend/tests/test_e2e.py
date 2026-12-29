"""Offline end-to-end test for the CZAI recap pipeline.

External/model-backed stages are mocked. FFmpeg, PySceneDetect scene detection,
audio concatenation, and the vertical renderer run locally when FFmpeg exists.
"""

from __future__ import annotations

import importlib
import json
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest


def _require_media_tools() -> None:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("FFmpeg and ffprobe are required for the local media E2E test")


def _install_gemini_test_double(monkeypatch):
    """Make the Gemini SDK importable without installing or contacting it."""
    try:
        genai = importlib.import_module("google.generativeai")
    except ModuleNotFoundError:
        google_module = sys.modules.get("google")
        if google_module is None:
            google_module = types.ModuleType("google")
            google_module.__path__ = []
            monkeypatch.setitem(sys.modules, "google", google_module)

        genai = types.ModuleType("google.generativeai")
        monkeypatch.setitem(sys.modules, "google.generativeai", genai)
        setattr(google_module, "generativeai", genai)

    script_generator = importlib.import_module(
        "backend.services.script_generator"
    )
    monkeypatch.setattr(script_generator.genai, "configure", lambda **kwargs: None)

    class FakeResponse:
        text = json.dumps(
            [
                {
                    "speaker": "Narrator",
                    "gender": "m",
                    "start": 0.0,
                    "end": 2.0,
                    "text": "ဒီဇာတ်လမ်းကို စတင်ကြည့်ရှုကြရအောင်။",
                }
            ],
            ensure_ascii=False,
        )

    class FakeModel:
        def __init__(self, model_name):
            self.model_name = model_name

        def generate_content(self, prompt):
            assert "{{TRANSCRIPT}}" not in prompt
            assert "{{SCENES}}" not in prompt
            return FakeResponse()

    monkeypatch.setattr(
        script_generator.genai, "GenerativeModel", FakeModel
    )
    return script_generator


def _make_test_video(path: Path) -> None:
    """Create a four-second video with a visible cut and an audio track."""
    command = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "color=c=red:s=320x240:r=24:d=2",
        "-f", "lavfi", "-i", "color=c=blue:s=320x240:r=24:d=2",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100:duration=4",
        "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]",
        "-map", "[v]", "-map", "2:a:0",
        "-t", "4",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        str(path),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        pytest.skip(f"FFmpeg cannot generate the local fixture: {result.stderr[-800:]}")


def _make_mp3_fixture(path: Path) -> None:
    command = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "sine=frequency=660:sample_rate=44100:duration=1.5",
        "-codec:a", "libmp3lame", "-q:a", "6",
        str(path),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        pytest.skip(f"FFmpeg MP3 encoder is unavailable: {result.stderr[-800:]}")


def test_full_recap_pipeline_offline(tmp_path, monkeypatch, caplog):
    """Exercise analysis -> script -> voice map -> TTS -> final MP4 offline."""
    _require_media_tools()
    pytest.importorskip("scenedetect")

    video_pipeline = importlib.import_module("backend.services.video_pipeline")
    pipeline = importlib.import_module("backend.services.pipeline")
    script_generator = _install_gemini_test_double(monkeypatch)
    voice_mapper_module = importlib.import_module("backend.services.voice_mapper")
    tts_service = importlib.import_module("backend.services.tts_service")
    renderer = importlib.import_module("backend.services.renderer")

    video_path = tmp_path / "source.mp4"
    _make_test_video(video_path)

    # Mock the WhisperX/pyannote boundary: no models, tokens, downloads, or
    # network calls are used. The surrounding audio extraction, scene
    # detection, and ffprobe duration inspection remain real.
    monkeypatch.setattr(
        pipeline,
        "diarize_and_transcribe",
        lambda audio_path: [
            {
                "start": 0.0,
                "end": 2.0,
                "speaker": "SPEAKER_00",
                "text": "ဇာတ်လမ်းအစ။",
            }
        ],
    )

    monkeypatch.setenv("GEMINI_API_KEY", "offline-test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test-double")
    analysis = pipeline.run_video_analysis(str(video_path))

    assert analysis["transcript"]
    assert analysis["duration"] == pytest.approx(4.0, abs=0.25)
    assert isinstance(analysis["scenes"], list)

    # Keep the real detected scene boundaries. Some detector versions may
    # return no cut for a synthetic fixture; in that case render the full clip.
    scenes = analysis["scenes"] or [
        {"start": 0.0, "end": analysis["duration"]}
    ]
    assert all(scene["end"] > scene["start"] for scene in scenes)

    generated_script = script_generator.generate_script(
        analysis["transcript"], scenes
    )
    assert generated_script and generated_script[0]["speaker"] == "Narrator"

    mapped_script = voice_mapper_module.VoiceMapper().map_script(
        generated_script
    )
    assert mapped_script[0]["voice"] == "Ko Banyar"

    # Generate a valid local MP3 once. The async TTS adapter is mocked to copy
    # this fixture, while the real FFmpeg concat implementation is exercised.
    mp3_fixture = tmp_path / "tts-line-fixture.mp3"
    _make_mp3_fixture(mp3_fixture)

    async def fake_edge_synthesis(text, voice, rate, output_path):
        assert text
        assert voice == "my-MM-ThihaNeural"
        assert rate == "+0%"
        shutil.copyfile(mp3_fixture, output_path)

    monkeypatch.setattr(
        tts_service, "_synthesize_edge_line", fake_edge_synthesis
    )
    monkeypatch.setenv("TTS_PROVIDER", "nara")

    audio_dir = tmp_path / "audio"
    with caplog.at_level("WARNING", logger=tts_service.__name__):
        tts_result = tts_service.synthesize_script(
            mapped_script, str(audio_dir)
        )

    assert "falling back to Edge TTS" in caplog.text
    audio_path = Path(tts_result["audio_path"])
    assert audio_path.is_file()
    assert audio_path.stat().st_size > 0
    assert len(tts_result["timings"]) == len(mapped_script)
    assert not list(audio_dir.glob("line_*.mp3"))

    output_path = tmp_path / "outputs" / "recap.mp4"
    rendered_path = renderer.render_recap(
        str(video_path),
        scenes,
        str(audio_path),
        str(output_path),
    )

    final_video = Path(rendered_path)
    assert final_video.is_file()
    assert final_video.stat().st_size > 0

    probe = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height",
            "-of", "json",
            str(final_video),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    video_streams = json.loads(probe.stdout)["streams"]
    assert video_streams
    assert (video_streams[0]["width"], video_streams[0]["height"]) == (
        1080, 1920
    )

    # Pipeline extraction WAVs and renderer work directories are temporary.
    assert not list(tmp_path.glob("tmp*.wav"))
    assert not list((tmp_path / "outputs").glob("czai_render_*"))
