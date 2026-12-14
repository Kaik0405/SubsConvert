from pathlib import Path

import pytest

import translate_subtitles

import subprocess
import sys


def test_discover_videos_is_recursive_and_filters_supported(tmp_path):
    (tmp_path / "a.mkv").touch()
    (tmp_path / "b.mp4").touch()
    (tmp_path / "ignored.txt").touch()
    (tmp_path / "nested").mkdir()
    (tmp_path / "nested" / "c.MP4").touch()

    videos = translate_subtitles.discover_videos(tmp_path)

    assert [path.relative_to(tmp_path).as_posix() for path in videos] == [
        "a.mkv",
        "b.mp4",
        "nested/c.MP4",
    ]


def test_discover_videos_excludes_output_directory(tmp_path):
    (tmp_path / "source.mkv").touch()
    (tmp_path / "output").mkdir()
    (tmp_path / "output" / "generated.mkv").touch()

    assert translate_subtitles.discover_videos(tmp_path) == [tmp_path / "source.mkv"]


def test_select_english_audio_track_prefers_language_metadata():
    streams = [
        {"index": 1, "codec_type": "audio", "tags": {"language": "spa"}},
        {"index": 4, "codec_type": "audio", "tags": {"language": "eng", "title": "Original"}},
    ]

    assert translate_subtitles.select_english_audio_track(streams) == (
        translate_subtitles.AudioTrack(index=4, language="eng", title="Original")
    )


def test_select_english_audio_track_rejects_missing_track():
    with pytest.raises(
        translate_subtitles.AudioTrackError,
        match="No English audio track found",
    ):
        translate_subtitles.select_english_audio_track(
            [{"index": 1, "codec_type": "audio", "tags": {"language": "spa"}}]
        )


def test_cli_help_names_batch_subcommands():
    result = subprocess.run(
        [sys.executable, "translate_subtitles.py", "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert "with-subs" in result.stdout
    assert "from-audio" in result.stdout
