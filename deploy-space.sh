#!/usr/bin/env bash
# Publish the committed PatchPulse website to a Hugging Face Space.
# Usage: ./deploy-space.sh <huggingface-username>
# Needs the hf CLI, logged in once with `hf auth login`. Creates the Space on first run.
set -euo pipefail
user=${1:?usage: ./deploy-space.sh <huggingface-username>}
repo=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

git -C "$repo" archive HEAD | tar -x -C "$tmp"   # committed files only, so nothing local is sent
{
  printf -- '---\ntitle: PatchPulse\nemoji: 📈\ncolorFrom: indigo\ncolorTo: yellow\nsdk: docker\napp_port: 7860\n'
  printf -- 'short_description: Which player complaints spiked after each game update\n---\n\n'
  cat "$repo/README.md"
} > "$tmp/README.md"

hf repos create "$user/patchpulse" --type space --space-sdk docker --exist-ok
# --delete "*" removes files from the Space that are no longer in the repo.
hf upload "$user/patchpulse" "$tmp" . --repo-type space --delete "*" \
  --commit-message "Deploy $(git -C "$repo" rev-parse --short HEAD)"
echo "Pushed. The Space builds in a few minutes, then lives at https://$user-patchpulse.hf.space"
