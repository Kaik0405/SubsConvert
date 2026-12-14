# Batch Subtitle Workflows Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extend the subtitle app to batch-process video files through embedded-English-subtitle translation or English-audio transcription.

**Architecture:** A subcommand CLI discovers media in `files/`, dispatches either subtitle extraction or Whisper ASR, translates timed cues with Argos, writes UTF-8 SRT files, and remuxes media with FFmpeg stream-copy. Taskfile exposes `with-subs`, `from-audio`, `install`, and `default` tasks.

**Tech Stack:** Python 3.11, FFprobe/FFmpeg, pysrt, Argos Translate, Whisper Timestamped, Task

**Spec:** `docs/superpowers/specs/2026-12-10-batch-subtitle-workflows-design.md`

## Global Constraints

- Preserve source video and audio without recoding.
- Process every supported video under `files/` in batch workflows.
- Add Spanish SRT files under `output/subtitles/`.
- Add Spanish MKV/media copies under `output/video/`.
- Mark the Spanish subtitle track `spa` and default.
- Preserve timestamps exactly for embedded subtitle extraction.
- Preserve Whisper segment start/end times for audio transcription.
- Continue batch processing after individual file errors and print skipped/failed summaries.

## Review Focus

- Mixed media inventory: supported and unsupported files must not cause false failures. Test discovery against a temp directory.
- Audio extraction: the app must select an explicitly English audio track. Test ffprobe fixture metadata.
- Whisper output shape: missing or malformed segments must not create SRT. Test a complete and malformed result fixture.
- Batch continuation: one failed file must not prevent later files from processing. Test a mixed success/failure batch.
- Remux mapping: original subtitle/audio/video streams must remain unchanged while the Spanish track is appended.

---

### Task 1: Add Batch Discovery and Audio Track Selection Tests

**Files:**
- Create: `tests/test_batch_workflows.py`
- Modify: `translate_subtitles.py`
- Modify: `requirements.txt`

**Interfaces:**
- `discover_videos(input_dir: Path) -> list[Path]`
- `select_english_audio_track(streams: Iterable[dict]) -> AudioTrack`
- `AudioTrack(index: int, language: str, title: str)`
- `process_batch(input_dir: Path, output_dir: Path, mode: str, model: str = "base") -> BatchSummary`

- [ ] **Step 1: Write failing tests for supported discovery and English audio selection.**

```python
def test_discover_videos_is_recursive_and_filters_supported(tmp_path):
    assert [p.name for p in discover_videos(tmp_path)] == ["a.mkv", "b.mp4"]

def test_select_english_audio_track_prefers_language_metadata():
    assert select_english_audio_track(streams).index == 4

def test_select_english_audio_track_rejects_missing_track():
    assert raises AudioTrackError
```

- [ ] **Step 2: Run `python -m pytest tests/test_batch_workflows.py -v`; verify failures are due to missing batch functions.**

- [ ] **Step 3: Implement discovery and English audio selection with a `dataclass` API.**

Discovery is recursive, case-insensitive, sorted by relative path, and excludes files already under `output/`.

- [ ] **Step 4: Run the focused tests and verify pass.**

### Task 2: Add Whisper Result-to-SRT Tests and Audio Workflow

**Files:**
- Modify: `translate_subtitles.py`
- Modify: `requirements.txt`
- Create: `tests/test_audio_workflow.py`

**Interfaces:**
- `extract_english_audio(video: Path, track: AudioTrack, output: Path, ffmpeg: str) -> Path`
- `transcribe_english_audio(audio: Path, model_name: str = "base") -> dict`
- `whisper_segments_to_srt(result: dict, target: Path) -> int`
- `process_from_audio(video: Path, model_name: str = "base") -> tuple[Path, Path]`

- [ ] **Step 1: Write failing tests that construct Whisper JSON and assert exact SRT timestamps and text.**

```python
def test_whisper_segments_to_srt_preserves_segment_times():
    result = {"language": "en", "segments": [{"start": 1.25, "end": 2.75, "text": " Hello "}]}
    assert "00:00:01,250 --> 00:00:02,750" in target.read_text("utf-8")
```

- [ ] **Step 2: Run `python -m pytest tests/test_audio_workflow.py -v`; verify failure is due to missing ASR functions.**

- [ ] **Step 3: Implement FFmpeg 16 kHz mono extraction and Whisper Timestamped SRT generation.**

Whisper Timestamped is loaded with `whisper.load_model(model_name, device="cpu")` and called with `language="en"`, `task="transcribe"`, and `vad=True`.

- [ ] **Step 4: Implement English segment translation and no-recode remux in `process_from_audio`.**

- [ ] **Step 5: Run audio tests and verify pass.**

### Task 3: Add Batch With-Subtitles Workflow and Failure Continuation

**Files:**
- Modify: `translate_subtitles.py`
- Create: `tests/test_batch_processing.py`

**Interfaces:**
- `process_with_subtitles(video: Path) -> tuple[Path, Path]`
- `process_batch(input_dir: Path, output_dir: Path, mode: str, model: str = "base") -> BatchSummary`
- `BatchSummary(successes: int, failures: int, skipped: int)`

- [ ] **Step 1: Write failing batch tests for success, skip, and failure continuation.**

Mock only `process_with_subtitles` and `process_from_audio`; assert the result summary and that processing continues after the middle file raises `SubtitleTrackError`.

- [ ] **Step 2: Run the focused batch tests and verify RED.**

- [ ] **Step 3: Implement `process_batch` using discovered files and mode-specific dispatch.**

Skip files that contain English subtitles in `from-audio` mode. Fail explicit multiple-English-track ambiguity with a clear `--track-index` note.

- [ ] **Step 4: Run full tests and verify pass.**

### Task 4: Add Subcommands and Taskfile

**Files:**
- Modify: `translate_subtitles.py`
- Create: `Taskfile.yml`
- Modify: `requirements.txt`

- [ ] **Step 1: Write/execute a failing CLI help test.**

Assert `python translate_subtitles.py --help` names `with-subs` and `from-audio`.

- [ ] **Step 2: Implement argparse subcommands with `--input-dir`, `--output-dir`, `--model`, and `--track-index`.**

Default input is `files`, default output is `output`, default model is `base`.

- [ ] **Step 3: Create Taskfile tasks `install`, `with-subs`, `from-audio`, and `default` using `python translate_subtitles.py`.**

`task with-subs`; `task from-audio MODEL=base`; `task` runs `with-subs` and then `from-audio` so all files are covered.

- [ ] **Step 4: Run `task --list` and CLI help as verification; pass if all tasks and subcommands appear.**

### Task 5: Verify Real Loki and Finalize Dependencies

**Files:**
- Modify: `requirements.txt`

- [ ] **Step 1: Install `whisper-timestamped` and project requirements.**

- [ ] **Step 2: Run `task with-subs`; verify the Loki output is recreated in `output/video/` and Spanish SRT is present in `output/subtitles/`.**

- [ ] **Step 3: Run `task from-audio MODEL=tiny` only if a second English video fixture without subtitles is available.**

- [ ] **Step 4: Run `python -m pytest -v`, `task --list`, and probe source/output stream codecs; fix all failures before completion.
