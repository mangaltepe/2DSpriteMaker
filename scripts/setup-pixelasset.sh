#!/usr/bin/env bash
set -euo pipefail
client="$1"
output="$2"
image="pixelasset-mcp:1.0.0-rc.1"
case "$client" in codex|claude) ;; *) echo "Usage: bash scripts/setup-pixelasset.sh codex|claude /absolute/output [--build]" >&2; exit 2;; esac
command -v docker >/dev/null
command -v "$client" >/dev/null
docker info >/dev/null
if [[ "${3:-}" == "--build" ]]; then docker build -f Dockerfile.mcp -t "$image" .; fi
docker image inspect "$image" >/dev/null
mkdir -p "$output"
output="$(cd "$output" && pwd -P)"
if [[ "$output" == *,* ]]; then echo "Choose a path without commas." >&2; exit 2; fi
args=(run --rm -i --network none --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" --mount "type=bind,source=$output,target=/assets" "$image")
if [[ "$client" == codex ]]; then
  codex mcp add pixelasset -- docker "${args[@]}"
else
  claude mcp add --transport stdio pixelasset -- docker "${args[@]}"
fi
"$client" mcp list
printf 'PixelAsset workspace: %s\n' "$output"
