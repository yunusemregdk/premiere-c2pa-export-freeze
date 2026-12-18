#!/usr/bin/env bash
# c2pa_mirror.sh - make C2PA-free, bit-identical-stream copies of media files.
#
# For every audio/video file under SRC_ROOT that carries a C2PA manifest
# (found with c2pa_scan.py), write a remuxed copy to the same relative path
# under DST_ROOT. The remux is a pure stream copy (-c copy): no re-encoding,
# audio and video packets stay bit-identical; only container metadata and the
# C2PA box / ID3 frames are dropped.
#
# Safety rules (by design):
#   * Originals are only READ. Nothing under SRC_ROOT is ever modified.
#   * Nothing is ever deleted. No rm, no overwrite (ffmpeg -n, mv -n).
#   * An existing destination file is skipped, never replaced.
#   * Output is first written as NAME.partial.EXT and renamed only after the
#     stream checksums match and the C2PA manifest is gone. A failed run leaves
#     the .partial file in place for you to inspect (it is not deleted).
#
# Requires: bash 3.2+, python3, ffmpeg and ffprobe on PATH.
set -u

HERE="$(cd "$(dirname "$0")" && pwd)"
SCAN="$HERE/c2pa_scan.py"

usage() {
  cat <<'EOF'
Usage: c2pa_mirror.sh [options] SRC_ROOT DST_ROOT

Mirror every C2PA-bearing audio/video file from SRC_ROOT to DST_ROOT as a
lossless stream copy without Content Credentials. Originals are untouched,
nothing is deleted, existing files are never overwritten.

Options:
  --dry-run   only list what would be done
  --strict    only process files with strong C2PA evidence (skip MAYBE)
  -h, --help  show this help

Output (tab-separated), one line per file:
  OK      rel/path   streams verified (md5 identical), C2PA gone
  SKIP    rel/path   reason (destination exists, image file, ...)
  FAIL    rel/path   reason (partial output kept for inspection)
  DRY     rel/path   what would be done (with --dry-run)

Example:
  ./c2pa_mirror.sh ~/Projects/MyFilm/media ~/Projects/MyFilm/media_noC2PA
EOF
}

DRY=0; STRICT=0
while [ $# -gt 0 ]; do
  case "$1" in
    -h|--help) usage; exit 0 ;;
    --dry-run) DRY=1; shift ;;
    --strict)  STRICT=1; shift ;;
    --) shift; break ;;
    -*) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
    *) break ;;
  esac
