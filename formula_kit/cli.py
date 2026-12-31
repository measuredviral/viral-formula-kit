import argparse, csv, json, os, re, shutil, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from . import fetch as f
from . import measure as m
from . import report

OUT = f.ROOT / "out"
LONG = 30 * 60      # longer videos: only the opening is downloaded
OPENING = 10 * 60
SHORTS = 30         # Shorts lists carry no view counts, so every page is read


def say(text):
    print("· " + text, file=sys.stderr, flush=True)


def attempt(problems, label, fn, *args):
    try:
        return fn(*args)
    except (f.FetchError, OSError, ValueError) as e:
        problems.append(f"{label}: {e}")
        return None


def age_days(info):
    ts = info.get("timestamp")
    if not ts and info.get("upload_date"):
        ts = datetime.strptime(info["upload_date"], "%Y%m%d").replace(tzinfo=timezone.utc).timestamp()
    return max((time.time() - ts) / 86400, 0.5) if ts else None


def slug(text):
    return re.sub(r"[^\w.-]+", "_", text).strip("_.") or "report"


def save(folder, facts, text):
    (folder / "facts.json").write_text(json.dumps(facts, ensure_ascii=False, indent=1), encoding="utf-8")
    (folder / "report.md").write_text(text, encoding="utf-8")
    print(folder / "report.md")


def baseline(info):
    """Median views of the channel's recent uploads of the same kind (Shorts or long videos)."""
    url = info.get("channel_url")
    if not url:
        return None
    short = is_short(info)
    _, rows = f.flat(f"{url}/{'shorts' if short else 'videos'}", 12 if short else 30)
    rows = with_views([r for r in rows if r["id"] != info["id"]])
    others = [r["views"] for r in rows]
    if not others:
        return None
    return {"kind": "shorts" if short else "videos", "count": len(others), "median_views": m.med(others)}


def with_views(rows):
    """Reads the pages of videos whose list entry had no view count; drops what stays unknown."""
    missing = [r for r in rows if r["views"] is None]
    if missing:
        say(f"reading {len(missing)} pages for their view counts")
        full = {r["id"]: r for r in f.pmap(detail, missing) if r}
        rows = [full.get(r["id"], r) for r in rows]
    return [r for r in rows if r["views"] is not None]


def is_short(info):
    w, h = info.get("width") or 0, info.get("height") or 0
    return (info.get("duration") or 0) <= 180 and h > w


