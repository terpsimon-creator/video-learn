# video-learn — a Claude Code skill that watches videos for you

Paste an Instagram Reel, YouTube, Shorts, TikTok, X, Loom or Vimeo link into Claude Code. Claude will:

1. **Download it.** No downloader websites.
2. **Transcribe it** with timestamps, locally with whisper.cpp.
3. **Pull key frames** at scene changes and build time-stamped contact sheets.
4. **Line up speech with what's on screen** in a single `timeline.md`.
5. **Watch it frame by frame**, reading on-screen text, settings, prompts, code and chart values the speaker never says.
6. **Write a lesson**: step-by-step with timestamps, claims to check, and how to apply it.
7. **Decide what to keep.** It scores the video (repeatable, complete, usable with your tools, relevant, trustworthy, new) and then either **creates a new skill**, **updates an existing one**, or **keeps the lesson only**. Every lesson goes into a searchable index, so Claude can recall it later ("what did I learn about X?").

Everything runs on your Mac. No API keys, no uploads, free.

## Install (macOS, Claude Code)

```bash
git clone https://github.com/terpsimon-creator/video-learn ~/.claude/skills/video-learn
bash ~/.claude/skills/video-learn/setup.sh
```

`setup.sh` installs `yt-dlp`, `ffmpeg` and `whisper-cpp` with [Homebrew](https://brew.sh), and downloads the Whisper large-v3-turbo model (~550 MB) to `~/.cache/video-learn/models/`. Use `bash setup.sh --small` for a lighter English-only model (~140 MB).

Restart Claude Code (or start a new session) so it picks up the skill.

## Use

Paste a link and say something like:

> watch this https://www.instagram.com/reel/…

Each video gets a folder in `~/Documents/Video Lessons/`:

```
2026-12-19_creator_title/
  video.mp4
  timeline.md        ← transcript interleaved with frame references
  lesson.md          ← Claude's write-up + verdict
  sheets/            ← contact sheets (time-stamped grids of key frames)
  frames/            ← full-size key frames
  transcript.srt/.vtt/.txt/.json
  info.json
```

`~/Documents/Video Lessons/INDEX.md` lists every video with its tags, its verdict and the main takeaway.

You can also run the pipeline without Claude:

```bash
python3 ~/.claude/skills/video-learn/scripts/ingest.py "<url or file>" [--max-frames 120] [--scene 0.2] [--lang en] [--out DIR]
```

## Notes

- **Instagram:** public Reels usually download without logging in. If one fails, Claude will ask before retrying with `--cookies-browser chrome`. That uses the Instagram login in your own browser, locally.
- **Other models:** set `VIDEO_LEARN_MODEL=/path/to/ggml-*.bin` to use any whisper.cpp model.
- **Updating:** `git -C ~/.claude/skills/video-learn pull`
- Download videos for personal study only, and respect creators' rights. Don't republish their content.

## License

MIT