done
[ $# -eq 2 ] || { usage >&2; exit 2; }

for tool in python3 ffmpeg ffprobe; do
  command -v "$tool" >/dev/null 2>&1 || { echo "Missing required tool: $tool" >&2; exit 2; }
done

SRC="$(cd "$1" 2>/dev/null && pwd)" || { echo "SRC_ROOT not found: $1" >&2; exit 2; }
if [ $DRY = 1 ] && [ ! -d "$2" ]; then
  case "$2" in /*) DST="${2%/}" ;; *) DST="$(pwd)/${2%/}" ;; esac
else
  mkdir -p "$2" || exit 2
  DST="$(cd "$2" && pwd)"
fi
case "$DST/" in
  "$SRC/"*) echo "DST_ROOT must not be SRC_ROOT or inside it." >&2; exit 2 ;;
esac

# md5 of all packets of one stream type (v or a), straight from the container.
stream_md5() { ffmpeg -nostdin -v error -i "$1" -map "0:$2?" -c copy -f md5 - 2>/dev/null; }
# Codec type list (e.g. "video,audio") restricted to the given types.
stream_list() {
  ffprobe -v error -show_entries stream=codec_type,codec_name -of csv=p=0 "$1" 2>/dev/null \
    | grep -E "$2" | tr '\n' ' '
}

n_ok=0; n_skip=0; n_fail=0; n_dry=0

while IFS="$(printf '\t')" read -r status method f; do
  case "$status" in C2PA) ;; MAYBE) [ $STRICT = 1 ] && continue ;; *) continue ;; esac
  rel="${f#"$SRC"/}"
  out="$DST/$rel"
  dir="$(dirname "$out")"; base="$(basename "$out")"
  ext="$(printf '%s' "${base##*.}" | tr '[:upper:]' '[:lower:]')"
  stem="${base%.*}"
  tmp="$dir/$stem.partial.${base##*.}"

  case "$ext" in
    mp4|mov|m4v|m4a) kinds="v a"; types="video|audio"
         set -- -map 0 -c copy -map_metadata -1 -movflags +faststart ;;
    mp3) kinds="a"; types="audio"
         set -- -map 0:a -c copy -map_metadata -1 -id3v2_version 0 ;;
    wav|aif|aiff) kinds="a"; types="audio"
         set -- -map 0:a -c copy -map_metadata -1 ;;
    *)   printf 'SKIP\t%s\tnot an audio/video container (%s); handle images separately\n' "$rel" "$ext"
         n_skip=$((n_skip+1)); continue ;;
  esac

  if [ -e "$out" ]; then
    printf 'SKIP\t%s\tdestination already exists\n' "$rel"; n_skip=$((n_skip+1)); continue
  fi
  if [ -e "$tmp" ]; then
    printf 'SKIP\t%s\tleftover partial file exists: %s (inspect it, then move it aside)\n' "$rel" "$tmp"
    n_skip=$((n_skip+1)); continue
  fi
  if [ $DRY = 1 ]; then
    printf 'DRY\t%s\t[%s/%s] ffmpeg %s\n' "$rel" "$status" "$method" "$*"; n_dry=$((n_dry+1)); continue
  fi

  mkdir -p "$dir" || { printf 'FAIL\t%s\tcannot create folder\n' "$rel"; n_fail=$((n_fail+1)); continue; }
  if ! ffmpeg -nostdin -v error -n -i "$f" "$@" "$tmp"; then
    if [ -e "$tmp" ]; then note="partial kept: $tmp"; else note="no output written"; fi
    printf 'FAIL\t%s\tffmpeg remux failed (%s)\n' "$rel" "$note"; n_fail=$((n_fail+1)); continue
  fi

  # 1) every compared stream must be bit-identical
  ok=1; why=""
  for k in $kinds; do
    a="$(stream_md5 "$f" "$k")"; b="$(stream_md5 "$tmp" "$k")"
    [ "$a" = "$b" ] || { ok=0; why="$why $k-stream md5 differs;"; }
  done
  # 2) same set of audio/video streams
  [ "$(stream_list "$f" "$types")" = "$(stream_list "$tmp" "$types")" ] || { ok=0; why="$why stream list differs;"; }
  # 3) the copy must not carry a C2PA manifest any more
  res="$(python3 "$SCAN" --strict "$tmp" 2>/dev/null | cut -f1)"
  [ "$res" = "C2PA" ] && { ok=0; why="$why C2PA still present;"; }

  if [ $ok = 1 ]; then
    if mv -n "$tmp" "$out" && [ -e "$out" ] && [ ! -e "$tmp" ]; then
      printf 'OK\t%s\n' "$rel"; n_ok=$((n_ok+1))
    else
      printf 'FAIL\t%s\tcould not rename partial (kept: %s)\n' "$rel" "$tmp"; n_fail=$((n_fail+1))
    fi
  else
    printf 'FAIL\t%s\t%s (partial kept: %s)\n' "$rel" "$why" "$tmp"; n_fail=$((n_fail+1))
  fi
done < <(python3 "$SCAN" "$SRC" 2>/dev/null)

printf '# ok=%d skipped=%d failed=%d dry=%d  (src=%s dst=%s)\n' \
  "$n_ok" "$n_skip" "$n_fail" "$n_dry" "$SRC" "$DST" >&2
[ $n_fail -eq 0 ]
