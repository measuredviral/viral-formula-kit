"""Pure measurements: no network, no files. Everything here is covered by tests."""
import math
import re
from statistics import median

NUMBER = re.compile(r"\d")


def med(values):
    values = [v for v in values if v is not None]
    return median(values) if values else None


def ratio(a, b):
    return a / b if a is not None and b else None


def words_from_json3(data):
    """YouTube json3 captions -> [(second, word)]. Handles word-timed and line-timed files."""
    out = []
    for ev in data.get("events", []):
        start, dur = ev.get("tStartMs", 0), ev.get("dDurationMs", 0)
        segs = [s for s in ev.get("segs") or [] if s.get("utf8", "").strip()]
        if len(segs) == 1 and "tOffsetMs" not in segs[0]:
            parts = segs[0]["utf8"].split()
            for i, w in enumerate(parts):
                out.append(((start + dur * i / len(parts)) / 1000, w))
        else:
            for s in segs:
                for w in s["utf8"].split():
                    out.append(((start + s.get("tOffsetMs", 0)) / 1000, w))
    out.sort(key=lambda x: x[0])
    return out


def text_between(words, a, b):
    return " ".join(w for t, w in words if a <= t < b)


def speech(words, duration):
    """Words per minute overall and per tenth of the video. Only for space-separated languages."""
    if not words or not duration:
        return None
    step = duration / 10
    tenths = [round(sum(1 for t, _ in words if i * step <= t < (i + 1) * step) / step * 60) for i in range(10)]
    number = next((round(t, 1) for t, w in words if NUMBER.search(w)), None)
    return {"words": len(words), "wpm": round(len(words) / duration * 60),
            "wpm_by_tenth": tenths, "first_number_at": number}


def shots(cuts, seconds):
    """Shot statistics from cut times over the part of the video that was measured."""
    if not seconds:
        return None
    edges = [0] + [c for c in cuts if 0 < c < seconds] + [seconds]
    lengths = [b - a for a, b in zip(edges, edges[1:])]
    return {"measured_seconds": round(seconds, 1), "cuts": len(lengths) - 1,
            "cuts_per_minute": round((len(lengths) - 1) / seconds * 60, 1),
            "median_shot": round(median(lengths), 1), "longest_shot": round(max(lengths), 1),
            "cuts_first_30s": sum(1 for c in cuts if 0 < c < min(30, seconds)),
            "cut_times": [round(c, 1) for c in cuts if 0 < c < seconds]}


def movement(diffs, threshold=4.0):
    """How often the picture is visibly different from one second earlier, and the longest still stretch."""
    if not diffs:
        return None
    still = longest = 0
    for d in diffs:
        still = 0 if d >= threshold else still + 1
        longest = max(longest, still)
    return {"changed_share": round(sum(d >= threshold for d in diffs) / len(diffs), 2), "longest_still": longest}


def replay_peaks(heatmap, count=3, skip=0.05):
    """Most replayed moments. The opening is skipped: it is high on nearly every video."""
    if not heatmap:
        return []
    end = heatmap[-1]["end_time"]
    pts = [p for p in heatmap if p["start_time"] >= end * skip]
    gap, picked = end * 0.06, []
    for p in sorted(pts, key=lambda p: -p["value"]):
        if all(abs(p["start_time"] - q["start_time"]) >= gap for q in picked):
            picked.append(p)
        if len(picked) == count:
            break
    return [{"start": round(p["start_time"], 1), "end": round(p["end_time"], 1),
             "value": round(p["value"], 2)} for p in picked]


TITLE_FEATURES = {
    "number": lambda t: bool(NUMBER.search(t)),
    "question": lambda t: "?" in t or "？" in t,
    "brackets": lambda t: bool(re.search(r"[(\[【（]", t)),
    "caps_word": lambda t: bool(re.search(r"\b[A-Z]{4,}\b", t)),
    "first_person": lambda t: bool(re.search(r"\b(I|I'm|I've|My|my|We|we)\b", t)),
    "how_to": lambda t: bool(re.search(r"\bhow\b", t, re.I)),
    "money": lambda t: bool(re.search(r"[$€£]\s?\d", t)),
    "free": lambda t: bool(re.search(r"\bfree\b", t, re.I)),
}


def compare_groups(winners, losers):
    """Title habits and length of both groups. A habit both share is not what makes winners win."""
    rows = []
    for name, test in TITLE_FEATURES.items():
        w, l = (sum(test(v["title"]) for v in g) / len(g) if g else 0 for g in (winners, losers))
        rows.append({"feature": name, "winners": round(w, 2), "losers": round(l, 2)})
    enough = min(len(winners), len(losers)) >= 8
    for r in rows:
        r["differs"] = enough and abs(r["winners"] - r["losers"]) >= 0.3
    return {"n_winners": len(winners), "n_losers": len(losers), "enough_data": enough, "titles": rows,
            "title_length": [med([len(v["title"]) for v in g]) for g in (winners, losers)],
            "duration": [med([v.get("duration") for v in g]) for g in (winners, losers)]}


def split_groups(videos):
    """Top and bottom quarter by views (at least 1 each, never overlapping)."""
    ranked = sorted(videos, key=lambda v: -v["views"])
    n = max(1, len(ranked) // 4) if len(ranked) > 1 else 0
    return ranked[:n], ranked[len(ranked) - n:] if n else []


def turning_point(videos, side=5, factor=2.0):
    """videos: oldest first. Finds the split that best explains the views as two steady periods
    (on a log scale, so one viral hit cannot decide it); reported only if the median grew enough."""
    logs = [math.log(v["views"] + 1) for v in videos]

    def spread(xs):
        mid = median(xs)
        return sum(abs(x - mid) for x in xs)
    splits = range(side, len(videos) - side + 1)
    if not splits:
        return None
    i = min(splits, key=lambda i: spread(logs[:i]) + spread(logs[i:]))
    before, after = (median(v["views"] for v in part) for part in (videos[:i], videos[i:]))
    r = ratio(after, before)
    return {"index": i, "ratio": round(r, 1), "before": before, "after": after} if r and r >= factor else None


MONEY = [("membership", r"skool\.com|patreon\.com|whop\.com|discord\.(gg|com)|/join\b"),
         ("donation", r"ko-fi|buymeacoffee|paypal\.|github\.com/sponsors"),
         ("affiliate", r"[?&](ref|via|fpr|aff|affiliate|tag|coupon)=|try\.elevenlabs|amzn\.to|partnerlinks"),
         ("free download", r"claude\.ai/artifact|github\.com|drive\.google|docs\.google|notion\.|gumroad"),
         ("newsletter", r"beehiiv|substack|convertkit|kit\.com|mailchi")]


def classify_link(url):
    return next((k for k, p in MONEY if re.search(p, url, re.I)), "other")


def links_in(text):
    return [u.rstrip(").,;]") for u in re.findall(r"https?://[^\s<>\"]+", text or "")]
