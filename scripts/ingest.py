#!/usr/bin/env python3
"""Turn a video link (Instagram, YouTube, TikTok, X, ...) or a local file into a
study pack: video, timestamped transcript, key frames, contact sheets and a
timeline that lines up what is said with what is on screen.

Usage:
  python3 -I ingest.py <url-or-file> [--out DIR] [--cookies-browser chrome]
                       [--max-frames 60] [--scene 0.27] [--lang auto]

Prints the pack folder on the last line. Stdlib only.
"""
import argparse, json, os, re, shutil, subprocess, sys, datetime, glob

HOME = os.path.expanduser("~")
DEFAULT_OUT = os.path.join(HOME, "Documents", "Video Lessons")
MODEL_DIR = os.path.join(HOME, ".cache", "video-learn", "models")
MODEL_CANDIDATES = [
    os.environ.get("VIDEO_LEARN_MODEL", ""),
    os.path.join(MODEL_DIR, "ggml-large-v3-turbo-q5_0.bin"),
    os.path.join(MODEL_DIR, "ggml-large-v3-turbo.bin"),
    os.path.join(MODEL_DIR, "ggml-base.en.bin"),
    os.path.join(MODEL_DIR, "ggml-base.bin"),
]
FFMPEG_FULL = "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg"  # has drawtext
FONT = "/System/Library/Fonts/Supplemental/Arial.ttf"


def log(msg):
    print(f"[video-learn] {msg}", file=sys.stderr, flush=True)


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def need(tool):
    if not shutil.which(tool):
        sys.exit(f"missing tool: {tool} (brew install {tool})")


def slugify(s, n=50):
    s = re.sub(r"[^\w\s-]", "", s or "").strip().lower()
    return re.sub(r"[\s_-]+", "-", s)[:n].strip("-") or "video"


