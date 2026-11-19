import os
import sys
import argparse
import json
import re
import subprocess
import shutil
import numpy as np

def detect_device_and_compute():
    """Detects CUDA availability and selects optimal compute type with CPU int8 fallback."""
    try:
        import ctranslate2
        cuda_count = ctranslate2.get_cuda_device_count()
        if cuda_count > 0:
            return "cuda", "float16"
    except Exception:
        pass
    return "cpu", "int8"

def load_audio_ffmpeg(file_path: str, start_offset: float = 0.0, max_duration: float = None, sr: int = 16000) -> np.ndarray:
    """Decodes audio to a 16kHz mono float32 numpy array using FFmpeg, avoiding PyAV issues."""
    ffmpeg_bin = shutil.which("ffmpeg") or os.path.join(sys.prefix, "Scripts", "ffmpeg.exe") or "ffmpeg"
    cmd = [ffmpeg_bin, "-nostdin", "-threads", "0"]
    if start_offset > 0:
        cmd.extend(["-ss", str(start_offset)])
    if max_duration:
        cmd.extend(["-t", str(max_duration)])
    cmd.extend([
        "-i", file_path,
        "-f", "s16le", "-ac", "1", "-acodec", "pcm_s16le", "-ar", str(sr),
        "-"
    ])
    print(f"[Transcribe] Extracting 16kHz audio via FFmpeg (offset: {start_offset}s, duration: {max_duration or 'full'})...")
    out = subprocess.check_output(cmd, stderr=subprocess.DEVNULL)
    audio = np.frombuffer(out, np.int16).flatten().astype(np.float32) / 32768.0
    return audio

