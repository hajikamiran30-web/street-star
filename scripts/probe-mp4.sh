#!/usr/bin/env bash
set -euo pipefail
mp4="${1:?usage: probe-mp4.sh <file.mp4> [WxH] [fps]}"
expected_resolution="${2:-}"
expected_fps="${3:-}"
q(){ ffprobe -v error -select_streams v:0 -show_entries "$1" -of csv=p=0 "$mp4" | head -1; }
width=$(q stream=width); height=$(q stream=height); codec=$(q stream=codec_name)
rate=$(q stream=r_frame_rate)
duration=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$mp4")
fps=$(awk -v r="$rate" 'BEGIN{split(r,a,"/"); printf "%.4g", (a[2]+0)?a[1]/a[2]:a[1]}')
printf '%s: %sx%s %s %s fps %.2fs\n' "$(basename "$mp4")" "$width" "$height" "$codec" "$fps" "${duration:-0}"
failed=0
if [[ -n "$expected_resolution" && "${width}x${height}" != "$expected_resolution" ]]; then echo "resolution mismatch"; failed=1; fi
if [[ -n "$expected_fps" ]] && ! awk -v a="$fps" -v b="$expected_fps" 'BEGIN{d=a-b; exit !(d<0.5 && d>-0.5)}'; then echo "fps mismatch"; failed=1; fi
if [[ "$codec" != "h264" ]]; then echo "codec mismatch: expected h264, got $codec"; failed=1; fi
if [[ "$failed" -ne 0 ]]; then exit 1; fi
echo "MP4_SPEC_PASS"
