
import os
import sys
import argparse
import json
import shutil
import time
from pathlib import Path


def ingest_video(input_source: str, output_dir: str = "./temp_work") -> dict:
    """
    Downloads a video from YouTube or accepts a local video.
    Subtitle downloading is disabled to avoid HTTP 429 errors.
    """

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # Local video support
    if os.path.isfile(input_source):
        abs_path = os.path.abspath(input_source)

        return {
            "source": "local",
            "video_path": abs_path,
            "title": Path(abs_path).stem,
            "id": "local_" + str(int(time.time())),
            "duration": None,
            "subtitle_file": None
        }

    print(f"[Ingest] Fetching: {input_source}")

    extra_paths = [
        os.path.join(sys.prefix, "Scripts"),
        os.path.join(sys.prefix, "bin"),
        str(Path.home() / ".deno" / "bin"),
    ]
    current_path = os.environ.get("PATH", "")
    path_parts = current_path.split(os.pathsep) if current_path else []
    for candidate in reversed(extra_paths):
        if os.path.isdir(candidate) and candidate not in path_parts:
            path_parts.insert(0, candidate)
    os.environ["PATH"] = os.pathsep.join(path_parts)

    try:
        import yt_dlp
    except ImportError:
        raise RuntimeError("yt-dlp is not installed.")

    output_template = str(output_path / "%(id)s.%(ext)s")

    ydl_opts = {
        "format": (
            "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]"
            "/bestvideo[height<=1080]+bestaudio"
            "/best[height<=1080][ext=mp4]"
            "/best[height<=1080]/best"
        ),

        "outtmpl": output_template,
        "merge_output_format": "mp4",

        "noplaylist": True,
        "js_runtimes": {"deno": {}, "node": {}},

        # Do not download subtitles.
        "writesubtitles": False,
        "writeautomaticsub": False,

        "retries": 10,
        "fragment_retries": 10,
        "extractor_retries": 5,

        "retry_sleep": {
            "http": "exp=2:10",
            "fragment": "exp=2:10"
        },

        "socket_timeout": 30,

        "quiet": False,
        "no_warnings": False
    }

    configured_cookies = os.getenv("YTDLP_COOKIES_FILE", "").strip()
    default_render_cookies = "/etc/secrets/cookies.txt"
    cookies_source = None

    if configured_cookies:
        if os.path.isfile(configured_cookies):
            cookies_source = configured_cookies
        else:
            print(f"[Ingest] Warning: YTDLP_COOKIES_FILE not found at {configured_cookies}")
    elif os.path.isfile(default_render_cookies):
        cookies_source = default_render_cookies

    temp_cookies_path = None
    if cookies_source:
        # Copy to a writable temp file because Render Secret Files (/etc/secrets) are read-only
        # and yt-dlp calls save_cookies() when closing.
        temp_cookies_path = output_path / f"_ytdlp_cookies_{os.getpid()}.txt"
        shutil.copyfile(cookies_source, temp_cookies_path)
        ydl_opts["cookiefile"] = str(temp_cookies_path)
        print("[Ingest] Using configured YouTube cookies file.")

    info = None

    try:
        for attempt in range(1, 4):
            try:
                print(f"[Ingest] Download attempt {attempt}/3")

                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(
                        input_source,
                        download=True
                    )

                break

            except Exception as error:
                err_text = str(error)
                err_lower = err_text.lower()
                print(f"[Ingest] Attempt {attempt} failed: {error}")

                if "sign in to confirm" in err_lower and "not a bot" in err_lower:
                    raise RuntimeError(
                        "YouTube blocked automated download from this server (bot check). "
                        "Configure YTDLP_COOKIES_FILE on the server or upload an MP4 video directly."
                    ) from error

                if "http error 429" in err_lower or "too many requests" in err_lower:
                    raise RuntimeError(
                        "YouTube rate-limited this server (HTTP 429). "
                        "Please try again later or upload an MP4 video directly."
                    ) from error

                if any(
                    term in err_lower
                    for term in ("private video", "video unavailable", "members-only")
                ):
                    raise RuntimeError(
                        "This YouTube video is private or unavailable for download."
                    ) from error

                if attempt == 3:
                    raise RuntimeError(
                        f"Video download failed: {err_text}"
                    ) from error

                time.sleep(attempt * 5)
    finally:
        if temp_cookies_path is not None and temp_cookies_path.exists():
            try:
                temp_cookies_path.unlink()
            except OSError:
                pass

    video_id = info["id"]

    video_file = None

    for file in output_path.iterdir():
        if (
            file.name.startswith(video_id + ".")
            and file.suffix.lower() in [".mp4", ".mkv", ".webm"]
        ):
            video_file = file
            break

    if video_file is None:
        raise FileNotFoundError(
            f"Downloaded video not found for {video_id}"
        )

    result = {
        "source": "remote",
        "video_path": str(video_file.resolve()),
        "title": info.get("title", "Unknown Title"),
        "id": video_id,
        "duration": info.get("duration"),
        "subtitle_file": None
    }

    print("[Ingest] Successfully downloaded:", video_file)

    return result


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument("--input", required=True)
    parser.add_argument("--output-dir", default="./temp_work")
    parser.add_argument("--json-out", default=None)

    args = parser.parse_args()

    result = ingest_video(
        args.input,
        args.output_dir
    )

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as file:
            json.dump(result, file, indent=2)

    else:
        print(json.dumps(result, indent=2))
