import os
import sys
import argparse
import json
import secrets
import shutil
import subprocess
from collections import deque


def _run_step(cmd: list, step_label: str):
    """Runs a pipeline subprocess while streaming logs and surfacing clean error messages."""
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    recent_lines = deque(maxlen=40)
    if proc.stdout is not None:
        for line in proc.stdout:
            print(line, end="")
            stripped = line.strip()
            if stripped:
                recent_lines.append(stripped)

    return_code = proc.wait()
    if return_code != 0:
        for line in reversed(recent_lines):
            if line.startswith("RuntimeError:"):
                raise RuntimeError(line[len("RuntimeError:"):].strip())
        for line in reversed(recent_lines):
            if line.startswith("ERROR:"):
                raise RuntimeError(line[len("ERROR:"):].strip())
        raise RuntimeError(f"{step_label} failed (exit code {return_code}).")

def run_pipeline(url_or_path: str, count: int = 3, min_dur: float = 25.0, max_dur: float = 55.0,
                 framing_mode: str = "auto", fps: int = 60, scan_duration: float = 1200.0, cleanup: bool = True):
    """
    Executes the autonomous vertical video clipping pipeline end-to-end:
    1. Ingests video from URL/local path into temp_work/
    2. Extracts word-level transcript
    3. Identifies highest-retention viral moments
    4. Smart crops to 1080x1920 (AI face tracking / blurred pillarbox)
    5. Burns viral karaoke subtitles with safe margin
    6. Verifies outputs and cleans up temp_work/
    """
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    temp_root = os.path.join(base_dir, "temp_work")
    job_id = secrets.token_hex(6)
    temp_dir = os.path.join(temp_root, f"job_{job_id}")
    final_dir = os.path.join(base_dir, "final_clips")
    scripts_dir = os.path.join(base_dir, "scripts")

    os.makedirs(temp_dir, exist_ok=True)
    os.makedirs(final_dir, exist_ok=True)

    # Ensure .venv/Scripts (Windows) and .venv/bin (Linux) are in PATH
    for candidate in (os.path.join(sys.prefix, "Scripts"), os.path.join(sys.prefix, "bin")):
        if os.path.isdir(candidate) and candidate not in os.environ.get("PATH", ""):
            os.environ["PATH"] = candidate + os.pathsep + os.environ.get("PATH", "")

    python_exe = sys.executable

    print("\n" + "="*60)
    print("🚀 STARTING UNIVERSAL CLIPPER PIPELINE")
    print("="*60)

    try:
        # 1. INGEST
        print("\n[Step 1/5] Ingesting media source...")
        ingest_script = os.path.join(scripts_dir, "ingest.py")
        ingest_meta = os.path.join(temp_dir, "ingest_metadata.json")
        _run_step([
            python_exe, ingest_script,
            "--input", url_or_path,
            "--output-dir", temp_dir,
            "--json-out", ingest_meta
        ], "Media ingestion")

        with open(ingest_meta, "r", encoding="utf-8") as f:
            meta = json.load(f)
        video_path = meta["video_path"]
        sub_fallback = meta.get("subtitle_file")
        print(f"Media Ingested: {video_path}")

        # 2. TRANSCRIBE
        print("\n[Step 2/5] Running word-level transcription...")
        transcribe_script = os.path.join(scripts_dir, "transcribe.py")
        transcript_json = os.path.join(temp_dir, "transcript.json")

        cmd_transcribe = [
            python_exe, transcribe_script,
            "--input", video_path,
            "--output-json", transcript_json,
            "--max-duration", str(scan_duration)
        ]
        if sub_fallback and os.path.exists(sub_fallback):
            cmd_transcribe.extend(["--subtitle-fallback", sub_fallback])

        _run_step(cmd_transcribe, "Audio transcription")

        # 3. VIRAL SCORING & SELECTION
        print("\n[Step 3/5] Selecting top viral retention moments...")
        selector_script = os.path.join(scripts_dir, "viral_selector.py")
        selection_json = os.path.join(temp_dir, "selected_clips.json")
        _run_step([
            python_exe, selector_script,
            "--transcript", transcript_json,
            "--output-json", selection_json,
            "--min-dur", str(min_dur),
            "--max-dur", str(max_dur),
            "--count", str(count)
        ], "Viral clip selection")

        with open(selection_json, "r", encoding="utf-8") as f:
            selected_clips = json.load(f)

        if not selected_clips:
            print("⚠️ No suitable clips met the duration constraints. Check input video.")
            return []

        # 4 & 5. SMART CROP & RENDER CAPTIONS
        rendered_clips = []
        smart_crop_script = os.path.join(scripts_dir, "smart_crop.py")
        render_captions_script = os.path.join(scripts_dir, "render_captions.py")

        for idx, clip in enumerate(selected_clips, 1):
            print(f"\n[Step 4 & 5] Processing Clip {idx}/{len(selected_clips)}: {clip['clip_name']} ({clip['start']}s -> {clip['end']}s)")

            cropped_temp = os.path.join(temp_dir, f"crop_{clip['clip_name']}")
            ass_temp = os.path.join(temp_dir, f"{clip['clip_name']}.ass")
            final_clip_path = os.path.join(final_dir, f"job_{job_id}_{clip['clip_name']}")

            # Smart Crop
            print(f"-> Smart 9:16 Cropping & Face Tracking (Mode: {framing_mode})...")
            _run_step([
                python_exe, smart_crop_script,
                "--input", video_path,
                "--output", cropped_temp,
                "--start", str(clip["start"]),
                "--end", str(clip["end"]),
                "--fps", str(fps),
                "--mode", framing_mode
            ], "Smart video cropping")

            # Render Captions
            print(f"-> Generating & Burning Word-by-Word Karaoke Subtitles...")
            _run_step([
                python_exe, render_captions_script,
                "--video", cropped_temp,
                "--transcript", transcript_json,
                "--output", final_clip_path,
                "--ass-out", ass_temp,
                "--start", str(clip["start"]),
                "--end", str(clip["end"]),
                "--fps", str(fps)
            ], "Caption rendering")

            # Verification
            if os.path.exists(final_clip_path) and os.path.getsize(final_clip_path) > 1024:
                clip["final_path"] = final_clip_path
                clip["framing_layout"] = "Face-Tracked 9:16 Crop (with Auto-Pillarbox Fallback)"
                rendered_clips.append(clip)
                print(f"✅ Successfully exported: {final_clip_path} ({os.path.getsize(final_clip_path)/(1024*1024):.2f} MB)")
            else:
                print(f"❌ Verification failed for {final_clip_path}")

        print("\n" + "="*60)
        print(f"🎉 PIPELINE COMPLETED! {len(rendered_clips)} Shorts ready in final_clips/")
        print("="*60)
        return rendered_clips
    finally:
        if cleanup and os.path.isdir(temp_dir):
            print(f"\n[Cleanup] Removing ephemeral job workspace temp_work/job_{job_id}/...")
            shutil.rmtree(temp_dir, ignore_errors=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="End-to-end autonomous vertical clipping pipeline")
    parser.add_argument("--input", required=True, help="YouTube URL or local video path")
    parser.add_argument("--count", type=int, default=3, help="Number of clips to export")
    parser.add_argument("--min-dur", type=float, default=25.0, help="Min duration per clip")
    parser.add_argument("--max-dur", type=float, default=55.0, help="Max duration per clip")
    parser.add_argument("--mode", default="auto", help="auto, crop, or pillarbox")
    parser.add_argument("--fps", type=int, default=60, help="Target FPS (30 or 60)")
    parser.add_argument("--scan-duration", type=float, default=1200.0, help="Seconds of video to scan for clips")
    parser.add_argument("--no-cleanup", action="store_true", help="Preserve temp_work files")

    args = parser.parse_args()
    results = run_pipeline(
        url_or_path=args.input,
        count=args.count,
        min_dur=args.min_dur,
        max_dur=args.max_dur,
        framing_mode=args.mode,
        fps=args.fps,
        scan_duration=args.scan_duration,
        cleanup=not args.no_cleanup
    )
    print("\nFINAL SUMMARY JSON:")
    print(json.dumps(results, indent=2))