def cmd_video(a):
    say("reading the video page")
    info = f.video_info(a.url)
    if info.get("_type") == "playlist":
        raise f.FetchError("that link is a channel or playlist. Use: ./formula channel <link>")
    if info.get("is_live"):
        raise f.FetchError("live streams cannot be analysed while they run")
    folder = OUT / "video" / slug(info["id"])
    folder.mkdir(parents=True, exist_ok=True)
    info_file = folder / "info.json"
    info_file.write_text(json.dumps(info), encoding="utf-8")
    duration = info.get("duration") or 0
    problems = []
    say("captions, comments, channel baseline" + ("" if a.no_download else ", 360p copy"))
    with ThreadPoolExecutor(5) as ex:
        cap = ex.submit(attempt, problems, "captions", f.captions, info, info_file, folder)
        com = ex.submit(attempt, problems, "comments", f.comments, info["webpage_url"])
        base = ex.submit(attempt, problems, "channel baseline", baseline, info)
        if info.get("thumbnail"):
            ex.submit(attempt, problems, "thumbnail", f.save_url, info["thumbnail"], folder / "thumbnail.jpg")
        vid = None if a.no_download else ex.submit(
            attempt, problems, "video file", f.download, info["webpage_url"], folder, OPENING if duration > LONG else None)
    capdata, caplang, capauto = cap.result() or (None, None, None)
    words = m.words_from_json3(capdata) if capdata else []
    views, base = info.get("view_count"), base.result()
    age = age_days(info)

    visual = quiet = moving = None
    path = vid.result() if vid else None
    if path:
        say("cuts, quiet moments, contact sheets")
        secs = f.media_seconds(path)
        with ThreadPoolExecutor(3) as ex:
            cuts = ex.submit(attempt, problems, "cuts", f.cut_times, path)
            moves = ex.submit(attempt, problems, "picture changes", f.picture_changes, path)
            hush = ex.submit(attempt, problems, "quiet moments", f.quiet_moments, path)
            ex.submit(attempt, problems, "hook sheet", f.contact_sheet, path, folder / "hook.jpg", 0, min(30, secs))
            if secs > 30:
                ex.submit(attempt, problems, "overview sheet", f.contact_sheet, path, folder / "overview.jpg", 0, secs)
        if cuts.result() is not None:
            visual = m.shots(cuts.result(), secs)
        moving = m.movement(moves.result())
        if hush.result() is not None:
            quiet = {"count": len(hush.result()), "seconds": round(sum(hush.result()), 1), "of": round(secs, 1)}
        if not a.keep_video:
            path.unlink()

    peaks = m.replay_peaks(info.get("heatmap"))
    for p in peaks:
        p["said"] = m.text_between(words, p["start"] - 8, p["end"] + 8)
    if words:
        lines, step = [], 15
        for s in range(0, int(words[-1][0]) + 1, step):
            t = m.text_between(words, s, s + step)
            if t:
                lines.append(f"[{report.clock(s)}] {t}")
        (folder / "transcript.txt").write_text("\n".join(lines), encoding="utf-8")
    links = m.links_in(info.get("description"))
    facts = {
        "type": "video", "measured_at": datetime.now().isoformat(timespec="minutes"),
        "id": info["id"], "url": info["webpage_url"], "title": info.get("title"), "channel": info.get("channel"),
        "channel_url": info.get("channel_url"), "subscribers": info.get("channel_follower_count"),
        "upload_date": info.get("upload_date"), "age_days": round(age, 1) if age else None,
        "duration": duration, "short": is_short(info), "views": views, "likes": info.get("like_count"),
        "comments": info.get("comment_count"),
        "views_per_day": round(views / age) if views and age else None,
        "like_rate": m.ratio(info.get("like_count"), views), "comment_rate": m.ratio(info.get("comment_count"), views),
        "views_per_subscriber": m.ratio(views, info.get("channel_follower_count")),
        "baseline": base, "outlier": m.ratio(views, base["median_views"]) if base else None,
        "captions": {"language": caplang, "automatic": capauto} if words else None,
        "speech": m.speech(words, duration), "hook_0_10": m.text_between(words, 0, 10),
        "hook_10_30": m.text_between(words, 10, 30), "ending": m.text_between(words, duration - 30, duration + 5),
        "chapters": [{"start": c["start_time"], "title": c.get("title")} for c in info.get("chapters") or []],
        "replay_peaks": peaks, "visual": visual, "movement": moving, "quiet": quiet,
        "top_comments": (com.result() or [])[:15],
        "links": [{"url": u, "kind": m.classify_link(u)} for u in links],
        "problems": problems,
    }
    info_file.unlink()
    save(folder, facts, report.video(facts, folder, a.lang))


def channel_root(url):
    if url.startswith("@"):
        url = "https://www.youtube.com/" + url
    url = url.split("?")[0].rstrip("/")
    return re.sub(r"/(videos|shorts|streams|featured|playlists|community|posts|about)$", "", url)


def detail(row):
    i = f.video_info("https://www.youtube.com/watch?v=" + row["id"])
    age = age_days(i)
    return {**row, "upload_date": i.get("upload_date"), "age_days": round(age, 1) if age else None,
            "views": i["view_count"] if i.get("view_count") is not None else row["views"], "duration": i.get("duration") or row["duration"],
            "likes": i.get("like_count"), "links": m.links_in(i.get("description")), "subscribers": i.get("channel_follower_count")}


