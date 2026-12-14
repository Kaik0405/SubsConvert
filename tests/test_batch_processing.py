from pathlib import Path

import pytest

import translate_subtitles


def test_process_batch_continues_after_with_subtitle_failure(monkeypatch, tmp_path):
    (tmp_path / "a.mkv").touch()
    (tmp_path / "b.mp4").touch()
    (tmp_path / "c.mkv").touch()
    calls = []

    def process_one(video):
        calls.append(video.name)
        if video.name == "b.mp4":
            raise translate_subtitles.SubtitleTrackError("No English subtitle track found")
        return (tmp_path / f"{video.stem}.srt", tmp_path / f"{video.stem}.mkv")

    monkeypatch.setattr(translate_subtitles, "process_with_subtitles", process_one)

    summary = translate_subtitles.process_batch(
        tmp_path,
        tmp_path / "output",
        mode="with-subs",
    )

    assert calls == ["a.mkv", "b.mp4", "c.mkv"]
    assert summary.successes == 2
    assert summary.failures == 0
    assert summary.skipped == 1


def test_process_batch_with_subtitles_skips_unsupported(monkeypatch, tmp_path):
    (tmp_path / "movie.txt").touch()
    monkeypatch.setattr(
        translate_subtitles,
        "process_with_subtitles",
        lambda video: pytest.fail("unsupported file must not be dispatched"),
    )

    summary = translate_subtitles.process_batch(
        tmp_path,
        tmp_path / "output",
        mode="with-subs",
    )

    assert summary.successes == 0
    assert summary.failures == 0


def test_process_batch_counts_missing_subtitles_as_skipped(monkeypatch, tmp_path):
    (tmp_path / "movie.mkv").touch()
    monkeypatch.setattr(
        translate_subtitles,
        "process_with_subtitles",
        lambda video: (_ for _ in ()).throw(
            translate_subtitles.SubtitleTrackError("No English subtitle track found")
        ),
    )

    summary = translate_subtitles.process_batch(
        tmp_path,
        tmp_path / "output",
        mode="with-subs",
    )

    assert summary.successes == 0
    assert summary.failures == 0
    assert summary.skipped == 1
