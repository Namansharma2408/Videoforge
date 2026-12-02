from __future__ import annotations

import re
from typing import Any


def compile_timeline(spec: dict[str, Any], narration: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Compile shot cuts once to integer frames and audio sample indices."""
    fps = spec["format"]["fps"]
    sample_rate = spec["format"]["sample_rate"]
    frame = 0
    sample_cursor = 0
    sequences = []
    unresolved = []
    for chapter in spec["chapters"]:
        for sequence in chapter["sequences"]:
            audio = narration[sequence["id"]]
            duration_samples = int(audio["duration_samples"])
            duration_frames = round(duration_samples * fps / sample_rate)
            sequence_start = frame
            start_sample = sample_cursor
            shot_frames = [max(1, round(s["target_seconds"] * fps)) for s in sequence["shots"]]
            # Narration length governs the sequence. Distribute its frames by target shot proportions.
            total_target = sum(s["target_seconds"] for s in sequence["shots"])
            assigned = 0
            shots = []
            for index, (shot, target_frames) in enumerate(zip(sequence["shots"], shot_frames)):
                end = duration_frames if index == len(shot_frames) - 1 else min(
                    duration_frames, assigned + max(1, round(duration_frames * shot["target_seconds"] / total_target)))
                shots.append({**shot, "start_frame": sequence_start + assigned,
                              "end_frame": sequence_start + end, "duration_frames": end - assigned})
                assigned = end
            # Phrase anchors may specify occurrence for repeated text. Pilot specs can omit anchors.
            words = audio.get("words", [])
            resolved = []
            word_norms = [w.get("norm", "") for w in words]
            for anchor in sequence.get("anchors", []):
                phrase = anchor["phrase"]
                tokens = [re.sub(r"[^a-z0-9]", "", token.lower()) for token in phrase.split()]
                occurrences = [i for i in range(max(0, len(words) - len(tokens) + 1))
                               if word_norms[i:i + len(tokens)] == tokens]
                occurrence = anchor.get("occurrence")
                if len(occurrences) > 1 and occurrence is None:
                    unresolved.append({"sequence_id": sequence["id"], "phrase": phrase, "reason": "occurrence required"})
                elif not occurrences:
                    unresolved.append({"sequence_id": sequence["id"], "phrase": phrase, "reason": "not found"})
                else:
                    index = occurrences[(occurrence or 1) - 1] if (occurrence or 1) <= len(occurrences) else None
                    if index is None:
                        unresolved.append({"sequence_id": sequence["id"], "phrase": phrase, "reason": "occurrence out of range"})
                    else:
                        word = words[index]
                        resolved.append({"phrase": phrase, "occurrence": occurrence or 1,
                                          "time_sample": start_sample + round(word["start_s"] * sample_rate),
                                          "frame": sequence_start + round(word["start_s"] * fps),
                                          "action": anchor["action"], "shot_id": anchor.get("shot_id")})
            sequences.append({"id": sequence["id"], "chapter_id": chapter["id"],
                              "start_frame": sequence_start, "end_frame": sequence_start + duration_frames,
                              "start_sample": start_sample, "end_sample": start_sample + duration_samples,
                              "duration_frames": duration_frames, "duration_samples": duration_samples, "shots": shots,
                              "resolved_anchors": resolved})
            frame += duration_frames
            sample_cursor += duration_samples
    return {"fps": fps, "sample_rate": sample_rate, "total_frames": frame,
            "duration_samples": sample_cursor, "duration_seconds": sample_cursor / sample_rate,
            "sequences": sequences, "unresolved_anchors": unresolved}
