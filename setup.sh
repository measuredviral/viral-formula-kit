#!/bin/sh
# Creates .venv and installs yt-dlp. Needs Python 3.10+ and ffmpeg.
set -e
cd "$(dirname "$0")"
for P in ${PYTHON:-} python3.14 python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$P" >/dev/null 2>&1 && "$P" -c 'import sys; sys.exit(sys.version_info < (3,10))'; then
    "$P" -m venv .venv
    .venv/bin/python -m pip install -q --upgrade "yt-dlp[default]"
    exec ./formula doctor
  fi
done
echo "Python 3.10 or newer was not found. Install it, or run: PYTHON=/path/to/python ./setup.sh" >&2
exit 1