def analyse_tab(rows):
    """rows come newest first."""
    mid = m.med([r["views"] for r in rows])
    for r in rows:
        r["outlier"] = m.ratio(r["views"], mid)
    ranked = sorted(rows, key=lambda r: -r["views"])
    # exact dates are only on the video page, so read the ones that matter
    want = {r["id"]: r for r in ranked[:5] + ranked[-10:] + [rows[0], rows[-1]]}
    say("reading the pages of the best and weakest videos")
    known = {i: r for i, r in want.items() if "links" in r}
    full = {r["id"]: r for r in f.pmap(detail, [r for i, r in want.items() if i not in known]) if r}
    for r in full.values():
        r["outlier"] = m.ratio(r["views"], mid)
    full.update(known)
    top = [full.get(r["id"], r) for r in ranked[:5]]
    young = {i for i, r in full.items() if (r.get("age_days") or 99) < 14}
    young |= {r["id"] for r in rows if r.get("timestamp") and time.time() - r["timestamp"] < 14 * 86400}
    settled = [r for r in rows if r["id"] not in young]
    low = [full.get(r["id"], r) for r in sorted(settled, key=lambda r: r["views"])[:5]
           if r["id"] not in {t["id"] for t in top}]
    winners, losers = m.split_groups(settled)
    chrono = settled[::-1]
    turn = m.turning_point(chrono)
    if turn:
        i = turn.pop("index")
        turn["last_before"] = [r["title"] for r in chrono[max(0, i - 3):i]]
        turn["first_after"] = [{"title": r["title"], "id": r["id"], "views": r["views"]} for r in chrono[i:i + 3]]
        d = f.pmap(detail, [chrono[i]])[0]
        turn["date"] = d["upload_date"] if d else None
    new, old = full.get(rows[0]["id"]), full.get(rows[-1]["id"])
    span = old["age_days"] - new["age_days"] if new and old and old["age_days"] and new["age_days"] else None
    kinds = {}
    for r in full.values():
        for u in set(r["links"]):
            kinds.setdefault(m.classify_link(u), {}).setdefault(u, 0)
            kinds[m.classify_link(u)][u] += 1
    links = {k: sorted(v.items(), key=lambda x: -x[1])[:5] for k, v in kinds.items()}
    subs = next((r["subscribers"] for r in full.values() if r.get("subscribers")), None)
    return {"count": len(rows), "median_views": mid, "ignored_as_too_new": len(young),
            "uploads_per_week": round((len(rows) - 1) / span * 7, 1) if span and span >= 7 else None,
            "outliers_3x": sum((r["outlier"] or 0) >= 3 for r in rows), "outliers_10x": sum((r["outlier"] or 0) >= 10 for r in rows),
            "top": top, "low": low, "compare": m.compare_groups(winners, losers), "turning_point": turn,
            "links": links, "pages_read": len(full)}, subs


