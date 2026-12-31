"""facts -> Markdown, in English or Vietnamese. Only measured facts go in here, never guesses."""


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


def picker(lang):
    return lambda en, vi: vi if lang == "vi" else en


def tail(x, L):
    out = []
    if x["problems"]:
        out += ["## " + L("Could not be measured", "Phần không đo được"), ""] + ["- " + cell(p) for p in x["problems"]] + [""]
    return out + ["---", L("Not visible from outside: click-through rate, true retention, traffic sources, revenue.",
                           "Không thấy được từ bên ngoài: CTR, đường giữ chân thật, nguồn traffic, doanh thu."),
                  "", L("Next: ask Claude to write the formula from this folder (skill `analyze-" + x["type"] + "`).",
                        "Tiếp theo: nhờ Claude viết công thức từ thư mục này (skill `analyze-" + x["type"] + "`)."), ""]


def video(x, folder, lang):
    L = picker(lang)
    b, sp, vi, q = x["baseline"], x["speech"], x["visual"], x["quiet"]
    o = [f"# {cell(x['title'])}", "", f"{cell(x['channel'])} · {date(x['upload_date'])} · {clock(x['duration'])} · {x['url']}", "",
         L("Measured", "Đo lúc") + f" {x['measured_at']}", ""]
    if (folder / "thumbnail.jpg").exists():
        o += ["![thumbnail](thumbnail.jpg)", ""]
    o += ["## " + L("Reach", "Sức lan"), ""]
    rows = [[L("Views", "Lượt xem"), num(x["views"])], [L("Views per day since upload", "View mỗi ngày từ lúc đăng"), num(x["views_per_day"])],
            [L("Subscribers now", "Sub hiện tại"), num(x["subscribers"])],
            [L("Views per subscriber", "View / sub"), times(x["views_per_subscriber"])],
            [L("Likes / views", "Like / view"), pct(x["like_rate"])], [L("Comments / views", "Bình luận / view"), pct(x["comment_rate"])]]
    if b:
        rows.insert(2, [L(f"Against the channel median ({b['count']} other recent {b['kind']}, {num(b['median_views'])} views)",
                          f"So với trung vị kênh ({b['count']} {b['kind']} gần đây khác, {num(b['median_views'])} view)"), "**" + times(x["outlier"]) + "**"])
    o += table([L("Measure", "Chỉ số"), L("Value", "Giá trị")], rows)
    o += ["## Hook", "", "**0–10s**", "", quote(x["hook_0_10"]), "", "**10–30s**", "", quote(x["hook_10_30"]), ""]
    if (folder / "hook.jpg").exists():
        span = min(30, x["duration"])
        o += [L(f"30 frames over the first {span:.0f}s, one every {span / 30:.1f}s:", f"30 khung hình trong {span:.0f} giây đầu, mỗi {span / 30:.1f} giây một khung:"), "", "![hook](hook.jpg)", ""]
    o += ["## " + L("Pace", "Nhịp"), ""]
    rows = []
    if sp:
        rows += [[L("Words per minute", "Số từ / phút"), str(sp["wpm"])],
                 [L("Words per minute, by tenth of the video", "Số từ / phút theo từng 1/10 video"), " ".join(map(str, sp["wpm_by_tenth"]))],
                 [L("First number spoken at", "Con số đầu tiên được nói ở giây"), "–" if sp["first_number_at"] is None else str(sp["first_number_at"])]]
    if vi:
        rows += [[L("Cuts per minute", "Số lần cắt cảnh / phút"), str(vi["cuts_per_minute"])],
                 [L("Median / longest shot", "Cảnh trung vị / dài nhất"), f"{vi['median_shot']}s / {vi['longest_shot']}s"],
                 [L("Cuts in the first 30s", "Số lần cắt trong 30 giây đầu"), str(vi["cuts_first_30s"])]]
        if vi["measured_seconds"] < x["duration"] - 5:
            rows.append([L("Part measured", "Phần đã đo"), clock(vi["measured_seconds"])])
    mv = x.get("movement")
    if mv:
        rows += [[L("Seconds in which the picture visibly changed", "Số giây hình thay đổi rõ"), pct(mv["changed_share"], 0)],
                 [L("Longest still stretch", "Đoạn hình đứng yên lâu nhất"), f"{mv['longest_still']}s"]]
    if q:
        rows.append([L("Quiet moments (over 0.4s)", "Khoảng lặng (trên 0,4 giây)"), f"{q['count']} ({q['seconds']}s)"])
    o += table([L("Measure", "Chỉ số"), L("Value", "Giá trị")], rows) if rows else ["–", ""]
    if vi:
        o += [L("Cuts are whole-picture changes only. Screen recordings and split screens swap windows without cutting, so read this together with the picture changes and the sheets.",
                "Chỉ tính là cắt khi cả khung hình đổi. Video quay màn hình thường thay cửa sổ mà không cắt, nên hãy đọc cùng chỉ số hình thay đổi và bảng khung hình."), ""]
    o += ["## " + L("Structure", "Cấu trúc"), ""]
    o += [f"- {clock(c['start'])} {cell(c['title'])}" for c in x["chapters"]] or [L("No chapters. Read transcript.txt.", "Không có chapter. Xem transcript.txt.")]
    if (folder / "overview.jpg").exists():
        o += ["", L("30 frames spread over the measured part:", "30 khung hình trải đều phần đã đo:"), "", "![overview](overview.jpg)"]
    if x["duration"] > 45:
        o += ["", "**" + L("Last 30 seconds", "30 giây cuối") + "**", "", quote(x["ending"])]
    o += [""]
    o += ["## " + L("Most replayed", "Đoạn được xem lại nhiều nhất"), ""]
    if x["replay_peaks"]:
        for p in x["replay_peaks"]:
            o += [f"**{clock(p['start'])}** ({p['value']})", "", quote(p["said"]), ""]
        o += [L("This shows rewatching, not retention. The first 5% is left out.", "Đây là mức xem lại, không phải tỷ lệ giữ chân. Đã bỏ 5% đầu video."), ""]
    else:
        o += [L("YouTube shows no replay graph for this video.", "YouTube không có biểu đồ xem lại cho video này."), ""]
    o += ["## " + L("Top comments", "Bình luận nổi bật"), ""] + [f"- **{num(c['likes'])}** {cell(c['text'])[:300]}" for c in x["top_comments"][:10]] + [""]
    if x["links"]:
        o += ["## " + L("Links in the description", "Link trong mô tả"), ""] + [f"- {l['kind']}: {cell(l['url'])}" for l in x["links"][:15]] + [""]
    return "\n".join(o + tail(x, L))


