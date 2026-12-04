#!/usr/bin/env bash
set -euo pipefail

# Local setup only. This never changes the Railway deployment or publishes videos.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
command -v bun >/dev/null 2>&1 || {
  echo "Bun 1.4.4+ is required. Install Bun first: https://bun.sh/"
  exit 1
}
BUN_VERSION="$(bun --version)"
if [ "$(printf '%s\n' "1.4.4" "$BUN_VERSION" | sort -V | head -n1)" != "1.4.4" ]; then
  echo "Bun 1.4.4+ required; found $BUN_VERSION"
  exit 1
fi

if ! command -v gbrain >/dev/null 2>&1; then
  echo "Installing GBrain from its upstream GitHub stable branch (not npm)..."
  bun install -g github:garrytan/gbrain#stable
fi

gbrain --version
gbrain init --pglite --no-embedding
gbrain import "$ROOT/brain" --no-embed
for skill_dir in "$ROOT"/skills/generative-media-*; do
  [ -d "$skill_dir" ] || continue
  gbrain import "$skill_dir" --no-embed
done
echo "Second brain and curated production skills indexed. Search with: gbrain search 'character continuity'"
echo "Obsidian: open this repository's brain/ folder as a vault."
