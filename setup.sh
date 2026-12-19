#!/usr/bin/env bash
# video-learn setup: installs yt-dlp, ffmpeg and whisper.cpp with Homebrew,
# and downloads a Whisper speech model.
#   bash setup.sh           # large-v3-turbo (~550 MB, best accuracy, fast on Apple Silicon)
#   bash setup.sh --small   # base.en (~140 MB, English only, lower accuracy)
set -euo pipefail

MODEL_DIR="$HOME/.cache/video-learn/models"
BASE_URL="https://huggingface.co/ggerganov/whisper.cpp/resolve/main"
MODEL="ggml-large-v3-turbo-q5_0.bin"
[ "${1:-}" = "--small" ] && MODEL="ggml-base.en.bin"

echo "== video-learn setup =="

if ! command -v brew >/dev/null 2>&1; then
  echo "Homebrew is required. Install it from https://brew.sh, then re-run this script."
  exit 1
fi

for pkg in yt-dlp ffmpeg whisper-cpp; do
  if brew list --formula "$pkg" >/dev/null 2>&1; then
    echo "✓ $pkg already installed"
  else
    echo "→ installing $pkg"
    brew install "$pkg"
  fi
done

# Optional: ffmpeg-full adds the drawtext filter, used to stamp times on contact sheets.
if ! brew list --formula ffmpeg-full >/dev/null 2>&1; then
  echo "ℹ︎ Optional: 'brew install ffmpeg-full' adds timestamps on contact-sheet tiles."
fi

command -v python3 >/dev/null 2>&1 || { echo "→ installing python"; brew install python; }

mkdir -p "$MODEL_DIR"
if ls "$MODEL_DIR"/ggml-*.bin >/dev/null 2>&1; then
  echo "✓ Whisper model present: $(ls "$MODEL_DIR"/ggml-*.bin | head -1)"
else
  echo "→ downloading Whisper model $MODEL"
  curl -L --fail --progress-bar -o "$MODEL_DIR/$MODEL.part" "$BASE_URL/$MODEL"
  mv "$MODEL_DIR/$MODEL.part" "$MODEL_DIR/$MODEL"
  echo "✓ saved to $MODEL_DIR/$MODEL"
fi

echo
echo "All set. In Claude Code, paste a video link and say \"watch this\"."
