"""Text-to-speech service with Nara-to-Edge provider fallback."""

from __future__ import annotations

import asyncio
import logging
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

EDGE_VOICES = {
    "Ko Banyar": "my-MM-ThihaNeural",
    "Htet Myat": "my-MM-ThihaNeural",
    "Shoon": "my-MM-NilarNeural",
    "Thazin": "my-MM-NilarNeural",
}


def _edge_rate(speed: float) -> str:
    """Convert a playback multiplier to an Edge TTS percentage rate."""
    percentage = round((float(speed) - 1.0) * 100)
    return f"{percentage:+d}%"


async def _synthesize_edge_line(
    text: str, voice: str, rate: str, output_path: str
) -> None:
    """Synthesize one line using edge-tts."""
    import edge_tts

    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await communicate.save(output_path)


def _concatenate_audio(audio_files: list[str], output_path: str, out_dir: str) -> None:
    """Concatenate MP3 segments using FFmpeg's concat demuxer."""
    list_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", suffix=".txt", dir=out_dir, delete=False
        ) as file_list:
            list_path = file_list.name
            for audio_path in audio_files:
                escaped = Path(audio_path).resolve().as_posix().replace("'", "'\\''")
                file_list.write(f"file '{escaped}'\n")

        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                list_path,
                "-c",
                "copy",
                output_path,
            ],
            check=True,
            capture_output=True,
            text=True,
        )
    finally:
        if list_path and os.path.exists(list_path):
            os.remove(list_path)


def synthesize_script(mapped_script: list[dict], out_dir: str) -> dict:
    """Synthesize mapped recap lines and return the final audio path and timings.

    Nara Mini v1 is intended to run on-device. Until backend ONNX models are
    bundled, the default Nara provider logs a warning and uses Edge TTS.
    """
    if not mapped_script:
        raise ValueError("mapped_script must contain at least one line")

    output_dir = Path(out_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    provider = os.getenv("TTS_PROVIDER", "nara").strip().lower()
    if provider == "nara":
        logger.warning(
            "Backend Nara Mini v1 models are not bundled; falling back to Edge TTS."
        )
        provider = "edge"
    elif provider != "edge":
        raise ValueError(f"Unsupported TTS_PROVIDER: {provider}")

    for index, line in enumerate(mapped_script):
        required = ("speaker", "start", "end", "text", "voice", "speed")
        missing = [key for key in required if key not in line]
        if missing:
            raise ValueError(
                f"mapped_script line {index} is missing fields: {', '.join(missing)}"
            )
        if not isinstance(line["text"], str) or not line["text"].strip():
            raise ValueError(f"mapped_script line {index} has empty text")
        if line["voice"] not in EDGE_VOICES:
            raise ValueError(f"Unsupported Nara voice: {line['voice']}")

    temporary_audio: list[str] = []
    timings: list[dict[str, Any]] = []
    final_path = str(output_dir / "recap_audio.mp3")

    try:
        for index, line in enumerate(mapped_script):
            with tempfile.NamedTemporaryFile(
                suffix=".mp3", prefix=f"line_{index:04d}_",
                dir=output_dir, delete=False
            ) as temp_audio:
                temp_path = temp_audio.name
            temporary_audio.append(temp_path)

            asyncio.run(
                _synthesize_edge_line(
                    text=line["text"],
                    voice=EDGE_VOICES[line["voice"]],
                    rate=_edge_rate(line["speed"]),
                    output_path=temp_path,
                )
            )
            timings.append(
                {
                    "speaker": str(line["speaker"]),
                    "start": float(line["start"]),
                    "end": float(line["end"]),
                }
            )

        _concatenate_audio(temporary_audio, final_path, str(output_dir))
    finally:
        for audio_path in temporary_audio:
            if os.path.exists(audio_path):
                os.remove(audio_path)

    return {"audio_path": final_path, "timings": timings}
