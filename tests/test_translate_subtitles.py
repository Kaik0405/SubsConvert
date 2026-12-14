from pathlib import Path

import pytest

import translate_subtitles


def test_select_english_track_prefers_explicit_language():
    streams = [
        {"index": 1, "codec_type": "subtitle", "tags": {"language": "eng", "title": "English"}},
    ]
    track = translate_subtitles.select_english_track(streams)
    assert track == translate_subtitles.SubtitleTrack(
        index=1, language="eng", title="English"
    )


def test_translate_srt_preserves_timestamps(monkeypatch, tmp_path):
    source = tmp_path / "source.srt"
    target = tmp_path / "spanish.srt"
    source.write_text(
        "1\n00:00:01,000 --> 00:00:02,500\nHello\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        translate_subtitles,
        "translate_text",
        lambda text, installed_languages: "Hola",
    )
    assert translate_subtitles.translate_srt(source, target) == 1
    translated = target.read_text(encoding="utf-8")
    assert "00:00:01,000 --> 00:00:02,500" in translated
    assert "Hola" in translated


def test_build_remux_arguments_preserves_streams(tmp_path):
    source = tmp_path / "source.mkv"
    srt = tmp_path / "spanish.srt"
    target = tmp_path / "output.mkv"
    args = translate_subtitles.build_remux_arguments(source, srt, target)
    assert args[args.index("-map") + 1] == "0"
    assert "-c" in args and "copy" in args
    assert "-c:s" in args and "srt" in args
    assert "-metadata:s:s:0" in args
    assert "language=spa" in args
    assert args[-1] == str(target)


def test_select_english_track_rejects_missing_track():
    with pytest.raises(
        translate_subtitles.SubtitleTrackError,
        match="No English subtitle track found",
    ):
        translate_subtitles.select_english_track([])


def test_select_english_track_prefers_lowest_regular_track():
    streams = [
        {"index": 2, "codec_type": "subtitle", "tags": {"language": "eng"}},
        {"index": 5, "codec_type": "subtitle", "tags": {"language": "en"}},
    ]
    track = translate_subtitles.select_english_track(streams)
    assert track.index == 2


def test_select_english_track_accepts_explicit_index_for_ambiguous_tracks():
    streams = [
        {"index": 2, "codec_type": "subtitle", "tags": {"language": "eng"}},
        {"index": 5, "codec_type": "subtitle", "tags": {"language": "en"}},
    ]
    track = translate_subtitles.select_english_track(streams, requested_index=5)
    assert track.index == 5


def test_build_remux_arguments_preserve_existing_subtitles(monkeypatch, tmp_path):
    source = tmp_path / "source.mkv"
    source.touch()
    srt = tmp_path / "spanish.srt"
    target = tmp_path / "output.mkv"
    monkeypatch.setattr(
        translate_subtitles,
        "probe_streams",
        lambda video, ffprobe: [
            {"codec_type": "video", "index": 0},
            {"codec_type": "subtitle", "index": 3},
            {"codec_type": "subtitle", "index": 4},
        ],
    )
    args = translate_subtitles.build_remux_arguments(source, srt, target)
    assert "-map" in args
    assert "1:0" in args
    assert "-0:s" not in args
    assert "-metadata:s:s:2" in args


def test_select_english_track_prefers_regular_track_over_sdh():
    streams = [
        {"index": 2, "codec_type": "subtitle", "tags": {"language": "eng"}},
        {"index": 3, "codec_type": "subtitle", "tags": {"language": "eng", "title": "SDH"}},
    ]

    track = translate_subtitles.select_english_track(streams)

    assert track.index == 2


def test_select_english_track_infers_single_unlabelled_track_with_english_audio():
    streams = [
        {"index": 4, "codec_type": "audio", "tags": {"language": "eng"}},
        {"index": 5, "codec_type": "subtitle", "tags": {"title": "English"}},
    ]

    track = translate_subtitles.select_english_track(streams)

    assert track.index == 5
