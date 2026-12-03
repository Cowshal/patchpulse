#!/usr/bin/env bash
# Publish the committed PatchPulse website to a Hugging Face Space.
# Usage: ./deploy-space.sh <huggingface-username>
# Create the Space first (Docker, blank, named "patchpulse"). Git asks for your Hugging Face
# username and an access token with write permission as the password.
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

cd "$tmp"
git init -q -b main
git add -A
git -c user.name=patchpulse -c user.email=deploy@patchpulse.invalid commit -q -m "Deploy $(git -C "$repo" rev-parse --short HEAD)"
git push --force "https://huggingface.co/spaces/$user/patchpulse" main
echo "Pushed. The Space builds in a few minutes, then lives at https://$user-patchpulse.hf.space"
