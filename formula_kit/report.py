"""facts -> Markdown. Only measured facts go in here, never guesses."""


def clock(s):
    s = int(s)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def num(v):
    return "–" if v is None else f"{v:,.0f}"


def times(v):
    return "–" if v is None else f"{v:,.1f}×"


def pct(v, digits=2):
    return "–" if v is None else f"{v * 100:.{digits}f}%"


def date(v):
    return f"{v[:4]}-{v[4:6]}-{v[6:]}" if v else "–"


def cell(text):
    return " ".join(str(text or "").split()).replace("|", "\\|").replace("<", "&lt;")


def quote(text):
    return "> " + (cell(text) or "–")


def table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(r) + " |" for r in rows] + [""]


def watch(i):
    return "https://www.youtube.com/watch?v=" + i


def tail(x):
    out = []
    if x["problems"]:
        out += ["## Could not be measured", ""] + ["- " + cell(p) for p in x["problems"]] + [""]
    return out + ["---", "Not visible from outside: click-through rate, true retention, traffic sources, revenue.",
                  "", "Next: ask Claude to write the formula from this folder (skill `analyze-" + x["type"] + "`).", ""]


def video(x, folder):
    b, sp, vi, q = x["baseline"], x["speech"], x["visual"], x["quiet"]
    o = [f"# {cell(x['title'])}", "", f"{cell(x['channel'])} · {date(x['upload_date'])} · {clock(x['duration'])} · {x['url']}", "",
         f"Measured {x['measured_at']}", ""]
    if (folder / "thumbnail.jpg").exists():
        o += ["![thumbnail](thumbnail.jpg)", ""]
    o += ["## Reach", ""]
    rows = [["Views", num(x["views"])], ["Views per day since upload", num(x["views_per_day"])],
            ["Subscribers now", num(x["subscribers"])],
            ["Views per subscriber", times(x["views_per_subscriber"])],
            ["Likes / views", pct(x["like_rate"])], ["Comments / views", pct(x["comment_rate"])]]
    if b:
        rows.insert(2, [f"Against the channel median ({b['count']} other recent {b['kind']}, {num(b['median_views'])} views)", "**" + times(x["outlier"]) + "**"])
    o += table(["Measure", "Value"], rows)
    o += ["## Hook", "", "**0–10s**", "", quote(x["hook_0_10"]), "", "**10–30s**", "", quote(x["hook_10_30"]), ""]
    if (folder / "hook.jpg").exists():
        span = min(30, x["duration"])
        o += [f"30 frames over the first {span:.0f}s, one every {span / 30:.1f}s:", "", "![hook](hook.jpg)", ""]
    o += ["## Pace", ""]
    rows = []
    if sp:
        rows += [["Words per minute", str(sp["wpm"])],
                 ["Words per minute, by tenth of the video", " ".join(map(str, sp["wpm_by_tenth"]))],
                 ["First number spoken at", "–" if sp["first_number_at"] is None else str(sp["first_number_at"])]]
    if vi:
        rows += [["Cuts per minute", str(vi["cuts_per_minute"])],
                 ["Median / longest shot", f"{vi['median_shot']}s / {vi['longest_shot']}s"],
                 ["Cuts in the first 30s", str(vi["cuts_first_30s"])]]
        if vi["measured_seconds"] < x["duration"] - 5:
            rows.append(["Part measured", clock(vi["measured_seconds"])])
    mv = x.get("movement")
    if mv:
        rows += [["Seconds in which the picture visibly changed", pct(mv["changed_share"], 0)],
                 ["Longest still stretch", f"{mv['longest_still']}s"]]
    if q:
        rows.append(["Quiet moments (over 0.4s)", f"{q['count']} ({q['seconds']}s)"])
    o += table(["Measure", "Value"], rows) if rows else ["–", ""]
    if vi:
        o += ["Cuts are whole-picture changes only. Screen recordings and split screens swap windows without cutting, so read this together with the picture changes and the sheets.", ""]
    o += ["## Structure", ""]
    o += [f"- {clock(c['start'])} {cell(c['title'])}" for c in x["chapters"]] or ["No chapters. Read transcript.txt."]
    if (folder / "overview.jpg").exists():
        o += ["", "30 frames spread over the measured part:", "", "![overview](overview.jpg)"]
    if x["duration"] > 45:
        o += ["", "**Last 30 seconds**", "", quote(x["ending"])]
    o += [""]
    o += ["## Most replayed", ""]
    if x["replay_peaks"]:
        for p in x["replay_peaks"]:
            o += [f"**{clock(p['start'])}** ({p['value']})", "", quote(p["said"]), ""]
        o += ["This shows rewatching, not retention. The first 5% is left out.", ""]
    else:
        o += ["YouTube shows no replay graph for this video.", ""]
    o += ["## Top comments", ""] + [f"- **{num(c['likes'])}** {cell(c['text'])[:300]}" for c in x["top_comments"][:10]] + [""]
    if x["links"]:
        o += ["## Links in the description", ""] + [f"- {l['kind']}: {cell(l['url'])}" for l in x["links"][:15]] + [""]
    return "\n".join(o + tail(x))


