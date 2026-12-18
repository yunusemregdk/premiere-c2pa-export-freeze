#!/usr/bin/env python3
"""
c2pa_scan.py - find media files that carry C2PA / Content Credentials manifests.

READ-ONLY. This script never writes, moves, renames or deletes anything.
It only opens files for reading and prints a report to stdout.

Why: Adobe Premiere Pro / Media Encoder may freeze at "Validating ingredients
100%" / Content Credentials when the timeline contains media that carries a
C2PA manifest (for example AI-generated clips from Google Flow / Veo or
ElevenLabs audio). This scanner tells you which source files carry one.

Detection is structure-aware: it looks where the C2PA specification puts the
manifest, not at random bytes. Compressed audio/video data can contain any byte
pattern, so a raw search for 'c2pa' inside it gives false positives.

  mp4-uuid   MP4/MOV/M4A/HEIF: walks the top-level boxes and looks for a 'uuid'
             box with the C2PA user type d8fec3d6-1b0e-483c-9297-5828877ec481.
             If the walk reaches the end of the file without finding one, the
             file is CLEAN (the media data in 'mdat' is never searched).
  id3-geob   MP3: parses the ID3v2 tag and looks for a GEOB frame that holds a
             C2PA manifest store. The audio frames are never searched.
  jumbf      Other formats (WAV, JPEG, PNG, ...), and MP4/MP3 files whose
             structure could not be parsed: a JUMBF description box ('jumd')
             whose type is the C2PA manifest store UUID
             63327061-0011-0010-8000-00AA00389B71. A 20-byte signature, so
             false positives are practically impossible.
  keyword    Other formats only: loose byte strings ('c2pa', 'jumb') and no
             signature. Weak evidence, reported as MAYBE.

Output (tab-separated, one line per flagged file):
  C2PA<TAB>method<TAB>path      strong evidence
  MAYBE<TAB>keyword<TAB>path    weak evidence (use --strict to hide)
  ERR<TAB>reason<TAB>path       file could not be read
A summary line is printed to stderr.

Exit code: 0 = nothing found, 1 = at least one C2PA/MAYBE file found,
           2 = usage error.

Requires only the Python 3 standard library (3.8+).
"""

import argparse
import mmap
import os
import struct
import sys

MEDIA_EXT = {
    ".mp4", ".mov", ".m4v", ".m4a", ".mp3", ".wav", ".aif", ".aiff",
    ".png", ".jpg", ".jpeg", ".webp", ".heic", ".heif", ".avif",
}
BMFF_EXT = {".mp4", ".mov", ".m4v", ".m4a", ".heic", ".heif", ".avif"}
# GEOB MIME types seen in the wild ("application/c2pa" in ElevenLabs MP3s).
C2PA_MIMES = (b"application/c2pa", b"application/x-c2pa-manifest-store")

# C2PA user type of the top-level 'uuid' box in ISO BMFF files.
C2PA_BMFF_UUID = bytes.fromhex("d8fec3d61b0e483c92975828877ec481")
# JUMBF description box type for a C2PA manifest store ("c2pa" + ISO suffix).
C2PA_JUMBF_SIG = b"jumd" + bytes.fromhex("6332706100110010800000aa00389b71")
WEAK_KEYS = (b"c2pa", b"jumb")


def bmff_c2pa(mm):
    """Walk top-level ISO BMFF boxes.

    Returns True (C2PA 'uuid' box found), False (walked cleanly to the end of
    the file, no C2PA box) or None (not a parseable box structure).
    """
    off, n = 0, len(mm)
    while off + 8 <= n:
        size, typ = struct.unpack(">I4s", mm[off:off + 8])
        hdr = 8
        if size == 1:  # 64-bit large size
            if off + 16 > n:
                return None
            size = struct.unpack(">Q", mm[off + 8:off + 16])[0]
            hdr = 16
        elif size == 0:  # box runs to end of file
            size = n - off
        if size < hdr or off + size > n:
            return None  # truncated or not BMFF
        if typ == b"uuid" and mm[off + hdr:off + hdr + 16] == C2PA_BMFF_UUID:
            return True
        off += size
    return False if off == n else None


def _synchsafe(b):
    return (b[0] << 21) | (b[1] << 14) | (b[2] << 7) | b[3]


