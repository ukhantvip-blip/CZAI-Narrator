"""Offline API tests for the two-stage recap job flow."""
from fastapi.testclient import TestClient

from backend.main import app
from backend.routers import recap


def test_recap_waits_for_voice_selection_then_renders(tmp_path, monkeypatch):
    recap.JOBS.clear()
    monkeypatch.setattr(recap, "_UPLOAD_ROOT", tmp_path / "uploads")
    monkeypatch.setattr(recap, "_OUTPUT_ROOT", tmp_path / "outputs")
    calls = []

    def fake_analysis(video_path):
        calls.append("analysis")
        return {
            "transcript": [{"speaker": "speaker_1", "text": "hello"}],
            "scenes": [{"start": 0.0, "end": 1.0}],
            "duration": 1.0,
        }

    def fake_script(transcript, scenes):
        calls.append("script")
        return [
            {"speaker": "Narrator", "gender": "m", "start": 0.0, "end": 1.0, "text": "Hello"},
            {"speaker": "Character A", "gender": "f", "start": 1.0, "end": 2.0, "text": "Hi"},
        ]

    class FakeVoiceMapper:
        def map_script(self, script):
            calls.append("voice_map")
            return [
                {**script[0], "voice": "Ko Banyar", "speed": 1.0},
                {**script[1], "voice": "Shoon", "speed": 1.0},
            ]

    def fake_tts(mapped_script, out_dir):
        calls.append(("tts", mapped_script))
        audio = tmp_path / "audio.mp3"
        audio.write_bytes(b"audio")
        return {"audio_path": str(audio), "timings": []}

    def fake_render_recap(**kwargs):
        calls.append("render")
        output = __import__("pathlib").Path(kwargs["output_path"])
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(b"mock-mp4")
        return str(output)

    monkeypatch.setattr(recap, "run_video_analysis", fake_analysis)
    monkeypatch.setattr(recap, "generate_script", fake_script)
    monkeypatch.setattr(recap, "VoiceMapper", FakeVoiceMapper)
    monkeypatch.setattr(recap, "synthesize_script", fake_tts)
    monkeypatch.setattr(recap, "render_recap", fake_render_recap)

    transitions = []
    original_set_job = recap._set_job

    def track_status(job_id, **updates):
        if "status" in updates:
            transitions.append(updates["status"])
        original_set_job(job_id, **updates)

    monkeypatch.setattr(recap, "_set_job", track_status)

    with TestClient(app) as client:
        upload = client.post(
            "/api/recap",
            files={"video": ("sample.mp4", b"fake-video", "video/mp4")},
        )
        assert upload.status_code == 200
        job_id = upload.json()["job_id"]
        assert upload.json()["status"] == "queued"

        status = client.get(f"/api/recap/{job_id}")
        assert status.json()["status"] == "awaiting_voices"

        speakers = client.get(f"/api/recap/{job_id}/speakers")
        assert speakers.status_code == 200
        assert speakers.json()["speakers"] == [
            {"speaker": "Narrator", "gender": "m", "voice": "Ko Banyar", "speed": 1.0},
            {"speaker": "Character A", "gender": "f", "voice": "Shoon", "speed": 1.0},
        ]

        submitted = client.post(
            f"/api/recap/{job_id}/voices",
            json={
                "Narrator": {"voice": "Htet Myat", "speed": 1.1},
                "Character A": {"voice": "Thazin", "speed": 0.95},
            },
        )
        assert submitted.status_code == 200
        assert submitted.json()["status"] == "processing"

        final_status = client.get(f"/api/recap/{job_id}")
        assert final_status.json() == {
            "status": "done",
            "result_url": f"/outputs/{job_id}.mp4",
            "error": None,
        }

    assert transitions == ["awaiting_voices", "processing", "done"]
    assert calls[:3] == ["analysis", "script", "voice_map"]
    assert calls[3][0] == "tts"
    assert calls[3][1][0]["voice"] == "Htet Myat"
    assert calls[-1] == "render"


def test_unknown_job_endpoints_return_404():
    with TestClient(app) as client:
        assert client.get("/api/recap/missing").status_code == 404
        assert client.get("/api/recap/missing/speakers").status_code == 404
        assert client.post("/api/recap/missing/voices", json={}).status_code == 404


def test_voice_map_rejects_invalid_assignments():
    job_id = "invalid-voice-job"
    with recap._JOBS_LOCK:
        recap.JOBS[job_id] = {
            "status": "awaiting_voices",
            "speakers": [{"speaker": "Narrator", "gender": "m", "voice": "Ko Banyar", "speed": 1.0}],
            "script": [],
            "video_path": "unused",
            "job_temp_dir": "unused",
        }
    try:
        with TestClient(app) as client:
            response = client.post(
                f"/api/recap/{job_id}/voices",
                json={"Narrator": {"voice": "Unknown", "speed": 1.0}},
            )
        assert response.status_code == 422
    finally:
        with recap._JOBS_LOCK:
            recap.JOBS.pop(job_id, None)