NAMES = {"number": "number", "question": "question", "brackets": "brackets", "caps_word": "ALL-CAPS word",
         "first_person": "I / my / we", "how_to": "“how”", "money": "money amount", "free": "“free”"}


def channel(x):
    o = [f"# {cell(x['channel'])}", "", f"{x['url']} · {num(x['subscribers'])} " + f"subscribers · measured {x['measured_at']}", ""]
    for kind, t in x["tabs"].items():
        o += [f"## {'Shorts' if kind == 'shorts' else 'Long videos'}", ""]
        o += table(["Measure", "Value"], [
            ["Recent uploads read", str(t["count"])], ["Median views", num(t["median_views"])],
            ["Uploads per week", "–" if t["uploads_per_week"] is None else str(t["uploads_per_week"])],
            ["Outliers ≥3× / ≥10×", f"{t['outliers_3x']} / {t['outliers_10x']}"]])
        for key, name in (("top", "Top 5"), ("low", "Bottom 5 (at least 14 days old)")):
            o += ["### " + name, ""]
            o += table(["Video", "View", "× median", "Date", "Length"],
                       [[f"[{cell(r['title']).replace('[', '(').replace(']', ')')}]({watch(r['id'])})", num(r["views"]), times(r["outlier"]),
                         date(r.get("upload_date")), clock(r["duration"]) if r["duration"] else "–"] for r in t[key]]) if t[key] else ["–", ""]
        c = t["compare"]
        o += ["### Winners against losers", "",
              f"Top {c['n_winners']} and bottom {c['n_losers']} by views; videos under 14 days old are left out.", ""]
        rows = [[NAMES[r["feature"]], pct(r["winners"], 0), pct(r["losers"], 0), "✔" if r["differs"] else ""] for r in c["titles"]]
        rows += [["title length (characters)", num(c["title_length"][0]), num(c["title_length"][1]), ""],
                 ["video length", *[clock(d) if d else "–" for d in c["duration"]], ""]]
        o += table(["Title has…", "Winners", "Losers", "Differs"], rows)
        o += ["✔ = at least 30 points apart. It is a lead to check, not proof. What both groups share is not the secret."
              if c["enough_data"] else "Too few videos to mark differences (8 per group needed).", ""]
        p = t["turning_point"]
        o += ["### Turning point", ""]
        if p:
            o += [f"Around {date(p['date'])} the median went from {num(p['before'])} to {num(p['after'])} views ({p['ratio']}×).", "",
                  "**Just before**", ""] + ["- " + cell(s) for s in p["last_before"]]
            o += ["", "**First after**", ""] + [f"- {cell(r['title'])} ({num(r['views'])})" for r in p["first_after"]] + [""]
        else:
            o += ["No split in these uploads where the median at least doubles.", ""]
        if t["links"]:
            o += [f"### Links in descriptions ({t['pages_read']} video)", ""]
            o += [f"- {k}: " + ", ".join(f"{cell(u)} ({n})" for u, n in v) for k, v in t["links"].items()] + [""]
    return "\n".join(o + tail(x))


def niche(x):
    o = [f"# Niche: {cell(x['query'])}", "", f"Measured {x['measured_at']}", ""]
    o += table(["Video", "Channel", "View", "Channel median", "× median"],
               [[f"[{cell(r['title']).replace('[', '(').replace(']', ')')}]({watch(r['id'])})", cell(r["channel"]), num(r["views"]),
                 num(r["channel_median"]), times(r["outlier"])] for r in x["results"]])
    o += ["Search results are not the whole niche: videos that failed rarely show up here.", ""]
    return "\n".join(o)
