#!/usr/bin/env bash
# Download the CMS source files listed in urls.txt into data/raw/<today>/.
# Usage: ./ingest/download.sh [output-dir]
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
out="${1:-$here/../data/raw/$(date +%F)}"
mkdir -p "$out"
while read -r name url; do
  [[ -z "$name" || "$name" == \#* ]] && continue
  echo "downloading $name"
  curl -sfL --retry 3 --max-time 600 -o "$out/$name.csv" "$url"
done < "$here/urls.txt"
cp "$here/urls.txt" "$out/"
echo "saved to $out"
