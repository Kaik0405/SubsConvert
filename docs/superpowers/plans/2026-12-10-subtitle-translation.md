# Subtitle Translation and Remux Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Translate the English subtitle track embedded in the Loki MKV into a Spanish SRT and remux it into a new MKV without recoding the video or audio.

**Architecture:** A standalone Python CLI in the project root validates the input, locates ffmpeg/ffprobe, extracts the English subtitle track selected by language metadata, translates each subtitle cue through an offline Argos Translate model, writes a UTF-8 SRT, and invokes ffmpeg for a copy-stream remux. Temporary files are isolated and cleaned after a successful remux.

**Tech Stack:** Python 3.11, FFmpeg/FFprobe, pysrt, Argos Translate

**Spec:** [Approved design from the 2026-12-10 conversation]

## Global Constraints

- Preserve the original MKV and do not recode video or audio streams.
- Keep original subtitle timing exactly unchanged in the translated SRT.
- Produce a separate Spanish SRT under `output/subtitles/`.
- Produce a remuxed MKV under `output/video/` with Spanish as a default subtitle track.
- Extract only English subtitle metadata from the source; never translate an unrelated track.
- Use an offline model after its one-time download; do not send subtitle text to an external translation API.
- Add no project dependencies beyond `pysrt`, `argostranslate`, and `static-ffmpeg`.

## Review Focus

- Missing or multiple subtitle tracks: select the English track unambiguously or fail with the available track map. Test by mocking ffprobe JSON with zero, one, and multiple English tracks.
- Translation failure or interrupted model download: leave no false-success output and report the failed step. Test by mocking Argos with a missing or unavailable language pair.
- Existing output files: replace only the generated files for the selected input and preserve unrelated files. Test with a second run.
- Cue formatting and timing: preserve cue numbering, timestamps, HTML formatting where supported, and exact line breaks. Test with a representative three-cue SRT.
- Remux stream mapping: preserve all original streams and add the Spanish SRT without changing codecs. Test by constructing the expected ffmpeg argument list.

---

### Task 1: Add Project Script and Automated Tests

**Files:**
- Create: `translate_subtitles.py`
- Create: `tests/test_translate_subtitles.py`
- Create: `requirements.txt`

**Interfaces:**
- Consumes: source MKV path and optional `--track` integer.
- Produces: `SubtitleTrack(index: int, language: str, title: str)`, `extract_subtitle_track(video, track, output, ffmpeg) -> Path`, `translate_srt(source, target) -> int`, `remux_video(video, srt, target, ffmpeg) -> None`.
- CLI: `python translate_subtitles.py "files\..." --track-index ?`

- [ ] **Step 1: Write failing tests for English track selection, cue timing preservation, and ffmpeg argument construction.**

Test names and assertions:

```python
def test_select_english_track_prefers_explicit_language():
    assert select_english_track([...]) == SubtitleTrack(index=3, language="eng", title="English")

def test_translate_srt_preserves_timestamps(monkeypatch, tmp_path):
    source.write_text("1\n00:00:01,000 --> 00:00:02,500\nHello\n")
    monkeypatch.setattr(argostranslate.translate, "translate", lambda text, from_lang, to_lang: "Hola")
    assert translate_srt(source, target) == 1
    assert "00:00:01,000 --> 00:00:02,500" in target.read_text("utf-8")

def test_build_remux_arguments_preserves_streams():
    args = build_remux_arguments(source, srt, target)
    assert args[args.index("-map") + 1] == "0"
    assert "-c" in args and "copy" in args
    assert "-c:s" in args and "srt" in args
```

- [ ] **Step 2: Add fixture-based tests for zero and ambiguous English subtitle tracks.**

Assert `select_english_track([])` raises `SubtitleTrackError("No English subtitle track found")`; multiple English tracks raise `SubtitleTrackError` listing all indexes unless `--track-index` disambiguates explicitly.

- [ ] **Step 3: Run `python -m pytest -v`; verify the tests fail because implementation modules or functions do not exist.**

- [ ] **Step 4: Implement `SubtitleTrack`, `SubtitleTrackError`, `select_english_track`, and `build_remux_arguments` in `translate_subtitles.py`.**

Track selection accepts ffprobe JSON and matches `language` values `eng`, `en`, `en-US`, or `en_US` case-insensitively. Prefer a track with that language over title-only matches. Ambiguity requires an explicit track index.

- [ ] **Step 5: Implement extraction, translation, remux, dependency bootstrap, and CLI parsing in `translate_subtitles.py`.**

Create `output/subtitles` and `output/video`; call static-ffmpeg only when ffmpeg/ffprobe are absent from `PATH`; install requirements with `pip`; report progress to stdout and errors to stderr.

- [ ] **Step 6: Add `pysrt`, `argostranslate`, and `static-ffmpeg` with exact package names to `requirements.txt`.**

- [ ] **Step 7: Run `python -m pytest -v`; verify all Task 1 tests pass.**

### Task 2: Process the Loki MKV

**Files:**
- Modify: `translate_subtitles.py`
- Create: `output/subtitles/`
- Create: `output/video/`

**Interfaces:**
- Consumes: `files\Loki.S02E02.Breaking.Brad.HQ.1080p.DSNP.WEB.DL.HEVC.Mult.mkv`
- Produces: `output/subtitles/Loki.S02E02.Breaking.Brad.HQ.1080p.DSNP.WEB.DL.HEVC.Mult.es.srt`
- Produces: `output/video/Loki.S02E02.Breaking.Brad.HQ.1080p.DSNP.WEB.DL.HEVC.Mult.es.mkv`

- [ ] **Step 1: Install project dependencies with `python -m pip install -r requirements.txt`.**

- [ ] **Step 2: Run `python translate_subtitles.py "files\Loki.S02E02.Breaking.Brad.HQ.1080p.DSNP.WEB.DL.HEVC.Mult.mkv"` and allow it to download or locate the English-to-Spanish Argos model once.**

- [ ] **Step 3: If the CLI reports multiple English tracks, rerun with the exact `--track-index` reported by ffprobe.**

- [ ] **Step 4: Verify the Spanish SRT exists, is valid UTF-8, contains retained timestamp lines, and has Spanish text.**

Command: `python -c "from pathlib import Path; p=Path(r'output/subtitles/Loki.S02E02.Breaking.Brad.HQ.1080p.DSNP.WEB.DL.HEVC.Mult.es.srt'); s=p.read_text('utf-8'); print(p.exists(), len(s), sum(1 for l in s.splitlines() if '-->' in l)); assert p.exists() and '-->' in s"`

- [ ] **Step 5: Probe the output MKV and verify at least one subtitle track is tagged `spa`, its codec is `subrip`, and video/audio codec types remain present.**

Command: `python -c "from translate_subtitles import get_ffmpeg_binaries; import subprocess, json; ffmpeg,ffprobe=get_ffmpeg_binaries(); r=subprocess.run([ffprobe,'-v','error','-of','json','-show_streams','output/video/Loki.S02E02.Breaking.Brad.HQ.1080p.DSNP.WEB.DL.HEVC.Mult.es.mkv'],capture_output=True,text=True,check=True); d=json.loads(r.stdout); print([(s['codec_type'],s.get('codec_name'),s.get('tags',{}).get('language')) for s in d['streams']])"`

- [ ] **Step 6: Compare source and output subtitle-free stream counts and durations; the output should retain the source video/audio stream codecs and container duration.**

Run the probe command for source and output and assert that the count and codec names of all non-subtitle streams are unchanged.
