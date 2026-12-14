from pathlib import Path

import pytest

import translate_subtitles


def test_whisper_segments_to_srt_preserves_segment_times(tmp_path, monkeypatch):
    target = tmp_path / "audio.es.srt"
    result = {
        "language": "en",
        "segments": [
            {"start": 1.25, "end": 2.75, "text": " Hello from Loki "},
            {"start": 4.0, "end": 5.125, "text": "This is a test."},
        ],
    }
    monkeypatch.setattr(
        translate_subtitles,
        "translate_text",
        lambda text, languages: {"Hello from Loki": "Hola desde Loki", "This is a test.": "Esto es una prueba."}[text.strip()],
    )

    assert translate_subtitles.whisper_segments_to_srt(result, target) == 2
    content = target.read_text(encoding="utf-8")
    assert "00:00:01,250 --> 00:00:02,750" in content
    assert "Hola desde Loki" in content
    assert "00:00:04,000 --> 00:00:05,125" in content


def test_whisper_segments_to_srt_rejects_malformed_result(tmp_path):
    target = tmp_path / "audio.es.srt"

    with pytest.raises(
        translate_subtitles.TranscriptionError,
        match="No timed speech segments",
    ):
        translate_subtitles.whisper_segments_to_srt(
            {"language": "en", "segments": []},
            target,
        )


def test_seconds_to_srt_timestamp():
    assert translate_subtitles.seconds_to_srt_timestamp(3661.234) == "01:01:01,234"
