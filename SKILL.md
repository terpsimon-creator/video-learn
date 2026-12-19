---
name: video-learn
description: Watch a video from a pasted link (Instagram Reel/post, YouTube, Shorts, TikTok, X, Loom, Vimeo) or a local video file and learn from it - downloads it, transcribes the speech with timestamps, pulls key frames at scene changes, lines up what is said with what is on screen, writes a lesson, judges how useful it is, and decides for itself whether to save it as a reusable skill, update an existing skill, or just keep the lesson. Also use to recall what past videos taught ("what did I learn about X", "that video about Y"). Use whenever the user pastes a video URL, says "watch this", "learn this", "break this video down", "what does this video teach", or wants frame-by-frame analysis of a tutorial about AI, trading, business or any skill.
---

# Video → lesson → learned ability

For people who learn from short tutorials (AI tools, trading setups, business tactics). Instead of downloader sites, uploads and transcription apps, they paste a link and you watch it.

**First run:** if `yt-dlp`, `ffmpeg` or `whisper-cli` is missing, or the script says it found no Whisper model, run `bash ~/.claude/skills/video-learn/setup.sh` (ask the user first: it installs Homebrew packages and downloads a ~550 MB speech model).

## 1. Ingest (one command)

```bash
python3 -I ~/.claude/skills/video-learn/scripts/ingest.py "<URL or file path>"
```

Run it in the background for anything longer than ~10 minutes. The last line printed is the **pack folder** (under `~/Documents/Video Lessons/`). It contains:

- `video.mp4` — the clip
- `timeline.md` — **read this first**: title, creator, caption, then every transcript line interleaved with the frame files at the same moments
- `sheets/sheet_NN.jpg` — 3×3 contact sheets of the key frames, each tile stamped with its time
- `frames/f_MMmSS.SSs.jpg` — full-size key frames (scene changes + regular samples)
- `transcript.srt / .vtt / .txt / .json` — timestamped transcript
- `info.json` — metadata

Options: `--max-frames 120` for dense screen-recordings, `--scene 0.2` to catch subtler cuts, `--lang en` to force a language, `--out DIR`.

**Instagram login:** if the download fails with a login/"rate-limit" error, tell the user and ask before retrying with `--cookies-browser chrome` (or `safari`, `firefox`) — this reads their Instagram session from that browser, locally, so yt-dlp can fetch the Reel. Once they agree, they can make it the default by setting `VIDEO_LEARN_COOKIES=chrome`. Never do this without asking.

## 2. Watch it

1. Read `timeline.md` in full.
2. Look at **every** contact sheet (Read the image). This is the "frame-by-frame" pass at a glance.
3. Open full-size frames wherever detail matters: chart settings, indicator values, code, prompts, UI menus, slide text, numbers. Tutorials hide the real content in on-screen text the speaker never says out loud — transcribe that text.
4. If a stretch moves fast (a click-through, a chart being drawn), pull extra frames for that window:
   `ffmpeg -ss 00:41 -to 00:47 -i video.mp4 -vf fps=2,scale=960:-2 frames/extra_%03d.jpg`

## 3. Write the lesson

Save `lesson.md` in the pack folder:

- **TL;DR** — what this teaches, in 2–3 lines
- **Step-by-step** — the actual procedure, each step tagged with its timestamp `[01:23]` and what is shown on screen at that moment (tool names, settings, exact values, prompts, code)
- **On-screen details the speaker didn't say** — text, numbers, settings read from frames
- **Claims to check** — anything that sounds too good, outdated, or unverified (especially trading win-rates and "make $X" claims). Say plainly what is opinion vs. demonstrated.
- **How to apply it** — concrete next actions for the user's own work (AI workflows, trading/Pine Script, their business)
- **Source** — link, creator, date

Then give the user the TL;DR and the steps in chat, with a link to `lesson.md`.

## 4. Judge it and decide: skill, update, or lesson only

Don't ask the user whether to make a skill. Decide, act, and tell them what you chose and why in one or two lines. They can overrule you.

**First check what the user can actually use.** Run `ls ~/.claude/skills`, look at the connectors and plugins this session has, and check the local tools (`command -v ...`). Use web search for prices or free tiers when the method depends on a paid service.

**Score the video on these points** and write them into the lesson's Verdict section:

| Point | Ask |
|---|---|
| Repeatable | Is there a procedure someone could follow again: steps, settings, prompts, code, a checklist? Or is it news, opinion, a showcase or a teaser? |
| Complete | Does the video (with frames and caption) give enough to do it? "Comment X for the link" funnels and hidden steps fail this. |
| Usable now | Does the user have the tools or accounts, or a free or local equivalent? Note what's missing and what it costs. |
| Relevant | Does it serve the user's work: AI workflows, trading/Pine Script, their business and content? |
| Trustworthy | Is it demonstrated, not just claimed? Sponsored hype, win-rate claims and "make $X" claims lower this. |
| New | Is it already covered by an existing skill or lesson? `grep -ril <keywords> ~/.claude/skills ~/Documents/Video\ Lessons/*/lesson.md` |

**Decide:**
- **Create a skill** only if it's Repeatable, Complete, Relevant and New, and Usable now (or usable with a free or local substitute you can name). Write `~/.claude/skills/<short-kebab-name>/SKILL.md`. The frontmatter needs `name` and a `description` that says *when* to use it. The body covers: the procedure as imperative steps, exact settings, prompts and code, pitfalls, what it needs (tools, accounts, cost), and `Source:` lines linking the video and `lesson.md`. Write it as a general ability, not a summary of one video. Teach the method and note the tool used as one option.
- **Update an existing skill** if one already covers the topic. Add the new technique, settings or warnings, and add a Source line. Never make a near-duplicate.
- **Lesson only** for everything else: teasers, showcases, news, opinion, ideas that need a tool the user doesn't have, unverified claims. The lesson still counts as retained knowledge (see step 5).
- **Trading strategies and indicators:** never turn a claimed edge straight into a skill. Keep the lesson, and offer to build and backtest it (with a Pine Script or backtesting skill if one is installed). Make a skill only after a backtest supports it.

## 5. Retain it

Every video leaves a record, whatever the decision:

1. Add a `## Verdict` section to `lesson.md`: the decision, the score on each point (✅/⚠️/❌ with a short reason), what would change the decision (e.g. "make a skill if the user gets a Higgsfield account"), and **Key takeaways**: 3–5 bullets that stand on their own.
2. Add a row to `~/Documents/Video Lessons/INDEX.md`. Columns: `| Date | Creator | Title | Topic tags | Decision | Key takeaway | Folder |`. Tags are short and searchable (e.g. `ai-video, higgsfield, talking-head, content`).

**Recall:** when the user asks about a topic that past videos might cover, or you're about to work on one (AI video, a trading setup, a business tactic), search `INDEX.md` and the `lesson.md` files first, and cite the lesson you use.

## Notes

- Everything runs locally (yt-dlp, ffmpeg, whisper.cpp large-v3-turbo). Nothing is uploaded.
- To use a different Whisper model, set `VIDEO_LEARN_MODEL=/path/to/ggml-model.bin`.
- Only download videos for personal study; don't republish them.
- If no speech is found (music-only Reels), the lesson comes from frames and on-screen text alone — say so.
