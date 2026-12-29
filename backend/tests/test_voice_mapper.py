"""Offline tests for Nara character-to-voice mapping."""

import pytest

from backend.services.voice_mapper import VoiceMapper


def test_narrator_is_handled_separately_and_case_insensitively():
    mapper = VoiceMapper(narrator_voice="Thazin")

    assert mapper.assign("Narrator", "m") == {
        "voice": "Thazin",
        "speed": 1.0,
    }
    assert mapper.assign("nArRaToR", "f") == {
        "voice": "Thazin",
        "speed": 1.0,
    }


def test_two_male_speakers_get_different_preset_voices():
    mapper = VoiceMapper()

    assert mapper.assign("Ko Character", "m") == {
        "voice": "Ko Banyar",
        "speed": 1.0,
    }
    assert mapper.assign("Aung Character", "male") == {
        "voice": "Htet Myat",
        "speed": 1.0,
    }


def test_two_female_speakers_get_different_preset_voices():
    mapper = VoiceMapper()

    assert mapper.assign("May Character", "f") == {
        "voice": "Shoon",
        "speed": 1.0,
    }
    assert mapper.assign("Su Character", "female") == {
        "voice": "Thazin",
        "speed": 1.0,
    }


def test_fifth_character_uses_a_speed_variant():
    mapper = VoiceMapper()
    mapper.assign("Male 1", "m")
    mapper.assign("Male 2", "m")
    mapper.assign("Female 1", "f")
    mapper.assign("Female 2", "f")

    fifth = mapper.assign("Male 3", "m")

    assert fifth["voice"] == "Ko Banyar"
    assert fifth["speed"] == 0.90
    assert fifth["speed"] in VoiceMapper.SPEED_VARIANTS


def test_same_speaker_is_idempotent_and_map_script_preserves_fields():
    mapper = VoiceMapper()
    first = mapper.assign("Aung", "m")
    second = mapper.assign("Aung", "m")
    assert first == second

    script = [
        {
            "speaker": "Aung",
            "gender": "m",
            "start": 1.0,
            "end": 2.0,
            "text": "မင်္ဂလာပါ",
        },
        {
            "speaker": "Narrator",
            "gender": "m",
            "start": 2.0,
            "end": 3.0,
            "text": "ဇာတ်လမ်းစတင်သည်",
        },
    ]
    mapped = mapper.map_script(script)

    assert mapped[0]["voice"] == first["voice"]
    assert mapped[0]["speed"] == first["speed"]
    assert mapped[0]["text"] == script[0]["text"]
    assert mapped[1]["voice"] == "Ko Banyar"
    assert mapped[1]["speed"] == 1.0
    assert "voice" not in script[0]
