import os
import sys
import argparse
import json
import time

def ingest_video(input_source: str, output_dir: str = "./temp_work") -> dict:
    """
    Ingests a video from a local file path or YouTube/web URL using yt-dlp.
    Merges best video (up to 1080p) + best audio into an .mp4 container.
    Employs robust retry logic and modern extractor args to bypass throttling/403.
    """
    os.makedirs(output_dir, exist_ok=True)
    
    # Check if input is a local file
    if os.path.isfile(input_source):
        print(f"[Ingest] Input is a local file: {input_source}")
        abs_path = os.path.abspath(input_source)
        return {
            "source": "local",
            "video_path": abs_path,
            "title": os.path.splitext(os.path.basename(abs_path))[0],
            "id": "local_" + str(int(time.time())),
            "duration": None
        }

    # Otherwise treat as URL
    print(f"[Ingest] Fetching remote URL via yt-dlp: {input_source}")
    venv_scripts = os.path.join(sys.prefix, "Scripts")
    if venv_scripts not in os.environ["PATH"]:
        os.environ["PATH"] = venv_scripts + os.pathsep + os.environ["PATH"]

    try:
        import yt_dlp
    except ImportError:
        print("[Ingest] Error: yt-dlp is not installed. Please install yt-dlp.")
        sys.exit(1)

    output_template = os.path.join(output_dir, "%(id)s.%(ext)s")

    # Fast cache check: if already downloaded in output_dir, avoid redundant multi-gigabyte re-download
    for f in os.listdir(output_dir):
        if f.endswith((".mp4", ".mkv", ".webm")) and not f.startswith("crop_"):
            full_p = os.path.join(output_dir, f)
            if os.path.getsize(full_p) > 10 * 1024 * 1024:
                # check if video ID matches
                vid_id = os.path.splitext(f)[0]
                if vid_id in input_source or "live" in input_source:
                    print(f"[Ingest] Found existing cached download: {full_p} ({os.path.getsize(full_p)/(1024*1024):.1f} MB)")
                    return {
                        "source": "cached",
                        "video_path": os.path.abspath(full_p),
                        "title": "Ingested Video",
                        "id": vid_id,
                        "duration": None,
                        "subtitle_file": None
                    }
    
    ydl_opts = {
        'format': 'bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=1080]+bestaudio/best[height<=1080][ext=mp4]/best[height<=1080]/best',
        'outtmpl': output_template,
        'merge_output_format': 'mp4',
        'extractor_args': {
            'youtube': {
                'player_client': ['android', 'web']
            }
        },
        'retries': 10,
        'fragment_retries': 10,
        'retry_sleep': 'exp=1:20',
        'noplaylist': True,
        'writesubtitles': True,
        'writeautomaticsub': True,
        'subtitleslangs': ['en', 'hi'],
        'subtitlesformat': 'json3/vtt/ttml',
        'quiet': False,
        'no_warnings': False,
    }

    max_attempts = 3
    info = None
    for attempt in range(1, max_attempts + 1):
        try:
            print(f"[Ingest] Download attempt {attempt}/{max_attempts}...")
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(input_source, download=True)
                break
        except Exception as e:
            print(f"[Ingest] Warning on attempt {attempt}: {e}")
            if attempt < max_attempts:
                time.sleep(3 * attempt)
            else:
                raise e

    video_id = info.get("id", "video")
    title = info.get("title", "Unknown Title")
    duration = info.get("duration", 0)

    # Find the downloaded file
    expected_mp4 = os.path.join(output_dir, f"{video_id}.mp4")
    target_video_path = None
    if os.path.isfile(expected_mp4):
        target_video_path = os.path.abspath(expected_mp4)
    else:
        # Check files matching video_id in output_dir
        for f in os.listdir(output_dir):
            if f.startswith(video_id) and f.endswith((".mp4", ".mkv", ".webm")):
                target_video_path = os.path.abspath(os.path.join(output_dir, f))
                break

    if not target_video_path:
        raise FileNotFoundError(f"Could not locate downloaded video file for ID {video_id} in {output_dir}")

    # Check for downloaded subtitles if any
    sub_file = None
    for f in os.listdir(output_dir):
        if f.startswith(video_id) and f.endswith((".json3", ".vtt")):
            sub_file = os.path.abspath(os.path.join(output_dir, f))
            break

    result = {
        "source": "remote",
        "video_path": target_video_path,
        "title": title,
        "id": video_id,
        "duration": duration,
        "subtitle_file": sub_file
    }

    print(f"[Ingest] Successfully ingested: {target_video_path} (Duration: {duration}s)")
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest video from URL or local file")
    parser.add_argument("--input", required=True, help="YouTube URL or local video path")
    parser.add_argument("--output-dir", default="./temp_work", help="Directory to store ingested media")
    parser.add_argument("--json-out", default=None, help="Optional path to write result metadata JSON")

    args = parser.parse_args()
    res = ingest_video(args.input, args.output_dir)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=2)
    else:
        print(json.dumps(res, indent=2))

