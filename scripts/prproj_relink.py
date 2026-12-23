#!/usr/bin/env python3
"""
prproj_relink.py - point a COPY of a Premiere project at C2PA-free media copies.

Never touches the original project: it reads PROJECT and writes a NEW .prproj
next to it. An existing file is never overwritten, nothing is deleted.

Why not just change the paths? A .prproj is gzip-compressed XML, and every
<Media> element caches the Content Credentials state of its file. If only the
paths change, Premiere keeps treating the clip as signed. For each media item
that has a copy under DST_ROOT this script therefore
  1. sets ActualMediaFilePath, FilePath and RelativePath to the copy;
  2. removes ContentCredentialsInfo and CCManifestLocation;
  3. sets CCFileModTime to the copy's modification time (whole seconds, written
     as microseconds).
That is what a freshly imported clean clip looks like.

Safety checks, all before anything is written:
  - every copy is scanned; if one still carries C2PA, nothing is written;
  - everything except the fields above must be identical to the original
    project, so sequences, cuts, effects and titles cannot change;
  - the new XML must parse.
After writing, the new file is read back and the original is re-hashed.

Output (tab-separated):
  RELINK<TAB>items<TAB>path   items = how many project items use this file
  NOCOPY<TAB>items<TAB>path   cached as C2PA, but no copy found: left as it is
  FAIL<TAB>reason<TAB>path    the copy is not usable
Paths are relative to SRC_ROOT where possible. The summary goes to stderr.

Exit code: 0 = done (or dry run fine), 1 = problem, nothing usable written,
           2 = usage error.

Field-tested format: Premiere Pro 27.0.1 projects on macOS. Windows: untested.
Requires only the Python 3 standard library (3.8+) and c2pa_scan.py.
"""

import argparse
import gzip
import hashlib
import html
import os
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from c2pa_scan import scan_file  # noqa: E402

# A <Media> definition (not a self-closing <Media ObjectURef="..."/> reference).
MEDIA_RE = re.compile(r'<Media Object(?:U)?ID="[^>]*(?<!/)>.*?</Media>', re.S)
PATH_RE = re.compile(r"<(ActualMediaFilePath|FilePath)>([^<]*)</\1>")
REL_RE = re.compile(r"<RelativePath>[^<]*</RelativePath>")
CC_RE = re.compile(r"\s*<(ContentCredentialsInfo|CCManifestLocation)>[^<]*</\1>")
MTIME_RE = re.compile(r"<CCFileModTime>[^<]*</CCFileModTime>")
CLIP_RE = re.compile(r"<(Video|Audio)ClipTrackItem ObjectID=")


def parts(path):
    """Path components for comparing. Projects mix NFC and NFD Unicode."""
    if path.startswith("\\\\?\\"):  # Windows long-path prefix
        path = path[4:]
    path = unicodedata.normalize("NFC", os.path.normcase(os.path.normpath(path)))
    return path.split(os.sep)


def below(path, root):
    """Components of path below root, spelled as in path; None if not inside."""
    p, r = parts(path), parts(root)
    if len(p) <= len(r) or p[:len(r)] != r:
        return None
    return os.path.normpath(path).split(os.sep)[-(len(p) - len(r)):]


def find_copy(dst_root, rel):
    """The copy's path, or None. Tries the other Unicode form if needed."""
    for form in (None, "NFC", "NFD"):
        names = rel if form is None else [unicodedata.normalize(form, x) for x in rel]
        path = os.path.join(dst_root, *names)
        if os.path.isfile(path):
            return path
    return None


def media_paths(node):
    """All distinct file paths of a <Media> node (normally exactly one)."""
    return sorted({html.unescape(m.group(2)) for m in PATH_RE.finditer(node)} - {""})


def rewrite(node, copy, project_dir):
    """Return the <Media> node pointing at copy, without cached C2PA state."""
    esc = html.escape(copy, quote=False)
    rel = os.path.relpath(copy, project_dir)
    if not rel.startswith(".."):
        rel = "." + os.sep + rel
    rel = html.escape(rel, quote=False)
    stamp = int(os.stat(copy).st_mtime) * 1000000
    node = PATH_RE.sub(lambda m: "<%s>%s</%s>" % (m.group(1), esc, m.group(1)), node)
    node = REL_RE.sub(lambda m: "<RelativePath>%s</RelativePath>" % rel, node)
    node = CC_RE.sub("", node)
    return MTIME_RE.sub("<CCFileModTime>%d</CCFileModTime>" % stamp, node)


