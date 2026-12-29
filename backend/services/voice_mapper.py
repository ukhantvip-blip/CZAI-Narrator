"""Map recap characters to the four preset Nara Mini v1 voices."""

from __future__ import annotations

from typing import Any


class VoiceMapper:
    """Assign stable voice and speed settings to narrator and characters."""

    VOICES = {
        "m": ("Ko Banyar", "Htet Myat"),
        "f": ("Shoon", "Thazin"),
    }
    SPEED_VARIANTS = (0.90, 1.00, 1.10, 1.20)

    def __init__(self, narrator_voice: str = "Ko Banyar") -> None:
        self.narrator_voice = narrator_voice
        self._assignments: dict[str, dict[str, Any]] = {}
        self._gender_counts = {"m": 0, "f": 0}

    @staticmethod
    def _normalize_gender(gender: str) -> str:
        value = str(gender).strip().lower()
        if value in {"m", "male"}:
            return "m"
        if value in {"f", "female"}:
            return "f"
        raise ValueError("gender must be 'm'/'male' or 'f'/'female'")

    def assign(self, speaker: str, gender: str) -> dict[str, Any]:
        """Return a stable voice/speed mapping for one speaker."""
        if not isinstance(speaker, str) or not speaker.strip():
            raise ValueError("speaker must be a non-empty string")

        if speaker.strip().casefold() == "narrator":
            return {"voice": self.narrator_voice, "speed": 1.0}

        key = speaker.strip().casefold()
        if key in self._assignments:
            return dict(self._assignments[key])

        normalized_gender = self._normalize_gender(gender)
        gender_index = self._gender_counts[normalized_gender]
        presets = self.VOICES[normalized_gender]
        voice = presets[gender_index % len(presets)]
        self._gender_counts[normalized_gender] += 1

        # The first four unique characters use normal speed. From character
        # five onward, cycle through the configured speed variants.
        character_index = len(self._assignments)
        speed = (
            1.0
            if character_index < len(self.VOICES["m"]) + len(self.VOICES["f"])
            else self.SPEED_VARIANTS[
                (character_index - 4) % len(self.SPEED_VARIANTS)
            ]
        )

        assignment = {"voice": voice, "speed": float(speed)}
        self._assignments[key] = assignment
        return dict(assignment)

    def map_script(self, script: list[dict]) -> list[dict]:
        """Return copied script lines enriched with voice and speed."""
        mapped = []
        for index, line in enumerate(script):
            if not isinstance(line, dict):
                raise ValueError(f"script line {index} must be a dictionary")
            if "speaker" not in line or "gender" not in line:
                raise ValueError(
                    f"script line {index} must contain 'speaker' and 'gender'"
                )
            assignment = self.assign(line["speaker"], line["gender"])
            mapped.append({**line, **assignment})
        return mapped
