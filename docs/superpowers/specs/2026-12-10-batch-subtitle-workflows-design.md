# Batch Subtitle Workflows Design

## Intent

Process every supported video in `files/` into `output/`, using one of two workflows:

- `with-subs`: translate an embedded English subtitle track into Spanish.
- `from-audio`: transcribe English dialogue from an English audio track and translate the timed dialogue into Spanish when the video has no usable English subtitles.

## Goals

- Process multiple files in one Taskfile command.
- Preserve original media streams and container duration.
- Add a Spanish subtitle track marked `spa` and default.
- Preserve separate `.srt` output in `output/subtitles/`.
- Maintain synchronization using original subtitle timestamps or Whisper segment timestamps.

## Non-goals

- Real-time translation.
- Speaker diarization.
- Generating Spanish audio.
- Translating existing non-English subtitle tracks.

## Constraints

- Source files remain unchanged.
- No video or audio stream is recoded.
- Translation is performed locally with Argos Translate.
- ASR is performed locally with Whisper Timestamped.
- `with-subs` processes only videos with an English subtitle track.
- `from-audio` processes only videos whose English audio track can be identified and which have no English subtitle track.
- The default Whisper model is `base`; users may override it.
- Taskfile commands run on Windows and use the Python interpreter from the active environment.

## Approved Approach

Use a Python CLI with subcommands:

- `python translate_subtitles.py with-subs [--input-dir files --output-dir output]`
- `python translate_subtitles.py from-audio [--input-dir files --output-dir output --model base]`

The batch processor discovers `.mkv`, `.mp4`, `.mov`, `.m4v`, `.webm`, `.avi`, and `.ts` files. It continues after individual file failures and prints a final summary.

For `with-subs`, the app selects one English track. If exactly one exists, it is used. If several exist, the FFprobe indexes are reported and the file is skipped unless an explicit per-file/CLI track option is added.

For `from-audio`, the app detects an English audio track by language metadata or `eng/en/en-US/en_US`. If none is identifiable, it skips the file. It extracts that track to a temporary 16 kHz mono WAV, runs Whisper Timestamped with `language="en"`, and converts Whisper segments to SRT cues. It translates each segment, preserving segment start/end timestamps.
