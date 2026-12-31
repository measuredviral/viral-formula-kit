# Viral Formula Kit

Measures why YouTube videos and channels work. Python standard library + yt-dlp + ffmpeg.

- `formula` → `formula_kit/cli.py` (commands), `fetch.py` (YouTube and ffmpeg), `measure.py` (pure maths), `report.py` (Markdown, en/vi).
- To analyse, follow `.claude/skills/analyze-video/SKILL.md` or `.claude/skills/analyze-channel/SKILL.md`.
- Reports hold measured facts only. Interpretation goes into `formula.md`, with hypotheses labelled.
- Results are saved in `out/` (not in git). They contain other people's titles, comments and stills: do not publish that folder.
- After changing `measure.py`: `python3 -m unittest`.