def cmd_channel(a):
    root = channel_root(a.url)
    if re.search(r"[?&]v=|youtu\.be/|/shorts/|/watch", a.url):
        raise f.FetchError("that link is a video. Use: ./formula video <link>")
    say(f"listing up to {a.limit} videos and {min(a.limit, SHORTS)} Shorts")
    problems = []

    def tab(kind):
        try:
            data, rows = f.flat(f"{root}/{kind}", min(a.limit, SHORTS) if kind == "shorts" else a.limit)
            return data, with_views(rows)
        except f.FetchError as e:
            if "does not have a" not in str(e):
                problems.append(f"{kind}: {e}")
            return None
    with ThreadPoolExecutor(2) as ex:
        tabs = dict(zip(("videos", "shorts"), ex.map(tab, ("videos", "shorts"))))
    tabs = {k: v for k, v in tabs.items() if v and v[1]}
    if not tabs:
        raise f.FetchError("; ".join(problems) or "no public videos found on that channel")
    data = next(iter(tabs.values()))[0]
    folder = OUT / "channel" / slug((data.get("uploader_id") or data.get("channel_id") or root.rsplit("/", 1)[-1]).lstrip("@"))
    folder.mkdir(parents=True, exist_ok=True)
    facts = {"type": "channel", "measured_at": datetime.now().isoformat(timespec="minutes"),
             "channel": data.get("channel"), "url": root, "subscribers": data.get("channel_follower_count"),
             "description": data.get("description"), "tabs": {}, "problems": problems}
    with open(folder / "videos.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["kind", "newest_first", "id", "title", "views", "times_median", "seconds"])
        for kind, (_, rows) in tabs.items():
            facts["tabs"][kind], subs = analyse_tab(rows)
            facts["subscribers"] = facts["subscribers"] or subs
            for n, r in enumerate(rows, 1):
                # a leading apostrophe keeps spreadsheet apps from running a title as a formula
                title = "'" + r["title"] if r["title"][:1] in "=+-@" else r["title"]
                w.writerow([kind, n, r["id"], title, r["views"], round(r["outlier"] or 0, 2), r["duration"]])
    save(folder, facts, report.channel(facts, a.lang))


def cmd_niche(a):
    say(f"searching for: {a.query}")
    _, rows = f.flat(f"ytsearch{a.limit}:{a.query}", a.limit)
    rows = with_views(rows)
    if not rows:
        raise f.FetchError("no results")
    urls = list(dict.fromkeys(r["channel_url"] for r in sorted(rows, key=lambda r: -r["views"]) if r["channel_url"]))[:a.channels]
    say(f"baseline of {len(urls)} channels")

    def base(url):
        _, vids = f.flat(url + "/videos", 30)
        return {"median_views": m.med([v["views"] for v in vids if v["views"] is not None]), "count": len(vids)}
    bases = dict(zip(urls, f.pmap(base, urls)))
    for r in rows:
        b = bases.get(r["channel_url"])
        r["channel_median"] = b["median_views"] if b else None
        r["outlier"] = m.ratio(r["views"], r["channel_median"])
    folder = OUT / "niche" / slug(a.query.lower())[:60]
    folder.mkdir(parents=True, exist_ok=True)
    facts = {"type": "niche", "query": a.query, "measured_at": datetime.now().isoformat(timespec="minutes"),
             "results": sorted(rows, key=lambda r: (-(r["outlier"] or 0), -r["views"]))}
    save(folder, facts, report.niche(facts, a.lang))


def cmd_doctor(a):
    ok = True
    try:
        print("yt-dlp  OK  " + f.ytdlp(["--version"]).strip())
    except f.FetchError as e:
        ok = False
        print("yt-dlp  MISSING  " + str(e))
    for tool in ("ffmpeg", "ffprobe"):
        found = shutil.which(tool)
        ok = ok and bool(found)
        print(f"{tool}  " + ("OK  " + found if found else "MISSING  install ffmpeg"))
    sys.exit(0 if ok else 1)


def default_lang():
    try:
        lang = json.loads((f.ROOT / "config.json").read_text())["lang"]
    except (OSError, ValueError, KeyError):
        lang = os.environ.get("FORMULA_LANG", "en")
    return lang if lang in ("en", "vi") else "en"


def main():
    p = argparse.ArgumentParser(prog="formula", description="Measure why a YouTube video or channel works.")
    sub = p.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("video", help="measure one video")
    v.add_argument("url")
    v.add_argument("--no-download", action="store_true", help="skip cuts, sound and contact sheets")
    v.add_argument("--keep-video", action="store_true", help="keep the 360p copy")
    c = sub.add_parser("channel", help="measure a channel")
    c.add_argument("url", help="link or @handle")
    c.add_argument("--limit", type=int, default=60)
    n = sub.add_parser("niche", help="find outlier videos for a search phrase")
    n.add_argument("query")
    n.add_argument("--limit", type=int, default=30)
    n.add_argument("--channels", type=int, default=12, help="how many channels get a baseline")
    for s in (v, c, n):
        s.add_argument("--lang", choices=["en", "vi"], default=default_lang())
    sub.add_parser("doctor", help="check the tools")
    a = p.parse_args()
    try:
        {"video": cmd_video, "channel": cmd_channel, "niche": cmd_niche, "doctor": cmd_doctor}[a.cmd](a)
    except f.FetchError as e:
        sys.exit(f"Error: {e}")
