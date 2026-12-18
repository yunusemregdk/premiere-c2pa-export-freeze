#!/usr/bin/env python3
"""
c2pa_scan.py - find media files that carry C2PA / Content Credentials manifests.

READ-ONLY. This script never writes, moves, renames or deletes anything.
It only opens files for reading and prints a report to stdout.

Why: Adobe Premiere Pro / Media Encoder may freeze at "Validating ingredients
100%" / Content Credentials when the timeline contains media that carries a
C2PA manifest (for example AI-generated clips from Google Flow / Veo or
ElevenLabs audio). This scanner tells you which source files carry one.

Detection, strongest first:
  mp4-uuid   An MP4/MOV/M4A top-level 'uuid' box with the C2PA user type
             d8fec3d6-1b0e-483c-9297-5828877ec481 (how C2PA is embedded in
             ISO BMFF files).
  jumbf      A JUMBF description box ('jumd') whose type is the C2PA manifest
             store UUID 63327061-0011-0010-8000-00AA00389B71 (works for any
             container: MP3/ID3, WAV, JPEG, PNG, ...).
  keyword    Only loose byte strings ('c2pa', 'jumb') were found. This can be a
             false positive in large compressed files; reported as MAYBE.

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

# C2PA user type of the top-level 'uuid' box in ISO BMFF files.
C2PA_BMFF_UUID = bytes.fromhex("d8fec3d61b0e483c92975828877ec481")
# JUMBF description box type for a C2PA manifest store ("c2pa" + ISO suffix).
C2PA_JUMBF_SIG = b"jumd" + bytes.fromhex("6332706100110010800000aa00389b71")
WEAK_KEYS = (b"c2pa", b"jumb")


def bmff_has_c2pa_uuid(mm):
    """Walk top-level ISO BMFF boxes; True if a C2PA 'uuid' box exists."""
    off, n = 0, len(mm)
    while off + 8 <= n:
        size, typ = struct.unpack(">I4s", mm[off:off + 8])
        hdr = 8
        if size == 1:  # 64-bit large size
            if off + 16 > n:
                return False
            size = struct.unpack(">Q", mm[off + 8:off + 16])[0]
            hdr = 16
        elif size == 0:  # box runs to end of file
            size = n - off
        if size < hdr:
            return False  # not a valid BMFF structure; stop walking
        if typ == b"uuid" and mm[off + hdr:off + hdr + 16] == C2PA_BMFF_UUID:
            return True
        off += size
    return False


def scan_file(path):
    """Return (status, method). status is C2PA, MAYBE, CLEAN or ERR."""
    try:
        with open(path, "rb") as fh:
            if os.fstat(fh.fileno()).st_size == 0:
                return "CLEAN", ""
            mm = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
            try:
                ext = os.path.splitext(path)[1].lower()
                if ext in BMFF_EXT and bmff_has_c2pa_uuid(mm):
                    return "C2PA", "mp4-uuid"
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
