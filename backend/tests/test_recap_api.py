"""Offline API tests for recap job submission and status."""

from fastapi.testclient import TestClient

from backend.main import app
from backend.routers import recap


def test_post_upload_returns_queued_and_runs_mock_pipeline(tmp_path, monkeypatch):
    recap.JOBS.clear()
    output_dir = tmp_path / "outputs"
    monkeypatch.setattr(recap, "_OUTPUT_ROOT", output_dir)

    calls = []

    def fake_analysis(video_path):
        calls.append(("analysis", video_path))
        return {
            "transcript": [{"speaker": "speaker_1", "text": "hello"}],
            "scenes": [{"start": 0.0, "end": 1.0}],
            "duration": 1.0,
        }

    def fake_script(transcript, scenes):
        calls.append(("script", transcript, scenes))
        return [{
            "speaker": "Narrator",
            "gender": "m",
            "start": 0.0,
            "end": 1.0,
            "text": "Hello",
        }]

    class FakeVoiceMapper:
        def map_script(self, script):
            calls.append(("voice_map", script))
            return [{**script[0], "voice": "Ko Banyar", "speed": 1.0}]

    def fake_tts(mapped_script, out_dir):
        calls.append(("tts", mapped_script, out_dir))
        audio_path = str(tmp_path / "mock-audio.mp3")
        with open(audio_path, "wb") as audio:
            audio.write(b"mock-audio")
        return {
            "audio_path": audio_path,
            "timings": [{"speaker": "Narrator", "start": 0.0, "end": 1.0}],
        }

    def fake_render_recap(**kwargs):
        calls.append(("render", kwargs))
        output = __import__("pathlib").Path(kwargs["output_path"])
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(b"mock-mp4")
        return str(output)

    monkeypatch.setattr(recap, "run_video_analysis", fake_analysis)
    monkeypatch.setattr(recap, "generate_script", fake_script)
    monkeypatch.setattr(recap, "VoiceMapper", FakeVoiceMapper)
    monkeypatch.setattr(recap, "synthesize_script", fake_tts)
    monkeypatch.setattr(recap, "render_recap", fake_render_recap)

    with TestClient(app) as client:
        response = client.post(
            "/api/recap",
            files={"video": ("sample.mp4", b"fake-video-content", "video/mp4")},
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "queued"
        assert body["job_id"]

        # TestClient waits for the Starlette background task to finish.
        status = client.get(f"/api/recap/{body['job_id']}")
        assert status.status_code == 200
        assert status.json() == {
            "status": "done",
            "result_url": f"/outputs/{body['job_id']}.mp4",
            "error": None,
        }

    assert [call[0] for call in calls] == [
        "analysis", "script", "voice_map", "tts", "render"
    ]


def test_get_unknown_job_returns_404():
    with TestClient(app) as client:
        response = client.get("/api/recap/not-a-real-job-id")
    assert response.status_code == 404


def test_get_known_job_returns_expected_structure():
    job_id = "known-test-job"
    with recap._JOBS_LOCK:
        recap.JOBS[job_id] = {
            "status": "processing",
            "result_url": None,
            "error": None,
        }

    try:
        with TestClient(app) as client:
            response = client.get(f"/api/recap/{job_id}")
        assert response.status_code == 200
        assert response.json() == {
            "status": "processing",
            "result_url": None,
            "error": None,
        }
    finally:
        with recap._JOBS_LOCK:
            recap.JOBS.pop(job_id, None)
