#!/usr/bin/env python3
"""Creator intelligence utilities for ABHI SINGH SERIES.

Standard-library only. Works with local transcripts and exported analytics;
it never uploads, publishes, or modifies a YouTube channel.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import statistics
import sys
from pathlib import Path
from typing import Any

FILLERS = {"um", "uh", "erm", "you know", "like", "basically", "actually"}
TIME_RE = re.compile(r"(?:(\d{1,2}):)?(\d{1,2}):(\d{2})(?:[,.](\d{1,3}))?")
SRT_RE = re.compile(r"(?P<start>\d{1,2}:\d{2}:\d{2}[,.]\d{3})\s*-->\s*(?P<end>\d{1,2}:\d{2}:\d{2}[,.]\d{3})")

def load_json(path: str) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))

def save_json(data: Any, path: str | None = None) -> None:
    rendered = json.dumps(data, ensure_ascii=False, indent=2)
    if path:
        Path(path).write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)

def score_hook(hook: str) -> dict:
    text = hook.strip()
    words = re.findall(r"\w+", text, flags=re.UNICODE)
    lower = text.lower()
    if not words:
        return {"score": 0, "grade": "needs work", "signals": {}, "improvements": ["Write a specific opening sentence."]}
    signals = {
        "specificity": min(20, 7 + 4 * bool(re.search(r"\d|20\d\d|भारत|दिल्ली|NASA|ISRO|नाम|किलोमीटर|साल", text, re.I)) + 3 * (len(words) >= 9)),
        "curiosity": min(20, 5 + 7 * bool(re.search(r"\?|क्यों|कैसे|क्या|असल|लेकिन|राज़|सच|why|how|what", lower))),
        "stakes": min(20, 5 + 7 * bool(re.search(r"खतरा|बदल|प्रभाव|दांव|गलती|खो|जीत|मौत|भविष्य|risk|cost|change", lower))),
        "clarity": 20 if 7 <= len(words) <= 28 else (13 if len(words) <= 40 else 7),
        "conciseness": 20 if len(words) <= 22 else (14 if len(words) <= 32 else 7),
    }
    score = round(sum(signals.values()))
    improvements = []
    if signals["specificity"] < 14: improvements.append("Add a concrete person, place, number, event or measurable detail.")
    if signals["curiosity"] < 12: improvements.append("Open a clear question or unresolved tension.")
    if signals["stakes"] < 12: improvements.append("Explain what changes or why the viewer should care.")
    if signals["clarity"] < 14: improvements.append("Shorten the sentence and use everyday spoken Hindi.")
    if not improvements: improvements.append("Strong draft. Check that the video delivers exactly what the hook promises.")
    return {"score": score, "grade": "strong" if score >= 75 else "promising" if score >= 55 else "needs work", "word_count": len(words), "signals": signals, "improvements": improvements}

def lint_package(title: str, thumbnail: str) -> dict:
    title_words = set(re.findall(r"[\w]+", title.lower(), re.UNICODE))
    thumb_words = set(re.findall(r"[\w]+", thumbnail.lower(), re.UNICODE))
    overlap = sorted(title_words & thumb_words)
    title_len = len(title.strip())
    issues = []
    if not title.strip(): issues.append("Title is empty.")
    if title_len > 70: issues.append("Title is long; test a shorter version that survives mobile truncation.")
    if len(thumbnail.strip()) > 5: issues.append("Thumbnail text should usually be 1–5 short words; test readability at phone size.")
    if len(overlap) >= 2: issues.append("Title and thumbnail repeat multiple words; make them complementary.")
    if len(title_words) < 4: issues.append("Title may be too vague without a clear subject or promise.")
    if not issues: issues.append("No obvious lint issue. Human-review the visual hierarchy and factual promise.")
    return {"title_length": title_len, "title_thumbnail_overlap": overlap, "issues": issues, "status": "review" if len(issues) > 1 else "check"}

def to_seconds(value: str) -> float:
    m = TIME_RE.fullmatch(value.strip())
    if not m: raise ValueError(f"Unsupported timestamp: {value}")
    h, minute, second, ms = m.groups()
    fraction = (int(ms.ljust(3, "0")) / 1000) if ms else 0.0
    return (int(h or 0) * 3600) + int(minute) * 60 + int(second) + fraction

def parse_transcript(text: str) -> list[dict]:
    blocks = re.split(r"\n\s*\n", text.strip())
    rows = []
    for block in blocks:
        match = SRT_RE.search(block)
        if not match: continue
        body = block[match.end():]
        body = re.sub(r"<[^>]+>", "", body)
        body = re.sub(r"\[[^\]]+\]", "", body)
        body = " ".join(body.split())
        if body:
            rows.append({"start": to_seconds(match.group("start")), "end": to_seconds(match.group("end")), "text": body})
    return rows

def transcript_report(text: str, chapter_minutes: int = 2) -> dict:
    rows = parse_transcript(text)
    if not rows:
        return {"segments": 0, "chapters": [], "shorts_candidates": [], "edit_decisions": [], "warning": "No SRT/VTT timestamp blocks found. Export a timestamped transcript first."}
    duration = max(r["end"] for r in rows)
    interval = max(30, chapter_minutes * 60)
    chapters = []
    cursor = 0
    while cursor < duration:
        section = [r for r in rows if cursor <= r["start"] < cursor + interval]
        if section:
            label = " ".join(r["text"] for r in section)[:90]
            chapters.append({"time": format_time(cursor), "label": label})
        cursor += interval
    shorts = []
    for i, row in enumerate(rows):
        if 25 <= row["end"] - row["start"] <= 65 and len(row["text"].split()) >= 20:
            shorts.append({"start": format_time(row["start"]), "end": format_time(row["end"]), "hook_candidate": row["text"][:220], "reason": "Timestamped, self-contained transcript segment; manually review context and ending."})
    decisions = []
    for prev, cur in zip(rows, rows[1:]):
        gap = cur["start"] - prev["end"]
        if gap >= 2.5:
            decisions.append({"after": format_time(prev["end"]), "before": format_time(cur["start"]), "gap_seconds": round(gap, 2), "action": "Review pause; cut only if it does not harm pacing or meaning."})
    filler_pattern = re.compile(r"\b(?:um|uh|erm|basically|actually|you know)\b", re.I)
    for row in rows:
        for m in filler_pattern.finditer(row["text"]):
            decisions.append({"at": format_time(row["start"]), "text": m.group(), "action": "Review filler; do not auto-delete."})
    return {"segments": len(rows), "duration_seconds": round(duration, 2), "chapters": chapters, "shorts_candidates": shorts[:30], "edit_decisions": decisions[:200], "note": "Automated suggestions only. Listen before editing; timestamps may need frame-accurate adjustment."}

def format_time(seconds: float) -> str:
    total = max(0, int(seconds))
    return f"{total//3600:02d}:{(total%3600)//60:02d}:{total%60:02d}"

def retention_report(rows: list[dict]) -> dict:
    points = []
    for row in rows:
        raw_time = row.get("time") or row.get("timestamp") or row.get("elapsed_video_time")
        raw_pct = row.get("retention") or row.get("audience_retention") or row.get("percentage")
        if raw_time is None or raw_pct is None: continue
        try:
            t = to_seconds(str(raw_time)) if ":" in str(raw_time) else float(raw_time)
            pct = float(str(raw_pct).replace("%", "").strip())
        except ValueError: continue
        points.append({"seconds": t, "retention": pct})
    points.sort(key=lambda p: p["seconds"])
    drops = []
    for a, b in zip(points, points[1:]):
        delta = b["retention"] - a["retention"]
        if delta <= -5:
            drops.append({"from_seconds": a["seconds"], "to_seconds": b["seconds"], "drop_percentage_points": round(delta, 2), "priority": "high" if delta <= -10 else "review", "check": "Compare this moment with the spoken line, visual change, pacing and promise made by the opening."})
    return {"points": len(points), "largest_drop": min((d["drop_percentage_points"] for d in drops), default=0), "drop_zones": sorted(drops, key=lambda d: d["drop_percentage_points"])[:20], "note": "Uses supplied export values only; correlation does not prove why viewers left."}

def outlier_report(videos: list[dict]) -> dict:
    by_channel: dict[str, list[float]] = {}
    for v in videos:
        channel = str(v.get("channel") or v.get("channel_title") or "Unknown")
        try: views = float(v.get("views", 0))
        except (TypeError, ValueError): continue
        if views >= 0: by_channel.setdefault(channel, []).append(views)
    medians = {c: statistics.median(vals) for c, vals in by_channel.items() if vals}
    ranked = []
    for v in videos:
        channel = str(v.get("channel") or v.get("channel_title") or "Unknown")
        try: views = float(v.get("views", 0))
        except (TypeError, ValueError): continue
        baseline = medians.get(channel, 0)
        if baseline <= 0: continue
        ranked.append({**v, "channel_median_views": baseline, "outlier_multiple": round(views / baseline, 2)})
    ranked.sort(key=lambda x: x["outlier_multiple"], reverse=True)
    return {"channels_compared": len(medians), "videos_scored": len(ranked), "outliers": ranked[:25], "note": "Compare videos against each channel's supplied sample median. Small samples and video age can distort multiples."}

def read_csv(path: str) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f: return list(csv.DictReader(f))

def main() -> None:
    p = argparse.ArgumentParser(description="YouTube creator intelligence utilities (local files only).")
    sub = p.add_subparsers(dest="command", required=True)
    h = sub.add_parser("hook-score"); h.add_argument("text")
    pack = sub.add_parser("package-lint"); pack.add_argument("--title", required=True); pack.add_argument("--thumbnail", default="")
    tr = sub.add_parser("transcript"); tr.add_argument("file"); tr.add_argument("--chapter-minutes", type=int, default=2)
    ret = sub.add_parser("retention"); ret.add_argument("csv_file")
    out = sub.add_parser("outliers"); out.add_argument("json_file")
    args = p.parse_args()
    if args.command == "hook-score": result = score_hook(args.text)
    elif args.command == "package-lint": result = lint_package(args.title, args.thumbnail)
    elif args.command == "transcript": result = transcript_report(Path(args.file).read_text(encoding="utf-8"), args.chapter_minutes)
    elif args.command == "retention": result = retention_report(read_csv(args.csv_file))
    else: result = outlier_report(load_json(args.json_file))
    save_json(result)

if __name__ == "__main__":
    main()
