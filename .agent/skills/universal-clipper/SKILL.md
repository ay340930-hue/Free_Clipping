---
name: universal-clipper
description: End-to-end autonomous pipeline to ingest YouTube videos, livestreams, or local files, detect high-retention viral hooks, apply smooth AI subject tracking, burn word-by-word karaoke captions, and export 1080x1920 Shorts.
---

# Universal Video Clipper & Shorts Engine

This skill autonomously converts long-form video (YouTube URLs, VODs, livestreams, gaming, podcasts, and local video files) into high-retention, production-grade 9:16 vertical Shorts and Reels with smooth AI subject tracking and synchronized viral karaoke captions.

## Prerequisites & Environment
All operations must execute using the workspace virtual environment:
- **Windows**: `.\.venv\Scripts\python.exe`
- **Unix**: `./.venv/bin/python`

Required workspace directories:
- `temp_work/`: Ephemeral directory for raw video, audio, and transcript cache.
- `final_clips/`: Production output directory for completed 1080x1920 MP4 Shorts.
- `scripts/`: Modular backend Python scripts.

---

## Autonomous Execution Workflow

### Step 1: Ingestion
Run `scripts/ingest.py` to pull media from the specified URL or local file path into `temp_work/`:
```powershell
.\.venv\Scripts\python.exe scripts/ingest.py --input "<URL_OR_PATH>" --output-dir ./temp_work --json-out ./temp_work/ingest_metadata.json
```
- Fetches the highest-quality stream up to 1080p and merges it with pristine audio.
- Leverages modern extractor arguments (`youtube:player_client=android,web`) with automated exponential backoff to eliminate 403 or throttling blocks.

### Step 2: Word-Level Transcription & Viral Hook Scoring
Run `scripts/transcribe.py` followed by `scripts/viral_selector.py`:
```powershell
# Transcription with word-level timestamps (CUDA GPU accelerated with CPU int8 fallback)
.\.venv\Scripts\python.exe scripts/transcribe.py --input ./temp_work/<VIDEO_ID>.mp4 --output-json ./temp_work/transcript.json

# Identify high-retention segments (25s - 55s) with strong 3-second hooks
.\.venv\Scripts\python.exe scripts/viral_selector.py --transcript ./temp_work/transcript.json --output-json ./temp_work/selected_clips.json --min-dur 25 --max-dur 55 --count 3
```
- Scans for punchy opening questions, curiosity triggers, emotional climaxes, and debate shifts.
- Strictly aligns boundaries to clean sentence completions (periods, question marks, pauses).

### Step 3: Smart 9:16 Cropping & AI Subject Tracking
For each selected viral segment:
```powershell
.\.venv\Scripts\python.exe scripts/smart_crop.py --input ./temp_work/<VIDEO_ID>.mp4 --output ./temp_work/crop_clip_1.mp4 --start <START_SEC> --end <END_SEC> --fps 60 --mode auto
```
- MediaPipe / OpenCV face and subject tracker with an Exponential Moving Average (EMA) smoothing filter to guarantee zero camera pan jitter.
- Automatically transitions to a 1080x1920 blurred-background pillarbox layout when no face is detected for > 1.5 seconds (gameplay or B-roll).

### Step 4: Viral Karaoke Caption Generation & Export
Generate and burn `.ass` subtitles with active word highlighting:
```powershell
.\.venv\Scripts\python.exe scripts/render_captions.py --video ./temp_work/crop_clip_1.mp4 --transcript ./temp_work/transcript.json --output ./final_clips/clip_1.mp4 --start <START_SEC> --end <END_SEC> --fps 60
```
- 2–4 words per phrase in heavy bold sans-serif font (Arial Black).
- Thick black stroke (`Outline=7`) and shadow to ensure high contrast over any background.
- Active spoken word highlighted in `#FFD700` golden yellow.
- Positioned at `Alignment=2` with bottom margin `MarginV=280` to stay strictly within the YouTube Shorts safe zone (avoiding UI icons and titles).
- Encoded with `libx264`, `CRF 20`, `AAC 192k` at 60 FPS for 0ms audio-video sync.

### Step 5: Verification & Ephemeral Cleanup
1. Verify each output file in `final_clips/` exists, has a non-zero file size, and contains valid video/audio streams.
2. Wipe temporary staging files from `temp_work/`:
```powershell
Remove-Item -Path .\temp_work\* -Recurse -Force
```

### One-Command Pipeline Alternative
Execute the entire pipeline in a single command using `scripts/pipeline.py`:
```powershell
.\.venv\Scripts\python.exe scripts/pipeline.py --input "<URL_OR_PATH>" --count 3 --min-dur 25 --max-dur 55 --mode auto --fps 60
```

