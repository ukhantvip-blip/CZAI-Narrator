import json
from types import SimpleNamespace

import pytest

from backend.services import script_generator


VALID_ITEM = {
    "speaker": "Narrator",
    "gender": "m",
    "start": 0.0,
    "end": 4.0,
    "text": "ဇာတ်လမ်းအစမှာ အဓိကဇာတ်ကောင်ကို မိတ်ဆက်ပေးထားပါတယ်။",
}


def mock_gemini(monkeypatch, response_text):
    calls = {}

    class FakeModel:
        def __init__(self, model_name):
            calls["model_name"] = model_name

        def generate_content(self, prompt):
            calls["prompt"] = prompt
            return SimpleNamespace(text=response_text)

    monkeypatch.setenv("GEMINI_API_KEY", "offline-test-key")
    monkeypatch.setattr(script_generator.genai, "configure", lambda **kwargs: None)
    monkeypatch.setattr(script_generator.genai, "GenerativeModel", FakeModel)
    return calls


def test_generate_script_parses_valid_json(monkeypatch):
    expected = [VALID_ITEM]
    calls = mock_gemini(monkeypatch, json.dumps(expected, ensure_ascii=False))
    result = script_generator.generate_script(
        [{"speaker": "SPEAKER_00", "text": "Hello", "start": 0, "end": 2}],
        [{"start": 0, "end": 4}],
    )

    assert result == expected
    assert calls["model_name"] == "gemini-3.8-flash"
    assert "SPEAKER_00" in calls["prompt"]
    assert '"start": 0' in calls["prompt"]


def test_generate_script_strips_json_fence(monkeypatch):
    expected = [VALID_ITEM]
    response = " ```json\n" + json.dumps(expected, ensure_ascii=False) + "\n``` "
    mock_gemini(monkeypatch, response)

    assert script_generator.generate_script([], []) == expected


def test_generate_script_rejects_invalid_json(monkeypatch):
    mock_gemini(monkeypatch, "this is not JSON")

    with pytest.raises(ValueError, match="not valid JSON"):
        script_generator.generate_script([], [])


def test_generate_script_rejects_missing_required_keys(monkeypatch):
    mock_gemini(monkeypatch, '[{"speaker": "Narrator", "text": "မင်္ဂလာပါ"}]')

    with pytest.raises(ValueError, match="missing required keys"):
        script_generator.generate_script([], [])


def test_generate_script_requires_api_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        script_generator.generate_script([], [])