def id3_c2pa(mm):
    """Look for a C2PA manifest in the ID3v2 tag at the start of an MP3.

    Returns True (GEOB frame with a C2PA manifest store), False (no tag, or
    tag parsed and nothing found) or None (tag present but unparseable).
    Only the tag is read, never the audio frames.
    """
    if len(mm) < 10 or mm[0:3] != b"ID3":
        return False  # no ID3v2 tag at the start: nowhere for C2PA to live
    major, flags = mm[3], mm[5]
    end = 10 + _synchsafe(mm[6:10])
    if end > len(mm) or major not in (3, 4):
        return None
    tag = mm[10:end]
    if flags & 0x80:  # tag-level unsynchronisation: frames are not walkable
        return C2PA_JUMBF_SIG in tag or any(m in tag for m in C2PA_MIMES)
    off = 0
    if flags & 0x40:  # extended header (v2.4 size includes itself, v2.3 not)
        raw = tag[0:4]
        off = _synchsafe(raw) if major == 4 else struct.unpack(">I", raw)[0] + 4
    while off + 10 <= len(tag):
        fid = tag[off:off + 4]
        if fid == b"\x00\x00\x00\x00":
            return False  # padding: no more frames
        raw = tag[off + 4:off + 8]
        size = _synchsafe(raw) if major == 4 else struct.unpack(">I", raw)[0]
        body = tag[off + 10:off + 10 + size]
        if size <= 0 or len(body) < size:
            return None
        if fid == b"GEOB" and (C2PA_JUMBF_SIG in body
                               or any(m in body for m in C2PA_MIMES)):
            return True
        off += 10 + size
    return False


# Container-aware parsers: extension -> (parser, method name).
PARSERS = {".mp3": (id3_c2pa, "id3-geob")}
PARSERS.update({e: (bmff_c2pa, "mp4-uuid") for e in BMFF_EXT})


def scan_file(path):
    """Return (status, method). status is C2PA, MAYBE, CLEAN or ERR."""
    try:
        with open(path, "rb") as fh:
            if os.fstat(fh.fileno()).st_size == 0:
                return "CLEAN", ""
            mm = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
            try:
                ext = os.path.splitext(path)[1].lower()
                if ext in PARSERS:
                    parse, method = PARSERS[ext]
                    found = parse(mm)
                    if found is True:
                        return "C2PA", method
                    if found is None and mm.find(C2PA_JUMBF_SIG) != -1:
                        return "C2PA", "jumbf"  # unparseable: strong signature only
                    return "CLEAN", ""
                if mm.find(C2PA_JUMBF_SIG) != -1:
                    return "C2PA", "jumbf"
                if any(mm.find(k) != -1 for k in WEAK_KEYS):
                    return "MAYBE", "keyword"
                return "CLEAN", ""
            finally:
                mm.close()
    except (OSError, ValueError) as exc:
        return "ERR", type(exc).__name__


def iter_files(roots, all_ext):
    for root in roots:
        if os.path.isfile(root):
            yield root
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames.sort()
            for name in sorted(filenames):
                if name.startswith("._"):  # macOS AppleDouble sidecar files
                    continue
                if all_ext or os.path.splitext(name)[1].lower() in MEDIA_EXT:
                    yield os.path.join(dirpath, name)


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="c2pa_scan.py",
        description="List media files that carry C2PA / Content Credentials "
                    "manifests. Read-only: never writes or deletes anything.",
        epilog="Example: python3 c2pa_scan.py ~/Projects/MyFilm/media "
               "> c2pa_report.tsv",
    )
    ap.add_argument("paths", nargs="+", help="files or folders to scan (recursive)")
    ap.add_argument("--strict", action="store_true",
                    help="report only strong evidence (hide MAYBE lines)")
    ap.add_argument("--all-extensions", action="store_true",
                    help="scan every file, not only common media extensions")
    ap.add_argument("--show-clean", action="store_true",
                    help="also print CLEAN lines for files without C2PA")
    args = ap.parse_args(argv)

    counts = {"C2PA": 0, "MAYBE": 0, "CLEAN": 0, "ERR": 0}
    for path in iter_files(args.paths, args.all_extensions):
        status, method = scan_file(path)
        counts[status] += 1
        if status == "MAYBE" and args.strict:
            continue
        if status == "CLEAN" and not args.show_clean:
            continue
        print("%s\t%s\t%s" % (status, method or "-", path), flush=True)

    print("# scanned=%d c2pa=%d maybe=%d clean=%d errors=%d"
          % (sum(counts.values()), counts["C2PA"], counts["MAYBE"],
             counts["CLEAN"], counts["ERR"]), file=sys.stderr)
    flagged = counts["C2PA"] + (0 if args.strict else counts["MAYBE"])
    return 1 if flagged else 0


if __name__ == "__main__":
    sys.exit(main())