def parse_vtt_or_json3(sub_path):
    """Fallback parser for yt-dlp extracted subtitles if Whisper is not loaded."""
    if not os.path.isfile(sub_path):
        return None
    
    segments = []
    if sub_path.endswith(".json3"):
        try:
            with open(sub_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for event in data.get("events", []):
                t_start = event.get("tStartMs", 0) / 1000.0
                t_dur = event.get("dDurationMs", 0) / 1000.0
                t_end = t_start + t_dur
                segs = event.get("segs", [])
                text = "".join(s.get("utf8", "") for s in segs).strip()
                if not text or text == "\n":
                    continue
                words = []
                cur_t = t_start
                word_tokens = text.split()
                if word_tokens:
                    w_dur = t_dur / len(word_tokens)
                    for w in word_tokens:
                        words.append({
                            "word": w,
                            "start": round(cur_t, 3),
                            "end": round(cur_t + w_dur, 3),
                            "probability": 0.95
                        })
                        cur_t += w_dur
                segments.append({
                    "start": round(t_start, 3),
                    "end": round(t_end, 3),
                    "text": text,
                    "words": words
                })
            return segments
        except Exception as e:
            print(f"[Transcribe] Error parsing json3: {e}")
    
    # Simple VTT parser
    if sub_path.endswith(".vtt"):
        try:
            with open(sub_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
            time_re = re.compile(r"(\d{2}:\d{2}:\d{2}[\.,]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[\.,]\d{3})")
            def parse_time(ts):
                ts = ts.replace(",", ".")
                parts = ts.split(":")
                if len(parts) == 3:
                    return float(parts[0])*3600 + float(parts[1])*60 + float(parts[2])
                return float(parts[0])*60 + float(parts[1])

            cur_start = None
            cur_end = None
            for line in lines:
                m = time_re.search(line)
                if m:
                    cur_start = parse_time(m.group(1))
                    cur_end = parse_time(m.group(2))
                elif cur_start is not None and line.strip() and not line.startswith("WEBVTT"):
                    text = line.strip()
                    word_tokens = text.split()
                    words = []
                    if word_tokens:
                        w_dur = (cur_end - cur_start) / len(word_tokens)
                        t = cur_start
                        for w in word_tokens:
                            words.append({
                                "word": w,
                                "start": round(t, 3),
                                "end": round(t + w_dur, 3),
                                "probability": 0.95
                            })
                            t += w_dur
                    segments.append({
                        "start": round(cur_start, 3),
                        "end": round(cur_end, 3),
                        "text": text,
                        "words": words
                    })
                    cur_start = None
            return segments
        except Exception as e:
            print(f"[Transcribe] Error parsing vtt: {e}")
    return None

def transcribe_audio(input_file: str, model_size: str = "base", language: str = None, 
                     subtitle_fallback: str = None, start_offset: float = 0.0, max_duration: float = None) -> list:
    """
    Transcribes audio/video using faster-whisper with word timestamps.
    Supports English, Hindi, and Hinglish code-switching.
    """
    device, compute_type = detect_device_and_compute()
    print(f"[Transcribe] Target device: {device.upper()} (Compute Type: {compute_type})")

    whisper_available = False
    try:
        from faster_whisper import WhisperModel
        whisper_available = True
    except ImportError:
        print("[Transcribe] Notice: faster-whisper not loaded in environment.")

    if whisper_available:
        print(f"[Transcribe] Loading WhisperModel ('{model_size}', {device}, {compute_type})...")
        model = WhisperModel(model_size, device=device, compute_type=compute_type)
        
        # English, Hindi, Hinglish code switching: passing language=None enables auto-detection
        lang_arg = language if (language and language.lower() != "auto") else None
        print(f"[Transcribe] Starting transcription with word_timestamps=True (Language: {lang_arg or 'auto-detect'})...")
        
        audio_arr = load_audio_ffmpeg(input_file, start_offset=start_offset, max_duration=max_duration)
        segments_gen, info = model.transcribe(
            audio_arr,
            language=lang_arg,
            word_timestamps=True,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=500)
        )
        print(f"[Transcribe] Detected language: {info.language} with probability {info.language_probability:.2f}")

        results = []
        for seg in segments_gen:
            words = []
            if seg.words:
                for w in seg.words:
                    words.append({
                        "word": w.word.strip(),
                        "start": round(w.start + start_offset, 3),
                        "end": round(w.end + start_offset, 3),
                        "probability": round(w.probability, 3)
                    })
            results.append({
                "id": seg.id,
                "start": round(seg.start + start_offset, 3),
                "end": round(seg.end + start_offset, 3),
                "text": seg.text.strip(),
                "words": words
            })
        return results

    # Fallback to existing subtitle file if provided or available
    if subtitle_fallback and os.path.isfile(subtitle_fallback):
        print(f"[Transcribe] Using extracted subtitle stream fallback: {subtitle_fallback}")
        parsed = parse_vtt_or_json3(subtitle_fallback)
        if parsed:
            return parsed

    raise RuntimeError("Transcription failed: neither faster-whisper nor valid subtitle stream is available.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Transcribe media file with word-level timestamps")
    parser.add_argument("--input", required=True, help="Input video or audio file path")
    parser.add_argument("--model", default="base", help="Whisper model size (tiny, base, small, medium)")
    parser.add_argument("--language", default=None, help="Spoken language (en, hi, or auto)")
    parser.add_argument("--subtitle-fallback", default=None, help="Path to downloaded subtitle file")
    parser.add_argument("--start-offset", type=float, default=0.0, help="Start offset in seconds")
    parser.add_argument("--max-duration", type=float, default=None, help="Max seconds of audio to decode")
    parser.add_argument("--output-json", required=True, help="Output JSON path")

    args = parser.parse_args()
    res = transcribe_audio(args.input, args.model, args.language, args.subtitle_fallback, args.start_offset, args.max_duration)
    os.makedirs(os.path.dirname(os.path.abspath(args.output_json)), exist_ok=True)
    with open(args.output_json, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
    print(f"[Transcribe] Successfully transcribed {len(res)} segments to {args.output_json}")