def fmt_ts(sec):
    sec = max(0, float(sec))
    h, rem = divmod(int(sec), 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def download(url, work, cookies_browser):
    tmpl = os.path.join(work, "video.%(ext)s")
    base = ["yt-dlp", "--no-playlist", "--write-info-json", "--no-progress",
            "-f", "bv*[height<=720]+ba/b[height<=720]/bv*+ba/b",
            "--merge-output-format", "mp4", "-o", tmpl]
    attempts = [base]
    if cookies_browser:
        attempts = [base + ["--cookies-from-browser", cookies_browser]]
    last = None
    for cmd in attempts:
        log("downloading " + url)
        last = run(cmd + [url])
        vids = [p for p in glob.glob(os.path.join(work, "video.*"))
                if not p.endswith(".json")]
        if last.returncode == 0 and vids:
            return vids[0]
    err = (last.stderr or "").strip().splitlines()[-5:]
    hint = ""
    if "instagram" in url and not cookies_browser:
        hint = ("\nInstagram often needs a login. Re-run with "
                "--cookies-browser chrome (or safari/firefox) to use the "
                "browser where you are signed in to Instagram.")
    sys.exit("download failed:\n" + "\n".join(err) + hint)


def probe_duration(path):
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", path])
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def transcribe(video, work, lang):
    model = next((m for m in MODEL_CANDIDATES if m and os.path.exists(m)), None)
    wav = os.path.join(work, "audio.wav")
    run(["ffmpeg", "-y", "-v", "error", "-i", video, "-vn", "-ar", "16000",
         "-ac", "1", "-c:a", "pcm_s16le", wav])
    if not os.path.exists(wav) or os.path.getsize(wav) < 2000:
        log("no audio track")
        return []
    if not model or not shutil.which("whisper-cli"):
        log("no whisper model / whisper-cli; skipping transcript. Run setup.sh "
            "or set VIDEO_LEARN_MODEL to a ggml model file")
        return []
    if model.endswith(".en.bin"):
        lang = "en"
    log(f"transcribing with {os.path.basename(model)}")
    prefix = os.path.join(work, "transcript")
    r = run(["whisper-cli", "-m", model, "-f", wav, "-l", lang, "-oj",
             "-osrt", "-ovtt", "-otxt", "-of", prefix, "-np"])
    if r.returncode != 0:
        log("whisper failed: " + r.stderr[-400:])
        return []
    os.remove(wav)
    with open(prefix + ".json", encoding="utf-8", errors="replace") as f:
        data = json.load(f)
    segs = []
    for s in data.get("transcription", []):
        t = s.get("text", "").strip()
        if not t or not re.search(r"\w", t) or re.fullmatch(r"\[.*\]|\(.*\)", t):
            continue
        segs.append({"start": s["offsets"]["from"] / 1000.0,
                     "end": s["offsets"]["to"] / 1000.0, "text": t})
    return segs


def scene_times(video, threshold):
    r = run(["ffmpeg", "-v", "info", "-i", video, "-vf",
             f"select='gt(scene,{threshold})',showinfo", "-f", "null", "-"])
    return [float(m) for m in re.findall(r"pts_time:([\d.]+)", r.stderr)]


def pick_times(duration, scenes, max_frames):
    # regular sampling: ~every 2s for short clips, wider for long videos
    step = max(2.0, duration / max(1, max_frames * 0.6))
    regular = [i * step for i in range(int(duration // step) + 1)]
    cand = sorted(set([0.3] + scenes + regular))
    min_gap = max(1.0, duration / (max_frames * 1.5))
    picked = []
    for t in cand:
        if t >= duration - 0.1:
            continue
        if not picked or t - picked[-1] >= min_gap:
            picked.append(t)
    if len(picked) > max_frames:  # thin evenly, keep scene changes first
        keep = set()
        sc = [t for t in picked if any(abs(t - s) < 0.01 for s in scenes)]
        for t in sc[:max_frames]:
            keep.add(t)
        rest = [t for t in picked if t not in keep]
        room = max_frames - len(keep)
        if room > 0 and rest:
            stride = len(rest) / room
            keep.update(rest[int(i * stride)] for i in range(room))
        picked = sorted(keep)
    return picked


def extract_frames(video, times, frames_dir):
    os.makedirs(frames_dir, exist_ok=True)
    out = []
    for t in times:
        name = f"f_{int(t // 60):02d}m{t % 60:05.2f}s.jpg"
        p = os.path.join(frames_dir, name)
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", video,
             "-frames:v", "1", "-vf", "scale='min(960,iw)':-2", "-q:v", "3", p])
        if os.path.exists(p):
            out.append((t, p))
    return out


def contact_sheets(frames, sheets_dir, per=None):
    os.makedirs(sheets_dir, exist_ok=True)
    ff = FFMPEG_FULL if os.path.exists(FFMPEG_FULL) else "ffmpeg"
    label = os.path.exists(FFMPEG_FULL) and os.path.exists(FONT)
    thumbs_dir = os.path.join(sheets_dir, "_thumbs")
    os.makedirs(thumbs_dir, exist_ok=True)
    w, h = 480, 270
    if frames:
        r = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                 "stream=width,height", "-of", "csv=p=0", frames[0][1]])
        try:
            fw, fh = map(int, r.stdout.strip().split(","))
            if fh > fw:  # vertical (Reels, Shorts, TikTok)
                w, h = 300, 532
        except ValueError:
            pass
    box = f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2"
    thumbs = []
    for n, (t, p) in enumerate(frames):
        th = os.path.join(thumbs_dir, f"t_{n:04d}.jpg")
        vf = box
        if label:
            txt = fmt_ts(t).replace(":", "\\:")
            vf += (f",drawtext=fontfile={FONT}:text='{txt}':x=6:y=6:fontsize=22:"
                   "fontcolor=yellow:box=1:boxcolor=black@0.65:boxborderw=4")
        r = run([ff, "-y", "-v", "error", "-i", p, "-vf", vf, "-q:v", "3", th])
        if r.returncode != 0:
            run([ff, "-y", "-v", "error", "-i", p, "-vf", box, "-q:v", "3", th])
        thumbs.append((t, th))
    per = per or (8 if h > w else 9)
    sheets = []
    for i in range(0, len(thumbs), per):
        chunk = thumbs[i:i + per]
        cols = 4 if h > w else 3
        rows = (len(chunk) + cols - 1) // cols
        lst = os.path.join(thumbs_dir, "list.txt")
        blank = os.path.join(thumbs_dir, "blank.jpg")
        if len(chunk) < cols * rows and not os.path.exists(blank):
            run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                 f"color=c=black:s={w}x{h}", "-frames:v", "1", blank])
        with open(lst, "w") as f:
            for _, th in chunk:
                f.write(f"file '{th}'\n")
            for _ in range(cols * rows - len(chunk)):  # tile needs a full grid
                f.write(f"file '{blank}'\n")
        out = os.path.join(sheets_dir, f"sheet_{i // per + 1:02d}.jpg")
        run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst,
             "-vf", f"tile={cols}x{rows}:padding=4:color=black",
             "-frames:v", "1", "-q:v", "3", out])
        if os.path.exists(out):
            sheets.append((chunk[0][0], chunk[-1][0], out))
    shutil.rmtree(thumbs_dir, ignore_errors=True)
    return sheets


