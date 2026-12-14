from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import pysrt


ENGLISH_LANGUAGES = {"eng", "en", "en-us", "en_us"}


class SubtitleTrackError(RuntimeError):
    pass


class AudioTrackError(RuntimeError):
    pass


class TranscriptionError(RuntimeError):
    pass


@dataclass(frozen=True)
class BatchSummary:
    successes: int
    failures: int
    skipped: int


ACTIVE_OUTPUT_DIR = Path("output")


@dataclass(frozen=True)
class SubtitleTrack:
    index: int
    language: str
    title: str


@dataclass(frozen=True)
class AudioTrack:
    index: int
    language: str
    title: str


SUPPORTED_VIDEO_EXTENSIONS = {
    ".mkv",
    ".mp4",
    ".mov",
    ".m4v",
    ".webm",
    ".avi",
    ".ts",
}


def discover_videos(input_dir: Path) -> list[Path]:
    input_dir = input_dir.resolve()
    videos: list[Path] = []

    for path in input_dir.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() not in SUPPORTED_VIDEO_EXTENSIONS:
            continue
        try:
            path.relative_to(input_dir / "output")
        except ValueError:
            videos.append(path.resolve())

    return sorted(videos, key=lambda path: path.relative_to(input_dir).as_posix().lower())


def select_english_audio_track(
    streams: Iterable[dict], requested_index: int | None = None
) -> AudioTrack:
    tracks: list[AudioTrack] = []

    for stream in streams:
        if stream.get("codec_type") != "audio":
            continue
        tags = stream.get("tags") or {}
        language = str(tags.get("language") or "").lower()
        title = str(tags.get("title") or "")
        if language in ENGLISH_LANGUAGES:
            tracks.append(
                AudioTrack(
                    index=int(stream["index"]),
                    language=language,
                    title=title,
                )
            )

    if requested_index is not None:
        for track in tracks:
            if track.index == requested_index:
                return track
        raise AudioTrackError(
            f"Audio track index {requested_index} is not an English track"
        )

    if not tracks:
        raise AudioTrackError("No English audio track found")
    if len(tracks) > 1:
        indexes = ", ".join(str(track.index) for track in tracks)
        raise AudioTrackError(
            f"Multiple English audio tracks found: {indexes}. "
            "Use an explicit English audio track index."
        )
    return tracks[0]


def get_ffmpeg_binaries() -> tuple[str, str]:
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if ffmpeg and ffprobe:
        return ffmpeg, ffprobe

    try:
        import static_ffmpeg

        static_ffmpeg.add_paths()
        ffmpeg = shutil.which("ffmpeg")
        ffprobe = shutil.which("ffprobe")
    except Exception:
        pass

    if not ffmpeg or not ffprobe:
        raise RuntimeError(
            "FFmpeg/FFprobe not found. Install them or run: "
            "python -m pip install static-ffmpeg"
        )
    return ffmpeg, ffprobe


def probe_streams(video: Path, ffprobe: str) -> list[dict]:
    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_streams",
            str(video),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout).get("streams", [])


def select_english_track(
    streams: Iterable[dict], requested_index: int | None = None
) -> SubtitleTrack:
    stream_list = list(streams)
    subtitle_tracks: list[SubtitleTrack] = []

    for stream in stream_list:
        if stream.get("codec_type") != "subtitle":
            continue
        tags = stream.get("tags") or {}
        language = str(tags.get("language") or "").lower()
        title = str(tags.get("title") or "")
        if language in ENGLISH_LANGUAGES:
            subtitle_tracks.append(
                SubtitleTrack(
                    index=int(stream["index"]),
                    language=language,
                    title=title,
                )
            )

    if requested_index is not None:
        for track in subtitle_tracks:
            if track.index == requested_index:
                return track
        raise SubtitleTrackError(
            f"Subtitle track index {requested_index} is not an English track"
        )

    if not subtitle_tracks:
        english_audio = any(
            stream.get("codec_type") == "audio"
            and str((stream.get("tags") or {}).get("language") or "").lower()
            in ENGLISH_LANGUAGES
            for stream in stream_list
        )
        unlabelled_subtitles = [
            stream
            for stream in stream_list
            if stream.get("codec_type") == "subtitle"
            and not str((stream.get("tags") or {}).get("language") or "").strip()
        ]
        if english_audio and len(unlabelled_subtitles) == 1:
            stream = unlabelled_subtitles[0]
            tags = stream.get("tags") or {}
            return SubtitleTrack(
                index=int(stream["index"]),
                language="eng",
                title=str(tags.get("title") or ""),
            )
        raise SubtitleTrackError("No English subtitle track found")
    if len(subtitle_tracks) > 1:
        regular_tracks = [
            track
            for track in subtitle_tracks
            if not any(
                marker in track.title.lower()
                for marker in ("sdh", "cc", "hearing", "forced")
            )
        ]
        if regular_tracks:
            return regular_tracks[0]
        return subtitle_tracks[0]
    return subtitle_tracks[0]


