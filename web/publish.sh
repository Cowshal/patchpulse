#!/usr/bin/env bash
# Copy the public PatchPulse and PatchPraise pages into the namuduri.com site folder.
# Usage: web/publish.sh ~/namuduri-site/site
set -euo pipefail
site=${1:?usage: web/publish.sh <site folder>}
here=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p "$site/patchpulse/check" "$site/patchpraise/check"
cp "$here/docs/index.html" "$site/patchpulse/index.html"         # the hand-checked Helldivers 2 example
cp "$here/dashboard.html" "$site/patchpulse/template.html"       # filled in the browser by check.html
cp "$here/web/pulse.js" "$site/patchpulse/pulse.js"
cp "$here/web/check.html" "$site/patchpulse/check/index.html"
cp "$here/docs/praise.html" "$site/patchpraise/index.html"     # PatchPraise's Helldivers 2 example (node web/example.js)
cp "$here/web/check.html" "$site/patchpraise/check/index.html"   # same page; it picks PatchPraise from the path
echo "Copied PatchPulse and PatchPraise into $site"
