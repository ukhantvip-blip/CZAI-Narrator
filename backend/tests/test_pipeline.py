"""Offline tests for the video analysis orchestrator."""

from types import SimpleNamespace

import backend.services.pipeline as pipeline


def test_run_video_analysis_returns_expected_structure_and_cleans_temp_audio(
    tmp_path, monkeypatch
):
    video_path = str(tmp_path / "input.mp4")
    audio_path = tmp_path / "audio.wav"
    audio_path.write_bytes(b"mock wav data")

    expected_transcript = [
        {
            "start": 0.5,
            "end": 2.0,
            "speaker": "SPEAKER_00",
            "text": "မင်္ဂလာပါ",
        }
    ]
    expected_scenes = [{"start": 0.0, "end": 3.5}]

    extract_calls = []
    scene_calls = []
    diarization_calls = []

    def fake_extract_audio(path):
        extract_calls.append(path)
        return str(audio_path)

    def fake_detect_scenes(path):
        scene_calls.append(path)
        return expected_scenes

    def fake_diarize_and_transcribe(path):
        diarization_calls.append(path)
        return expected_transcript

    def fake_run(command, **kwargs):
        assert command[0] == "ffprobe"
        assert command[-1] == video_path
        return SimpleNamespace(returncode=0, stdout="12.75\n", stderr="")

    monkeypatch.setattr(pipeline, "extract_audio", fake_extract_audio)
    monkeypatch.setattr(pipeline, "detect_scenes", fake_detect_scenes)
    monkeypatch.setattr(
        pipeline, "diarize_and_transcribe", fake_diarize_and_transcribe
    )
    monkeypatch.setattr(pipeline.subprocess, "run", fake_run)

    result = pipeline.run_video_analysis(video_path)

    assert set(result) == {"transcript", "scenes", "duration"}
    assert result["transcript"] == expected_transcript
    assert result["scenes"] == expected_scenes
    assert result["duration"] == 12.75
    assert isinstance(result["duration"], float)

    assert extract_calls == [video_path]
    assert scene_calls == [video_path]
    assert diarization_calls == [str(audio_path)]
    assert not audio_path.exists()


def test_run_video_analysis_cleans_temp_audio_when_analysis_fails(
    tmp_path, monkeypatch
):
    video_path = str(tmp_path / "input.mp4")
    audio_path = tmp_path / "audio.wav"
    audio_path.write_bytes(b"mock wav data")

    monkeypatch.setattr(pipeline, "extract_audio", lambda _: str(audio_path))

    def fail_scene_detection(_):
        raise RuntimeError("scene detection failed")

    monkeypatch.setattr(pipeline, "detect_scenes", fail_scene_detection)

    try:
        pipeline.run_video_analysis(video_path)
    except RuntimeError as exc:
        assert str(exc) == "scene detection failed"
    else:
        raise AssertionError("Expected scene detection failure")

    assert not audio_path.exists()
