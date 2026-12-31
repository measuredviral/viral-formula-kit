"""Everything that touches YouTube or ffmpeg."""
import json, os, re, shutil, subprocess, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class FetchError(Exception):
    pass


def ytdlp_cmd():
    if os.environ.get("YTDLP"):
        return [os.environ["YTDLP"]]
    try:
        import yt_dlp  # noqa: F401
        return [sys.executable, "-m", "yt_dlp"]
    except ImportError:
        found = shutil.which("yt-dlp")
        if found:
            return [found]
    raise FetchError("yt-dlp is missing. Run ./setup.sh first.")


def ytdlp(args, timeout=90):
    if shutil.which("node"):  # yt-dlp needs a JavaScript runtime; deno is the only one it finds by itself
        args = ["--js-runtimes", "node"] + args
    try:
        p = subprocess.run(ytdlp_cmd() + ["--no-warnings", "--ignore-config"] + args,
                           capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise FetchError(f"yt-dlp took longer than {timeout}s")
    if p.returncode:
        lines = [l for l in p.stderr.splitlines() if l.strip()]
        text = re.sub(r"^ERROR:\s*(\[[^\]]*\]\s*)?", "", lines[-1]) if lines else "yt-dlp failed"
        raise FetchError("not found on YouTube" if "HTTP Error 404" in text else text)
    return p.stdout


def pmap(fn, items, workers=5):
    """Runs in parallel; a failed item becomes None so one bad video cannot sink a report."""
    def safe(x):
        try:
            return fn(x)
        except (FetchError, OSError, ValueError):
            return None
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(safe, items))


def video_info(url):
    return json.loads(ytdlp(["-J", "--no-playlist", "--", url]))


def flat(url, limit):
    data = json.loads(ytdlp(["-J", "--flat-playlist", "--playlist-end", str(limit),
                             "--extractor-args", "youtubetab:approximate_date", "--", url]))
    rows = []
    for e in data.get("entries") or []:
        if e and e.get("id") and e.get("live_status") != "is_upcoming":
            rows.append({"id": e["id"], "title": e.get("title") or "", "views": e.get("view_count"),
                         "duration": e.get("duration"), "timestamp": e.get("timestamp"),
                         "channel": e.get("channel") or data.get("channel"),
                         "channel_url": e.get("channel_url") or data.get("channel_url")})
    return data, rows


def comments(url, limit=40):
    args = ["-J", "--no-playlist", "--write-comments", "--extractor-args",
            f"youtube:max_comments={limit},{limit},0,0;comment_sort=top", "--", url]
    got = json.loads(ytdlp(args)).get("comments") or []
    rows = [{"likes": c.get("like_count") or 0, "text": c.get("text") or ""} for c in got]
    return sorted(rows, key=lambda c: -c["likes"])


def caption_choice(info):
    """(language, is_auto): the creator's own captions in the spoken language, else automatic ones."""
    lang = (info.get("language") or "en").split("-")[0]
    subs, auto = info.get("subtitles") or {}, info.get("automatic_captions") or {}
    for key in subs:
        if key.split("-")[0] == lang:
            return key, False
    for key in (lang + "-orig", info.get("language"), lang):
        if key in auto:
            return key, True
    return None, None


def captions(info, info_file, folder):
    key, auto = caption_choice(info)
    if not key:
        return None, None, None
    ytdlp(["--load-info-json", str(info_file), "--skip-download",
           "--write-auto-subs" if auto else "--write-subs", "--sub-langs", key, "--sub-format", "json3",
           "-o", str(folder / "captions")])
    files = list(folder.glob("captions*.json3"))
    return (json.loads(files[0].read_text()) if files else None), key, auto


def download(url, folder, seconds=None):
    """360p copy, for measuring only. `seconds` limits long videos to their opening part.
    Reads the page again: links from a saved info file are often refused (403)."""
    args = ["--no-playlist", "--force-overwrites", "--merge-output-format", "mp4",
            "-f", "bv*[height<=360][ext=mp4]+ba[ext=m4a]/b[height<=360]/bv*[width<=360]+ba/wv*+ba/b",
            "-o", str(folder / "video.%(ext)s")]
    if seconds:
        args += ["--download-sections", f"*0-{seconds}"]
    args += ["--", url]
    ytdlp(args, timeout=300)
    files = list(folder.glob("video.*"))
    if not files:
        raise FetchError("the video file was not saved")
    return files[0]


def save_url(url, path):
    with urllib.request.urlopen(url, timeout=20) as r:
        path.write_bytes(r.read())


def ffmpeg(args, timeout=240):
    if not shutil.which("ffmpeg"):
        raise FetchError("ffmpeg is missing")
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-y"] + args,
                       capture_output=True, text=True, timeout=timeout)
    if p.returncode:
        raise FetchError("ffmpeg: " + (p.stderr.strip().splitlines() or ["failed"])[-1])
    return p.stderr


def media_seconds(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                          str(path)], capture_output=True, text=True).stdout
    return float(out.strip() or 0)


def cut_times(path, threshold=0.3):
    log = ffmpeg(["-i", str(path), "-an", "-vf", f"select='gt(scene,{threshold})',showinfo", "-f", "null", "-"])
    return [float(x) for x in re.findall(r"pts_time:([\d.]+)", log)]


def picture_changes(path):
    """Average brightness difference (0-255) between stills one second apart."""
    log = ffmpeg(["-i", str(path), "-an", "-vf", "fps=1,scale=160:-2,signalstats,"
                  "metadata=print:key=lavfi.signalstats.YDIF", "-f", "null", "-"])
    return [float(x) for x in re.findall(r"YDIF=([\d.]+)", log)][1:]


def quiet_moments(path):
    log = ffmpeg(["-i", str(path), "-vn", "-af", "silencedetect=noise=-35dB:d=0.4", "-f", "null", "-"])
    return [float(x) for x in re.findall(r"silence_duration: ([\d.]+)", log)]


def contact_sheet(path, out, start, length, frames=30, columns=6):
    """`frames` stills spread evenly over the span, read left to right, top to bottom."""
    rows = -(-frames // columns)
    ffmpeg(["-ss", str(start), "-t", str(length), "-i", str(path), "-vf",
            f"fps={frames / length:.6f},scale=320:320:force_original_aspect_ratio=decrease,"
            f"tile={columns}x{rows}:padding=4", "-frames:v", "1", "-q:v", "4", str(out)])