def extract_subtitle_track(
    video: Path, track: SubtitleTrack, output: Path, ffmpeg: str
) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-y",
            "-i",
            str(video),
            "-map",
            f"0:{track.index}",
            "-c:s",
            "srt",
            str(output),
        ],
        check=True,
    )
    return output


def extract_english_audio(
    video: Path, track: AudioTrack, output: Path, ffmpeg: str
) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-y",
            "-i",
            str(video),
            "-map",
            f"0:{track.index}",
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-acodec",
            "pcm_s16le",
            str(output),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return output


def seconds_to_srt_timestamp(seconds: float) -> str:
    total_milliseconds = max(0, round(seconds * 1000))
    hours, remainder = divmod(total_milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, milliseconds = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{milliseconds:03d}"


def transcribe_english_audio(
    audio: Path, model_name: str = "base"
) -> dict:
    try:
        import whisper_timestamped as whisper
    except ImportError as exc:
        raise TranscriptionError(
            "Whisper Timestamped is not installed. Run: "
            "python -m pip install whisper-timestamped"
        ) from exc

    model = whisper.load_model(model_name, device="cpu")
    result = whisper.transcribe(
        model,
        str(audio),
        language="en",
        task="transcribe",
        vad=True,
        verbose=None,
    )
    if not isinstance(result, dict):
        raise TranscriptionError("Whisper returned an invalid transcription result")
    return result


def whisper_segments_to_srt(result: dict, target: Path) -> int:
    segments = result.get("segments")
    if not isinstance(segments, list) or not segments:
        raise TranscriptionError("No timed speech segments returned by Whisper")

    subtitles = pysrt.SubRipFile()
    for index, segment in enumerate(segments, start=1):
        if not isinstance(segment, dict):
            raise TranscriptionError("Whisper returned a malformed segment")
        try:
            start = float(segment["start"])
            end = float(segment["end"])
            text = str(segment.get("text") or "").strip()
        except (KeyError, TypeError, ValueError) as exc:
            raise TranscriptionError("Whisper returned incomplete segment timestamps") from exc
        if end < start:
            raise TranscriptionError("Whisper returned an end time before its start time")
        if not text:
            continue

        start_time = pysrt.SubRipTime(milliseconds=round(start * 1000))
        end_time = pysrt.SubRipTime(milliseconds=round(end * 1000))
        subtitles.append(
            pysrt.SubRipItem(
                index=index,
                start=start_time,
                end=end_time,
                text=translate_text(text, None),
            )
        )

    if not subtitles:
        raise TranscriptionError("No timed speech segments returned by Whisper")
    target.parent.mkdir(parents=True, exist_ok=True)
    subtitles.save(str(target), encoding="utf-8")
    return len(subtitles)


def ensure_argos_english_spanish_pair():
    try:
        import argostranslate.package
        import argostranslate.translate
    except ImportError as exc:
        raise RuntimeError(
            "Argos Translate is not installed. Run: "
            "python -m pip install argostranslate"
        ) from exc

    installed_languages = argostranslate.translate.get_installed_languages()
    source = next((language for language in installed_languages if language.code == "en"), None)
    target = next((language for language in installed_languages if language.code == "es"), None)
    if source and target:
        return source, target

    argostranslate.package.update_package_index()
    packages = argostranslate.package.get_available_packages()
    pair = next(
        (
            package
            for package in packages
            if package.from_code == "en" and package.to_code == "es"
        ),
        None,
    )
    if pair is None:
        raise RuntimeError("The Argos English-to-Spanish language package is unavailable")

    print("Downloading the offline English-to-Spanish Argos model...", flush=True)
    archive = pair.download()
    argostranslate.package.install_from_path(archive)

    installed_languages = argostranslate.translate.get_installed_languages()
    source = next((language for language in installed_languages if language.code == "en"), None)
    target = next((language for language in installed_languages if language.code == "es"), None)
    if not source or not target:
        raise RuntimeError("Could not initialize the Argos English-to-Spanish model")
    return source, target


def translate_text(text: str, installed_languages) -> str:
    if installed_languages is None:
        installed_languages = ensure_argos_english_spanish_pair()
    source, target = installed_languages
    translator = source.get_translation(target)
    if translator is None:
        raise RuntimeError("No English-to-Spanish Argos translator is available")
    return translator.translate(text)


def translate_srt(source: Path, target: Path) -> int:
    subtitles = pysrt.open(str(source), encoding="utf-8")
    for index, subtitle in enumerate(subtitles, start=1):
        subtitle.text = translate_text(subtitle.text, None)
        subtitle.index = index

    target.parent.mkdir(parents=True, exist_ok=True)
    subtitles.save(str(target), encoding="utf-8")
    return len(subtitles)


def build_remux_arguments(
    source: Path, srt: Path, target: Path
) -> list[str]:
    subtitle_count = 0
    if source.exists():
        _, ffprobe = get_ffmpeg_binaries()
        subtitle_count = sum(
            1
            for stream in probe_streams(source, ffprobe)
            if stream.get("codec_type") == "subtitle"
        )

    return [
        "-hide_banner",
        "-y",
        "-i",
        str(source),
        "-i",
        str(srt),
        "-map",
        "0",
        "-map",
        "1:0",
        "-c",
        "copy",
        "-c:s",
        "srt",
        "-metadata:s:s:" + str(subtitle_count),
        "language=spa",
        "-metadata:s:s:" + str(subtitle_count),
        "title=Español",
        "-disposition:s:" + str(subtitle_count),
        "default",
        str(target),
    ]


def remux_video(
    video: Path, srt: Path, target: Path, ffmpeg: str
) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [ffmpeg, *build_remux_arguments(video, srt, target)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"FFmpeg remux failed:\n{result.stderr[-4000:]}"
        )


def process_with_subtitles(
    video: Path, track_index: int | None = None
) -> tuple[Path, Path]:
    if not video.exists():
        raise FileNotFoundError(f"Video not found: {video}")

    ffmpeg, ffprobe = get_ffmpeg_binaries()
    streams = probe_streams(video, ffprobe)
    track = select_english_track(streams, track_index)
    print(
        f"Selected English subtitle track {track.index}"
        f"{' (' + track.title + ')' if track.title else ''}",
        flush=True,
    )

    stem = video.stem
    subtitle_output = ACTIVE_OUTPUT_DIR / "subtitles" / f"{stem}.es.srt"
    video_output = ACTIVE_OUTPUT_DIR / "video" / f"{stem}.es.mkv"

    extracted = video.parent / f".{stem}.english.srt"
    extract_subtitle_track(video, track, extracted, ffmpeg)
    cue_count = translate_srt(extracted, subtitle_output)
    print(f"Translated {cue_count} subtitle cues", flush=True)

    remux_video(video, subtitle_output, video_output, ffmpeg)
    extracted.unlink(missing_ok=True)
    print(f"Created subtitle file: {subtitle_output}", flush=True)
    print(f"Created video file: {video_output}", flush=True)
    return subtitle_output, video_output


def process_from_audio(
    video: Path, model_name: str = "base"
) -> tuple[Path, Path]:
    if not video.exists():
        raise FileNotFoundError(f"Video not found: {video}")

    ffmpeg, ffprobe = get_ffmpeg_binaries()
    streams = probe_streams(video, ffprobe)
    track = select_english_audio_track(streams)
    print(
        f"Selected English audio track {track.index}"
        f"{' (' + track.title + ')' if track.title else ''}",
        flush=True,
    )

    stem = video.stem
    subtitle_output = ACTIVE_OUTPUT_DIR / "subtitles" / f"{stem}.es.srt"
    video_output = ACTIVE_OUTPUT_DIR / "video" / f"{stem}.es.mkv"
    temporary_audio = video.parent / f".{stem}.english.wav"

    extract_english_audio(video, track, temporary_audio, ffmpeg)
    try:
        result = transcribe_english_audio(temporary_audio, model_name)
        detected_language = str(result.get("language") or "").lower()
        if detected_language not in {"en", "eng"}:
            raise TranscriptionError(
                f"Whisper detected audio language '{detected_language or 'unknown'}', "
                "not English"
            )
        cue_count = whisper_segments_to_srt(result, subtitle_output)
        print(f"Transcribed and translated {cue_count} dialogue cues", flush=True)
        remux_video(video, subtitle_output, video_output, ffmpeg)
    finally:
        temporary_audio.unlink(missing_ok=True)

    print(f"Created subtitle file: {subtitle_output}", flush=True)
    print(f"Created video file: {video_output}", flush=True)
    return subtitle_output, video_output


process = process_with_subtitles


def process_batch(
    input_dir: Path,
    output_dir: Path,
    mode: str,
    model: str = "base",
    track_index: int | None = None,
) -> BatchSummary:
    global ACTIVE_OUTPUT_DIR

    if mode not in {"with-subs", "from-audio"}:
        raise ValueError("mode must be 'with-subs' or 'from-audio'")

    ACTIVE_OUTPUT_DIR = output_dir.resolve()
    successes = 0
    failures = 0
    skipped = 0

    for video in discover_videos(input_dir):
        try:
            if mode == "with-subs":
                if track_index is None:
                    process_with_subtitles(video)
                else:
                    process_with_subtitles(video, track_index)
            else:
                _, ffprobe = get_ffmpeg_binaries()
                streams = probe_streams(video, ffprobe)
                try:
                    select_english_track(streams)
                except SubtitleTrackError as exc:
                    if "Multiple English subtitle tracks" in str(exc):
                        print(
                            f"Skipped {video.name}: {exc}",
                            file=sys.stderr,
                        )
                        skipped += 1
                        continue
                else:
                    print(f"Skipping {video.name}: embedded English subtitle found", flush=True)
                    skipped += 1
                    continue
                process_from_audio(video, model)
            successes += 1
            print(f"Processed {video.name}", flush=True)
        except (SubtitleTrackError, AudioTrackError, TranscriptionError, RuntimeError, FileNotFoundError, subprocess.CalledProcessError) as exc:
            if isinstance(exc, AudioTrackError):
                skipped += 1
                print(f"Skipped {video.name}: {exc}", flush=True)
            elif isinstance(exc, SubtitleTrackError) and "No English subtitle track found" in str(exc):
                skipped += 1
                print(f"Skipped {video.name}: {exc}", flush=True)
            else:
                failures += 1
                print(f"Failed {video.name}: {exc}", file=sys.stderr)

    return BatchSummary(
        successes=successes,
        failures=failures,
        skipped=skipped,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract, transcribe, translate, and remux English dialogue as Spanish."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    with_subs = subparsers.add_parser(
        "with-subs",
        help="Translate embedded English subtitle tracks",
    )
    with_subs.add_argument("--input-dir", type=Path, default=Path("files"))
    with_subs.add_argument("--output-dir", type=Path, default=Path("output"))
    with_subs.add_argument(
        "--track-index",
        type=int,
        default=None,
        help="ffprobe subtitle stream index when several English tracks exist",
    )

    from_audio = subparsers.add_parser(
        "from-audio",
        help="Transcribe timed English dialogue from audio",
    )
    from_audio.add_argument("--input-dir", type=Path, default=Path("files"))
    from_audio.add_argument("--output-dir", type=Path, default=Path("output"))
    from_audio.add_argument("--model", default="base")

    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        if args.command == "with-subs":
            summary = process_batch(
                args.input_dir.resolve(),
                args.output_dir.resolve(),
                mode="with-subs",
                track_index=args.track_index,
            )
        else:
            summary = process_batch(
                args.input_dir.resolve(),
                args.output_dir.resolve(),
                mode="from-audio",
                model=args.model,
            )
        print(
            "Summary: "
            f"{summary.successes} processed, "
            f"{summary.failures} failed, "
            f"{summary.skipped} skipped",
            flush=True,
        )
        return 0
    except (FileNotFoundError, RuntimeError, SubtitleTrackError, subprocess.CalledProcessError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
