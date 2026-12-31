# Viral Formula Kit

Paste a YouTube link. Get the numbers behind it, then let Claude turn them into a formula you can use for your own idea.

[Hướng dẫn tiếng Việt](HUONG-DAN.md)

## Install

```sh
git clone https://github.com/measuredviral/viral-formula-kit.git
cd viral-formula-kit
./setup.sh
```

You need Python 3.10+, [ffmpeg](https://ffmpeg.org/download.html) and, recommended, Node.js. macOS and Linux; on Windows use WSL.

## Use

Open the folder in Claude Code and write:

> Analyse this video: https://www.youtube.com/watch?v=...

Or only collect the numbers:

```sh
./formula video "https://www.youtube.com/watch?v=..."
./formula channel @handle
./formula niche "3d animation tutorial"
```

Add `--lang vi` for Vietnamese reports.

| Command | What you get |
|---|---|
| `video` | views against the channel's median, hook, speech speed, cuts, most replayed moments, top comments, picture sheets, transcript |
| `channel` | outliers, best and weakest videos, what separates them, turning point, how the channel earns |
| `niche` | search results ranked by how far each video beat its own channel |

## What it cannot see

Click-through rate, retention, traffic sources and income are private to the channel owner. The kit never guesses them.

## Fair use of the results

Learn the structure, not the content: do not reuse someone's characters, script, footage or artwork. The kit reads public pages with yt-dlp and deletes its temporary 360p copy after measuring. Downloading may conflict with YouTube's terms; `--no-download` skips that step.

## Who makes this

The YouTube channel [Measured Viral](https://www.youtube.com/@MeasuredViral). Each video measures a channel that is taking off, rebuilds its formula with an original story, and reports how the rebuild did. If the kit helped you, subscribing helps the next one happen.

Found a bug? Open an issue with the command you ran and the message you got.

Not affiliated with YouTube, Google or Anthropic. [MIT license](LICENSE).
