import os
import sys
import argparse
import json
import subprocess
import shutil

def get_ffmpeg_path():
    """Locates ffmpeg in system PATH or .venv/Scripts."""
    p = shutil.which("ffmpeg")
    if p:
        return p
    venv_ff = os.path.join(sys.prefix, "Scripts", "ffmpeg.exe")
    if os.path.exists(venv_ff):
        return venv_ff
    return "ffmpeg"

def format_ass_time(seconds: float) -> str:
    """Formats seconds into ASS timestamp: H:MM:SS.cs"""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int(round((seconds - int(seconds)) * 100))
    if cs >= 100:
        cs = 99
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

def generate_viral_karaoke_ass(transcript_json: str, output_ass: str, clip_start: float = 0.0, clip_end: float = None):
    """
    Builds a professional .ass subtitle file with:
    - 2-4 words per phrase (bite-sized viral chunks)
    - Bold sans-serif font (Arial Black)
    - Thick black outline & drop shadow
    - Active spoken word highlighted in #FFD700 (golden yellow)
    - Safe bottom margin (MarginV=280) to avoid Shorts/Reels overlay
    """
    with open(transcript_json, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Flatten all words with clip-relative timestamps
    all_words = []
    for seg in data:
        for w in seg.get("words", []):
            w_start = w["start"]
            w_end = w["end"]
            if clip_end is not None and w_start >= clip_end:
                continue
            if w_end <= clip_start:
                continue
            # Adjust to clip timeline
            rel_start = max(0.0, w_start - clip_start)
            rel_end = max(0.0, w_end - clip_start)
            word_str = w["word"].strip().upper()
            if word_str:
                all_words.append({
                    "word": word_str,
                    "start": rel_start,
                    "end": rel_end
                })

    # Chunk into phrases of 2-4 words
    phrases = []
    chunk_size = 3
    for i in range(0, len(all_words), chunk_size):
        phrase_words = all_words[i:i + chunk_size]
        if phrase_words:
            p_start = phrase_words[0]["start"]
            p_end = phrase_words[-1]["end"]
            phrases.append({
                "start": p_start,
                "end": p_end,
                "words": phrase_words
            })

    # Header and styles
    ass_lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1080",
        "PlayResY: 1920",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: ViralKaraoke,Arial Black,76,&H00FFFFFF,&H0000D7FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,7,3,2,40,40,280,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"
    ]

    # Generate events with word-by-word active highlight
    # Primary: White (&H00FFFFFF), Highlight: Gold (&H0000D7FF)
    for p in phrases:
        p_words = p["words"]
        for active_idx, w in enumerate(p_words):
            w_start = w["start"]
            w_end = w["end"]
            if w_end <= w_start:
                w_end = w_start + 0.15

            # Assemble line with active word highlighted
            line_parts = []
            for j, other_w in enumerate(p_words):
                if j == active_idx:
                    line_parts.append(f"{{\\c&H00D7FF&}}{other_w['word']}{{\\c&HFFFFFF&}}")
                else:
                    line_parts.append(other_w['word'])
            
            event_text = " ".join(line_parts)
            start_str = format_ass_time(w_start)
            end_str = format_ass_time(w_end)
            ass_lines.append(f"Dialogue: 0,{start_str},{end_str},ViralKaraoke,,0,0,0,,{event_text}")

    os.makedirs(os.path.dirname(os.path.abspath(output_ass)), exist_ok=True)
    with open(output_ass, "w", encoding="utf-8") as f:
        f.write("\n".join(ass_lines))
    print(f"[RenderCaptions] ASS subtitle created: {output_ass} ({len(phrases)} phrases, {len(all_words)} words)")
    return output_ass

def burn_captions(input_video: str, ass_path: str, output_video: str, fps: int = 60):
    """Burns ASS subtitles into cropped video at CRF 20, AAC 192k."""
    os.makedirs(os.path.dirname(os.path.abspath(output_video)), exist_ok=True)
    
    # Escape windows path for FFmpeg filter graph
    escaped_ass = os.path.abspath(ass_path).replace("\\", "/").replace(":", "\\:")
    
    # Try ass filter first, then subtitles filter
    filters = [f"ass='{escaped_ass}'", f"subtitles='{escaped_ass}'"]
    
    ff_bin = get_ffmpeg_path()
    success = False
    for vf in filters:
        cmd = [
            ff_bin, "-y",
            "-i", input_video,
            "-vf", vf,
            "-c:v", "libx264",
            "-preset", "medium",
            "-crf", "20",
            "-r", str(fps),
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            output_video
        ]
        print(f"[RenderCaptions] Running FFmpeg with filter: {vf}")
        try:
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if res.returncode == 0 and os.path.exists(output_video) and os.path.getsize(output_video) > 1000:
                print(f"[RenderCaptions] Successfully rendered burned video: {output_video}")
                success = True
                break
            else:
                print(f"[RenderCaptions] Filter {vf} exited with code {res.returncode}. Stderr: {res.stderr.decode('utf-8', errors='ignore')[-300:]}")
        except Exception as e:
            print(f"[RenderCaptions] Execution error with {vf}: {e}")

    if not success:
        raise RuntimeError("Failed to burn captions using both ass and subtitles filters.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Render viral karaoke subtitles into vertical video")
    parser.add_argument("--video", required=True, help="Cropped video input path")
    parser.add_argument("--transcript", required=True, help="Transcript JSON path")
    parser.add_argument("--output", required=True, help="Output final clip video path")
    parser.add_argument("--ass-out", default=None, help="Optional path to save generated .ass file")
    parser.add_argument("--start", type=float, default=0.0, help="Clip start time relative to original video")
    parser.add_argument("--end", type=float, default=None, help="Clip end time relative to original video")
    parser.add_argument("--fps", type=int, default=60, help="Target FPS (30 or 60)")

    args = parser.parse_args()
    ass_target = args.ass_out or (args.output + ".ass")
    generate_viral_karaoke_ass(args.transcript, ass_target, args.start, args.end)
    burn_captions(args.video, ass_target, args.output, args.fps)