NAMES = {"number": ("number", "có số"), "question": ("question", "câu hỏi"), "brackets": ("brackets", "có ngoặc"),
         "caps_word": ("ALL-CAPS word", "từ VIẾT HOA"), "first_person": ("I / my / we", "I / my / we"),
         "how_to": ("“how”", "“how”"), "money": ("money amount", "số tiền"), "free": ("“free”", "“free”")}


def channel(x, lang):
    L = picker(lang)
    o = [f"# {cell(x['channel'])}", "", f"{x['url']} · {num(x['subscribers'])} " + L("subscribers", "sub") + " · " + L("measured", "đo lúc") + f" {x['measured_at']}", ""]
    for kind, t in x["tabs"].items():
        o += [f"## {'Shorts' if kind == 'shorts' else L('Long videos', 'Video dài')}", ""]
        o += table([L("Measure", "Chỉ số"), L("Value", "Giá trị")], [
            [L("Recent uploads read", "Số video gần đây đã đọc"), str(t["count"])], [L("Median views", "View trung vị"), num(t["median_views"])],
            [L("Uploads per week", "Số video / tuần"), "–" if t["uploads_per_week"] is None else str(t["uploads_per_week"])],
            [L("Outliers ≥3× / ≥10×", "Outlier ≥3× / ≥10×"), f"{t['outliers_3x']} / {t['outliers_10x']}"]])
        for key, name in (("top", L("Top 5", "5 video cao nhất")), ("low", L("Bottom 5 (at least 14 days old)", "5 video thấp nhất (đã đăng ít nhất 14 ngày)"))):
            o += ["### " + name, ""]
            o += table([L("Video", "Video"), "View", L("× median", "× trung vị"), L("Date", "Ngày đăng"), L("Length", "Dài")],
                       [[f"[{cell(r['title']).replace('[', '(').replace(']', ')')}]({watch(r['id'])})", num(r["views"]), times(r["outlier"]),
                         date(r.get("upload_date")), clock(r["duration"]) if r["duration"] else "–"] for r in t[key]]) if t[key] else ["–", ""]
        c = t["compare"]
        o += ["### " + L("Winners against losers", "Nhóm thắng so với nhóm thua"), "",
              L(f"Top {c['n_winners']} and bottom {c['n_losers']} by views; videos under 14 days old are left out.",
                f"{c['n_winners']} video cao nhất và {c['n_losers']} video thấp nhất; đã bỏ video dưới 14 ngày."), ""]
        rows = [[NAMES[r["feature"]][lang == "vi"], pct(r["winners"], 0), pct(r["losers"], 0), "✔" if r["differs"] else ""] for r in c["titles"]]
        rows += [[L("title length (characters)", "độ dài tiêu đề (ký tự)"), num(c["title_length"][0]), num(c["title_length"][1]), ""],
                 [L("video length", "độ dài video"), *[clock(d) if d else "–" for d in c["duration"]], ""]]
        o += table([L("Title has…", "Tiêu đề…"), L("Winners", "Thắng"), L("Losers", "Thua"), L("Differs", "Khác biệt")], rows)
        o += [L("✔ = at least 30 points apart. It is a lead to check, not proof. What both groups share is not the secret.",
                "✔ = lệch ít nhất 30 điểm %. Đây là manh mối cần kiểm tra, chưa phải bằng chứng. Điều cả hai nhóm đều có thì không phải bí quyết.")
              if c["enough_data"] else L("Too few videos to mark differences (8 per group needed).", "Quá ít video để kết luận khác biệt (cần 8 video mỗi nhóm)."), ""]
        p = t["turning_point"]
        o += ["### " + L("Turning point", "Điểm bật"), ""]
        if p:
            o += [L(f"Around {date(p['date'])} the median went from {num(p['before'])} to {num(p['after'])} views ({p['ratio']}×).",
                    f"Khoảng {date(p['date'])}, view trung vị từ {num(p['before'])} lên {num(p['after'])} ({p['ratio']}×)."), "",
                  "**" + L("Just before", "Ngay trước") + "**", ""] + ["- " + cell(s) for s in p["last_before"]]
            o += ["", "**" + L("First after", "Ngay sau") + "**", ""] + [f"- {cell(r['title'])} ({num(r['views'])})" for r in p["first_after"]] + [""]
        else:
            o += [L("No split in these uploads where the median at least doubles.", "Không có mốc nào mà view trung vị tăng từ gấp đôi trở lên trong số video này."), ""]
        if t["links"]:
            o += ["### " + L("Links in descriptions", "Link trong mô tả") + f" ({t['pages_read']} video)", ""]
            o += [f"- {k}: " + ", ".join(f"{cell(u)} ({n})" for u, n in v) for k, v in t["links"].items()] + [""]
    return "\n".join(o + tail(x, L))


def niche(x, lang):
    L = picker(lang)
    o = [f"# {L('Niche', 'Ngách')}: {cell(x['query'])}", "", L("Measured", "Đo lúc") + f" {x['measured_at']}", ""]
    o += table([L("Video", "Video"), L("Channel", "Kênh"), "View", L("Channel median", "Trung vị kênh"), L("× median", "× trung vị")],
               [[f"[{cell(r['title']).replace('[', '(').replace(']', ')')}]({watch(r['id'])})", cell(r["channel"]), num(r["views"]),
                 num(r["channel_median"]), times(r["outlier"])] for r in x["results"]])
    o += [L("Search results are not the whole niche: videos that failed rarely show up here.",
            "Kết quả tìm kiếm không phải toàn bộ ngách: video thất bại hiếm khi xuất hiện ở đây."), ""]
    return "\n".join(o)
