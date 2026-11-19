import os
import sys
import argparse
import json
import re

HOOK_KEYWORDS = [
    "secret", "insane", "crazy", "never", "always", "shocking", "truth", "why",
    "how", "wait", "look", "stop", "mistake", "worst", "best", "unbelievable",
    "exposed", "money", "win", "lost", "fail", "omg", "woah", "warning"
]

def score_text_hook(text: str) -> float:
    """Scores how punchy, curiosity-inducing, or dramatic the opening 3 seconds are."""
    score = 1.0
    text_lower = text.lower()
    
    # Check for hook words
    for kw in HOOK_KEYWORDS:
        if kw in text_lower:
            score += 1.5
            
    # Check for questions
    if "?" in text:
        score += 2.0
        
    # Check for exclamations
    if "!" in text:
        score += 1.5

    # Short punchy sentences score higher
    words = text.split()
    if 3 <= len(words) <= 12:
        score += 1.0

    return score

def select_viral_clips(transcript_json: str, min_duration: float = 25.0, max_duration: float = 55.0, count: int = 3) -> list:
    """
    Scans the transcript to find high-retention segments between min_duration and max_duration.
    Prioritizes strong hooks, emotional peaks, curiosity gaps, and ensures sentence boundaries.
    """
    with open(transcript_json, "r", encoding="utf-8") as f:
        segments = json.load(f)

    if not segments:
        print("[ViralSelector] Warning: Empty transcript segments.")
        return []

    candidates = []
    num_segs = len(segments)

    # Slide a window across segments
    for i in range(num_segs):
        start_seg = segments[i]
        start_time = start_seg["start"]
        hook_text = start_seg["text"].strip()
        hook_score = score_text_hook(hook_text)

        # Accumulate segments until target duration window
        accum_text = []
        for j in range(i, num_segs):
            curr_seg = segments[j]
            accum_text.append(curr_seg["text"].strip())
            curr_duration = curr_seg["end"] - start_time
            
            if curr_duration >= min_duration:
                if curr_duration <= max_duration:
                    # Clean sentence boundary check (ends with . ? or !)
                    end_text = curr_seg["text"].strip()
                    ends_cleanly = bool(re.search(r'[\.\?\!]$', end_text)) or j == num_segs - 1
                    
                    full_segment_text = " ".join(accum_text)
                    # Compute engagement score
                    total_words = len(full_segment_text.split())
                    wpm = (total_words / curr_duration) * 60.0
                    pacing_score = 1.0 if 120 <= wpm <= 180 else 0.7
                    
                    final_score = (hook_score * 2.5) + pacing_score + (0.5 if ends_cleanly else 0.0)
                    
                    candidates.append({
                        "start": round(start_time, 2),
                        "end": round(curr_seg["end"], 2),
                        "duration": round(curr_duration, 2),
                        "hook": hook_text,
                        "full_text": full_segment_text,
                        "score": round(final_score, 2),
                        "ends_cleanly": ends_cleanly
                    })
                else:
                    # Exceeded max duration
                    break

    # Sort candidates by score descending
    candidates.sort(key=lambda x: x["score"], reverse=True)

    # Select top non-overlapping clips
    selected = []
    for cand in candidates:
        if len(selected) >= count:
            break
        
        # Check overlap with already selected
        overlap = False
        for s in selected:
            # Overlap if intervals intersect significantly
            if max(cand["start"], s["start"]) < min(cand["end"], s["end"]):
                overlap = True
                break
        
        if not overlap:
            idx = len(selected) + 1
            # Generate viral metadata
            hook_words = cand["hook"].split()[:5]
            title_slug = " ".join(hook_words).replace('"', '').replace("'", "")
            cand["clip_name"] = f"clip_{idx}.mp4"
            cand["viral_title"] = f"{title_slug.upper()} 🤯 #Shorts"
            cand["hashtags"] = ["#Shorts", "#Viral", "#Trending", "#MustWatch", "#Relatable"]
            selected.append(cand)

    # If count not met (e.g. short video), pick best remaining even if slight overlap
    if len(selected) < count and candidates:
        for cand in candidates:
            if cand not in selected:
                cand["clip_name"] = f"clip_{len(selected) + 1}.mp4"
                cand["viral_title"] = f"WATCH THIS: {cand['hook'][:30]}... 🔥"
                cand["hashtags"] = ["#Shorts", "#Viral", "#ForYou", "#Explore", "#Trending"]
                selected.append(cand)
                if len(selected) >= count:
                    break

    print(f"[ViralSelector] Selected {len(selected)} high-retention moments from {len(candidates)} candidates.")
    return selected

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Identify high-retention viral moments from transcript")
    parser.add_argument("--transcript", required=True, help="Transcript JSON path")
    parser.add_argument("--output-json", required=True, help="Output clips selection JSON")
    parser.add_argument("--min-dur", type=float, default=25.0, help="Min duration in seconds")
    parser.add_argument("--max-dur", type=float, default=55.0, help="Max duration in seconds")
    parser.add_argument("--count", type=int, default=3, help="Number of clips to select")

    args = parser.parse_args()
    clips = select_viral_clips(args.transcript, args.min_dur, args.max_dur, args.count)
    with open(args.output_json, "w", encoding="utf-8") as f:
        json.dump(clips, f, indent=2, ensure_ascii=False)
    print(f"[ViralSelector] Saved selection to {args.output_json}")

