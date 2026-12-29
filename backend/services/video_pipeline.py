"""Audio extraction, scene detection, and diarization utilities."""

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


def diarize_and_transcribe(video_path: str) -> list[dict]:
    """Transcribe Burmese speech and assign speaker labels using pyannote.

    WhisperX and its models are loaded only when this function is called.
    HF_TOKEN must be present in the environment for pyannote access.
    """
    import torch
    import whisperx

    hf_token = os.environ.get("HF_TOKEN")
    if not hf_token:
        raise RuntimeError("HF_TOKEN environment variable is required for speaker diarization")

    use_cuda = torch.cuda.is_available()
    device = "cuda" if use_cuda else "cpu"
    compute_type = "float16" if use_cuda else "int8"

    audio = whisperx.load_audio(video_path)
    model = whisperx.load_model(
        "large-v3-turbo",
        device,
        compute_type=compute_type,
        language=None,
    )

    # Try Burmese explicitly first. If that fails or yields no speech segments,
    # retry without a language hint so WhisperX can detect the language.
    try:
        transcription = model.transcribe(audio, batch_size=16, language="my")
        if not transcription.get("segments"):
            raise RuntimeError("Burmese transcription returned no segments; retrying language detection")
    except Exception:
        transcription = model.transcribe(audio, batch_size=16, language=None)

    diarization_pipeline = whisperx.DiarizationPipeline(
        use_auth_token=hf_token,
        device=device,
    )
    diarization = diarization_pipeline(audio)
    aligned_result = whisperx.assign_word_speakers(diarization, transcription)

    return [
        {
            "start": float(segment["start"]),
            "end": float(segment["end"]),
            "speaker": str(segment.get("speaker") or "UNKNOWN"),
            "text": str(segment.get("text", "")).strip(),
        }
        for segment in aligned_result.get("segments", [])
    ]
