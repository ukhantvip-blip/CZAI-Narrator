"""Offline tests for the TTS service."""

import logging
import os
from pathlib import Path

import pytest

from backend.services import tts_service


@pytest.fixture
def mapped_script():
    return [
        {
            "speaker": "Aung",
            "gender": "m",
            "start": 0.0,
            "end": 2.5,
            "text": "မင်္ဂလာပါ",
            "voice": "Ko Banyar",
            "speed": 1.0,
        },
        {
            "speaker": "May",
            "gender": "f",
            "start": 2.5,
            "end": 5.0,
            "text": "နေကောင်းလား",
            "voice": "Shoon",
            "speed": 1.1,
        },
    ]


def install_offline_mocks(monkeypatch):
    async def fake_synthesize(text, voice, rate, output_path):
        Path(output_path).write_bytes(b"fake-mp3")

    def fake_ffmpeg(audio_files, output_path, out_dir):
        Path(output_path).write_bytes(b"combined-mp3")

    monkeypatch.setattr(tts_service, "_synthesize_edge_line", fake_synthesize)
    monkeypatch.setattr(tts_service, "_concatenate_audio", fake_ffmpeg)


def test_multi_speaker_script_returns_audio_and_timings(
    monkeypatch, tmp_path, mapped_script
):
    install_offline_mocks(monkeypatch)
    monkeypatch.setenv("TTS_PROVIDER", "edge")

    result = tts_service.synthesize_script(mapped_script, str(tmp_path))

    assert result["audio_path"] == str(tmp_path / "recap_audio.mp3")
    assert Path(result["audio_path"]).read_bytes() == b"combined-mp3"
    assert result["timings"] == [
        {"speaker": "Aung", "start": 0.0, "end": 2.5},
        {"speaker": "May", "start": 2.5, "end": 5.0},
    ]
    assert list(tmp_path.glob("line_*.mp3")) == []


def test_empty_script_raises_value_error(tmp_path):
    with pytest.raises(ValueError, match="at least one line"):
        tts_service.synthesize_script([], str(tmp_path))


def test_nara_provider_warns_and_falls_back_to_edge(
    monkeypatch, tmp_path, mapped_script, caplog
):
    install_offline_mocks(monkeypatch)
    monkeypatch.delenv("TTS_PROVIDER", raising=False)

    with caplog.at_level(logging.WARNING, logger=tts_service.__name__):
        result = tts_service.synthesize_script(mapped_script, str(tmp_path))

    assert Path(result["audio_path"]).exists()
    assert "falling back to Edge TTS" in caplog.text


def test_speed_is_converted_to_edge_rate():
    assert tts_service._edge_rate(0.9) == "-10%"
    assert tts_service._edge_rate(1.0) == "+0%"
    assert tts_service._edge_rate(1.1) == "+10%"
    assert tts_service._edge_rate(1.2) == "+20%"