def fingerprint(xml):
    """Hash of the project with the fields we may edit blanked out."""
    def blank(m):
        node = PATH_RE.sub(r"<\1/>", m.group(0))
        node = REL_RE.sub("<RelativePath/>", node)
        return MTIME_RE.sub("<CCFileModTime/>", CC_RE.sub("", node))
    return hashlib.sha256(MEDIA_RE.sub(blank, xml).encode("utf-8")).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="prproj_relink.py",
        description="Write a NEW Premiere project whose media point at C2PA-free "
                    "copies. The original project is only read; nothing is ever "
                    "overwritten or deleted. Save and close the project first.",
        epilog="Example: python3 prproj_relink.py --dry-run MyFilm.prproj "
               "media media_noC2PA")
    ap.add_argument("project", help="the .prproj to read")
    ap.add_argument("src_root", help="folder the project uses now "
                                     "(SRC given to c2pa_mirror)")
    ap.add_argument("dst_root", help="folder with the C2PA-free copies "
                                     "(DST given to c2pa_mirror)")
    ap.add_argument("--out", help="new project file, in the same folder as PROJECT "
                                  "(default: PROJECT name + _noC2PA.prproj)")
    ap.add_argument("--dry-run", action="store_true",
                    help="run every check and print the changes, write nothing")
    args = ap.parse_args(argv)

    project = os.path.abspath(args.project)
    src, dst = os.path.abspath(args.src_root), os.path.abspath(args.dst_root)
    folder = os.path.dirname(project)
    out = os.path.abspath(args.out or os.path.splitext(project)[0] + "_noC2PA.prproj")
    if not os.path.isfile(project):
        ap.error("project not found: %s" % args.project)
    for root in (src, dst):
        if not os.path.isdir(root):
            ap.error("folder not found: %s" % root)
    if parts(src) == parts(dst):
        ap.error("src_root and dst_root are the same folder")
    if parts(os.path.dirname(out)) != parts(folder):
        ap.error("--out must be in the same folder as the project "
                 "(its other relative paths would break)")
    if os.path.lexists(out):
        ap.error("already exists, not overwriting: %s" % out)

    with open(project, "rb") as fh:
        raw = fh.read()
    try:
        xml = gzip.decompress(raw).decode("utf-8")
    except (OSError, EOFError, zlib.error, UnicodeDecodeError) as exc:
        print("Not a readable .prproj (gzip XML): %s" % exc, file=sys.stderr)
        return 1

    copies, failed, relinked, nocopy = {}, {}, {}, {}

    def handle(m):
        node = m.group(0)
        paths = media_paths(node)
        if not paths or below(paths[0], dst) is not None:  # no file, or done already
            return node
        path = paths[0]
        rel = below(path, src)
        key = tuple(parts(path))
        if key not in copies:
            copies[key] = find_copy(dst, rel) if rel else None
        copy = copies[key]
        label = "/".join(rel) if rel else path
        if copy is None:
            if CC_RE.search(node):
                nocopy[label] = nocopy.get(label, 0) + 1
            return node
        if label not in relinked and label not in failed:
            status, _ = scan_file(copy)
            if status != "CLEAN":
                failed[label] = "copy-is-%s" % status
        if len({tuple(parts(x)) for x in paths}) > 1:
            failed[label] = "item-has-two-different-paths"
        if label in failed:
            return node
        relinked[label] = relinked.get(label, 0) + 1
        return rewrite(node, copy, folder)

    new = MEDIA_RE.sub(handle, xml)

    for tag, table in (("RELINK", relinked), ("NOCOPY", nocopy), ("FAIL", failed)):
        for label in sorted(table):
            print("%s\t%s\t%s" % (tag, table[label], label))
    clips = [m.group(1) for m in CLIP_RE.finditer(xml)]
    print("# media_items=%d relinked_items=%d relinked_files=%d nocopy_files=%d failed=%d"
          % (len(MEDIA_RE.findall(xml)), sum(relinked.values()), len(relinked),
             len(nocopy), len(failed)), file=sys.stderr)

    if failed:
        print("Stopped: see the FAIL lines. Nothing written.", file=sys.stderr)
        return 1
    if not relinked:
        print("Stopped: no project item has a copy under dst_root. Check that "
              "src_root is the folder the project really uses. Nothing written.",
              file=sys.stderr)
        return 1
    if fingerprint(new) != fingerprint(xml):
        print("Stopped: something other than the media links would change. "
              "Nothing written.", file=sys.stderr)
        return 1
    try:
        ET.fromstring(new.encode("utf-8"))
    except ET.ParseError as exc:
        print("Stopped: new project XML is invalid (%s). Nothing written." % exc,
              file=sys.stderr)
        return 1
    print("# check ok: %d video + %d audio timeline clips and everything else unchanged"
          % (clips.count("Video"), clips.count("Audio")), file=sys.stderr)
    if nocopy:
        print("# NOCOPY files matter only if the exported sequence uses them",
              file=sys.stderr)
    if args.dry_run:
        print("# dry run: nothing written (would write %s)" % out, file=sys.stderr)
        return 0

    with open(out, "xb") as fh:  # x = fail if it exists
        fh.write(gzip.compress(new.encode("utf-8")))
    with open(out, "rb") as fh:
        written_ok = gzip.decompress(fh.read()).decode("utf-8") == new
    with open(project, "rb") as fh:
        original_ok = fh.read() == raw
    if not written_ok or not original_ok:
        print("PROBLEM: %s. Do not use %s." % (
            "read-back differs" if not written_ok
            else "the original project changed while this ran (is it open in "
                 "Premiere?)", out), file=sys.stderr)
        return 1
    print("# wrote %s (original untouched)" % out, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