def write_timeline(pack, info, duration, segs, frames, sheets):
    lines = [f"# {info.get('title') or 'Video'}", ""]
    meta = [("Source", info.get("webpage_url") or info.get("original_url")),
            ("Creator", info.get("uploader") or info.get("channel")),
            ("Posted", info.get("upload_date")),
            ("Length", fmt_ts(duration)),
            ("Frames", f"{len(frames)} key frames, {len(sheets)} contact sheets")]
    lines += [f"- **{k}:** {v}" for k, v in meta if v]
    desc = (info.get("description") or "").strip()
    if desc:
        lines += ["", "## Caption / description", "", desc[:3000]]
    lines += ["", "## Contact sheets", ""]
    lines += [f"- `{os.path.relpath(p, pack)}` — {fmt_ts(a)} to {fmt_ts(b)}"
              for a, b, p in sheets]
    lines += ["", "## Timeline (speech + frames, in order)", ""]
    events = [(s["start"], 0, s) for s in segs] + [(t, 1, p) for t, p in frames]
    for t, kind, x in sorted(events, key=lambda e: (e[0], e[1])):
        if kind == 0:
            lines.append(f"[{fmt_ts(x['start'])}–{fmt_ts(x['end'])}] {x['text']}")
        else:
            lines.append(f"    🖼 {fmt_ts(t)}  `{os.path.relpath(x, pack)}`")
    if not segs:
        lines += ["", "_No speech found — rely on frames and on-screen text._"]
    with open(os.path.join(pack, "timeline.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--cookies-browser", default=os.environ.get("VIDEO_LEARN_COOKIES"))
    ap.add_argument("--max-frames", type=int, default=60)
    ap.add_argument("--scene", type=float, default=0.27)
    ap.add_argument("--lang", default="auto")
    a = ap.parse_args()
    a.out = os.path.abspath(os.path.expanduser(a.out))  # concat lists need absolute paths
    for t in ("ffmpeg", "ffprobe"):
        need(t)

    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    work = os.path.join(a.out, f"_incoming_{stamp}")
    os.makedirs(work, exist_ok=True)

    info = {}
    if os.path.exists(a.source):
        video = os.path.join(work, "video" + os.path.splitext(a.source)[1])
        shutil.copy2(a.source, video)
        info = {"title": os.path.splitext(os.path.basename(a.source))[0]}
    else:
        need("yt-dlp")
        video = download(a.source, work, a.cookies_browser)
        ij = os.path.join(work, "video.info.json")
        if os.path.exists(ij):
            with open(ij, encoding="utf-8") as f:
                full = json.load(f)
            keep = ("title", "uploader", "channel", "upload_date", "duration",
                    "description", "webpage_url", "original_url", "view_count",
                    "like_count", "tags", "extractor")
            info = {k: full.get(k) for k in keep if full.get(k) is not None}
            os.remove(ij)
            with open(os.path.join(work, "info.json"), "w") as f:
                json.dump(info, f, indent=2)

    title = info.get("title") or info.get("description", "")[:60]
    pack = os.path.join(a.out, f"{stamp[:10]}_{slugify(info.get('uploader',''),20)}_{slugify(title)}".replace("__", "_"))
    if os.path.exists(pack):
        pack += stamp[10:]
    os.rename(work, pack)
    video = os.path.join(pack, os.path.basename(video))

    duration = probe_duration(video)
    log(f"duration {fmt_ts(duration)}")
    segs = transcribe(video, pack, a.lang)
    log(f"{len(segs)} transcript segments")
    scenes = scene_times(video, a.scene)
    times = pick_times(duration, scenes, a.max_frames)
    log(f"{len(scenes)} scene changes, extracting {len(times)} frames")
    frames = extract_frames(video, times, os.path.join(pack, "frames"))
    sheets = contact_sheets(frames, os.path.join(pack, "sheets"))
    write_timeline(pack, info, duration, segs, frames, sheets)
    print(pack)


if __name__ == "__main__":
    main()
