
import argparse
import json
import re


HOOK_KEYWORDS = [
    "secret", "insane", "crazy", "never", "always", "shocking",
    "truth", "why", "how", "wait", "look", "stop", "mistake",
    "worst", "best", "unbelievable", "exposed", "money", "win",
    "lost", "fail", "omg", "woah", "warning", "imagine",
    "actually", "because", "important", "problem", "solution"
]


def score_text_hook(text: str) -> float:
    text_lower = text.lower()
    score = 1.0

    for keyword in HOOK_KEYWORDS:
        pattern = r"\b" + re.escape(keyword) + r"\b"
        if re.search(pattern, text_lower):
            score += 1.5

    if "?" in text:
        score += 2.0

    if "!" in text:
        score += 1.5

    words = text.split()

    if 3 <= len(words) <= 15:
        score += 1.0

    return score


def select_viral_clips(
    transcript_json: str,
    min_duration: float = 25.0,
    max_duration: float = 55.0,
    count: int = 3
) -> list:

    with open(transcript_json, "r", encoding="utf-8") as file:
        segments = json.load(file)

    if not isinstance(segments, list) or not segments:
        print("[ViralSelector] Transcript is empty or invalid.")
        return []

    if count <= 0 or min_duration <= 0 or max_duration < min_duration:
        raise ValueError("Invalid clip count or duration settings.")

    # Validate and clean transcript segments.
    valid_segments = []

    for segment in segments:
        try:
            start = float(segment["start"])
            end = float(segment["end"])
            text = str(segment.get("text", "")).strip()

            if end > start and text:
                valid_segments.append({
                    "start": start,
                    "end": end,
                    "text": text
                })

        except (KeyError, TypeError, ValueError):
            continue

    valid_segments.sort(key=lambda item: item["start"])

    if not valid_segments:
        print("[ViralSelector] No valid transcript segments.")
        return []

    candidates = []

    # Generate multiple possible clip windows.
    for i in range(len(valid_segments)):

        start_time = valid_segments[i]["start"]
        hook_text = valid_segments[i]["text"]

        accumulated_text = []

        for j in range(i, len(valid_segments)):

            current = valid_segments[j]

            # Avoid combining unrelated segments with large transcript gaps.
            if j > i:
                gap = current["start"] - valid_segments[j - 1]["end"]

                if gap > 3:
                    break

            accumulated_text.append(current["text"])

            duration = current["end"] - start_time

            if duration < min_duration:
                continue

            if duration > max_duration:
                break

            full_text = " ".join(accumulated_text)

            word_count = len(full_text.split())
            words_per_minute = (word_count / duration) * 60

            pacing_score = (
                1.5 if 110 <= words_per_minute <= 190
                else 0.7
            )

            hook_score = score_text_hook(hook_text)

            # Score the entire segment for engagement.
            content_score = score_text_hook(full_text) * 0.25

            end_text = current["text"].strip()

            clean_ending = bool(
                re.search(r"[.!?]$", end_text)
            )

            ending_score = 1.0 if clean_ending else 0.0

            final_score = (
                hook_score * 2
                + content_score
                + pacing_score
                + ending_score
            )

            candidates.append({
                "start": round(start_time, 2),
                "end": round(current["end"], 2),
                "duration": round(duration, 2),
                "hook": hook_text,
                "full_text": full_text,
                "score": round(final_score, 2),
                "ends_cleanly": clean_ending
            })

    # Remove duplicate time windows.
    unique_candidates = {}

    for candidate in candidates:
        key = (
            candidate["start"],
            candidate["end"]
        )

        existing = unique_candidates.get(key)

        if existing is None or candidate["score"] > existing["score"]:
            unique_candidates[key] = candidate

    candidates = list(unique_candidates.values())

    candidates.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    # Select non-overlapping clips with a small gap.
    selected = []
    minimum_gap = 5.0

    for candidate in candidates:

        if len(selected) >= count:
            break

        overlaps = False

        for chosen in selected:

            gap = max(
                candidate["start"] - chosen["end"],
                chosen["start"] - candidate["end"],
                0
            )

            if gap < minimum_gap:
                overlaps = True
                break

        if overlaps:
            continue

        selected.append(candidate)

    # Sort selected clips chronologically for easier viewing.
    selected.sort(key=lambda item: item["start"])

    # Assign final metadata and unique filenames.
    for index, clip in enumerate(selected, start=1):

        hook_words = clip["hook"].split()[:6]
        title = " ".join(hook_words)

        clip["clip_name"] = f"clip_{index}.mp4"
        clip["viral_title"] = (
            f"{title.upper()} 🤯 #Shorts"
        )

        clip["hashtags"] = [
            "#Shorts",
            "#Viral",
            "#Trending",
            "#MustWatch",
            "#Relatable"
        ]

    print("\n========== VIRAL SELECTION ==========")
    print("Total candidates:", len(candidates))
    print("Requested clips:", count)
    print("Selected clips:", len(selected))

    for index, clip in enumerate(selected, start=1):
        print(
            f"Clip {index}: "
            f"{clip['start']}s - {clip['end']}s "
            f"| Score: {clip['score']}"
        )

    print("=====================================\n")

    return selected


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument("--transcript", required=True)
    parser.add_argument("--output-json", required=True)

    parser.add_argument("--min-dur", type=float, default=25.0)
    parser.add_argument("--max-dur", type=float, default=55.0)
    parser.add_argument("--count", type=int, default=3)

    args = parser.parse_args()

    clips = select_viral_clips(
        args.transcript,
        args.min_dur,
        args.max_dur,
        args.count
    )

    with open(
        args.output_json,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            clips,
            file,
            indent=2,
            ensure_ascii=False
        )

    print(
        f"[ViralSelector] Saved {len(clips)} clips "
        f"to {args.output_json}"
    )
