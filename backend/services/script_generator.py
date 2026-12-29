"""Generate a structured Burmese movie recap script with Gemini."""

import json
import math
import os
import re
from pathlib import Path

import google.generativeai as genai


PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "recap_script.txt"
REQUIRED_KEYS = {"speaker", "gender", "start", "end", "text"}


def _validate_script(data: object) -> list[dict]:
    if not isinstance(data, list):
        raise ValueError("Gemini response must be a JSON array")

    for index, item in enumerate(data):
        if not isinstance(item, dict):
            raise ValueError(f"Script item at index {index} must be a JSON object")

        missing = REQUIRED_KEYS.difference(item)
        if missing:
            missing_text = ", ".join(sorted(missing))
            raise ValueError(
                f"Script item at index {index} is missing required keys: {missing_text}"
            )

        if not isinstance(item["speaker"], str):
            raise ValueError(f"Script item at index {index}: speaker must be a string")
        if item["gender"] not in ("m", "f"):
            raise ValueError(f"Script item at index {index}: gender must be 'm' or 'f'")
        if (
            isinstance(item["start"], bool)
            or not isinstance(item["start"], (int, float))
            or not math.isfinite(item["start"])
        ):
            raise ValueError(f"Script item at index {index}: start must be a finite number")
        if (
            isinstance(item["end"], bool)
            or not isinstance(item["end"], (int, float))
            or not math.isfinite(item["end"])
        ):
            raise ValueError(f"Script item at index {index}: end must be a finite number")
        if item["end"] <= item["start"]:
            raise ValueError(f"Script item at index {index}: end must be greater than start")
        if not isinstance(item["text"], str):
            raise ValueError(f"Script item at index {index}: text must be a string")

    return data


def generate_script(transcript: list, scenes: list) -> list[dict]:
    """Generate recap items from transcript segments and detected scenes.

    The Gemini API is contacted only when this function is called.
    """
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY environment variable is required")

    model_name = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
    prompt_template = PROMPT_PATH.read_text(encoding="utf-8")
    prompt = (
        prompt_template
        .replace("{{TRANSCRIPT}}", json.dumps(transcript, ensure_ascii=False))
        .replace("{{SCENES}}", json.dumps(scenes, ensure_ascii=False))
    )

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(model_name)
    response = model.generate_content(prompt)
    response_text = response.text or ""

    # Accept either raw JSON or a single Markdown JSON code fence.
    cleaned = re.sub(
        r"^\s*```(?:json)?\s*|\s*```\s*$",
        "",
        response_text,
        flags=re.IGNORECASE,
    ).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ValueError("Gemini response is not valid JSON") from exc

    return _validate_script(parsed)
