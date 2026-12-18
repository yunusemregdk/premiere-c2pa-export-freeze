#!/usr/bin/env python3
"""
premiere_log_check.py - classify export attempts in Premiere Pro's trace log.

READ-ONLY. Reads "Premiere Pro Log.txt" and prints one verdict per export
attempt. File paths from the log are never printed (privacy-friendly output
you can paste into an issue).

The log only contains these lines after you raised the trace levels and
pressed "Create Log File" (see README.md, "Step 1").

Verdicts:
  HANG_PLACEHOLDER_MANIFEST  "Begin - GetPlaceholderManifest" with no matching
                             "End" and the exporter never started -> the
                             Content Credentials signer froze (this bug).
  FINISHED                   "Exporter finished in : X seconds. Result code: N"
  STARTED_NO_FINISH          encoder started but no finish line (yet).
  UNKNOWN                    not enough trace lines to decide.

Default log locations (newest version folder is picked automatically):
  macOS:   ~/Library/Preferences/Adobe/Premiere Pro/<ver>/logs/Premiere Pro Log.txt
  Windows: %APPDATA%\\Adobe\\Premiere Pro\\<ver>\\logs\\Premiere Pro Log.txt
"""

import argparse
import glob
import os
import re
import sys

RE_TICKS = re.compile(r"^Ticks = (\d+)")
RE_PREPARE = re.compile(r"PrepareContentCredentials: hasCRInfo=(\d+).*?ingredients=(\d+)")
RE_VALIDATED = re.compile(r"validated ingredient (\d+) of (\d+)")
RE_FINISHED = re.compile(r"Exporter finished in : ([\d.]+) seconds\. Result code: (-?\d+)")
SIGNATURES = {
    "in_place": "PrepareContentCredentialsForInPlaceSigning: reached start",
    "ph_begin": "Begin - GetPlaceholderManifest",
    "ph_end": "End - GetPlaceholderManifest",
    "started": "Mediacore Exporter has been started",
    "exporter_created": "Mediacore Exporter with output sequence is created",
}


def default_log_paths():
    bases = []
    if sys.platform == "darwin":
        bases.append(os.path.expanduser("~/Library/Preferences/Adobe/Premiere Pro"))
    elif os.name == "nt" and os.environ.get("APPDATA"):
        bases.append(os.path.join(os.environ["APPDATA"], "Adobe", "Premiere Pro"))
    found = []
    for base in bases:
        found += glob.glob(os.path.join(base, "*", "logs", "Premiere Pro Log.txt"))
    return sorted(found, key=os.path.getmtime, reverse=True)


def new_attempt(ticks, cr, ing):
    return {"ticks": ticks, "hasCRInfo": cr, "ingredients": ing, "validated": 0,
            "in_place": False, "ph_begin": False, "ph_end": False,
            "started": False, "exporter_created": False, "finished": None}


def parse(lines):
    attempts, cur, ticks = [], None, None
    for line in lines:
        m = RE_TICKS.match(line)
        if m:
            ticks = int(m.group(1))
        m = RE_PREPARE.search(line)
        if m:
            cur = new_attempt(ticks, int(m.group(1)), int(m.group(2)))
            attempts.append(cur)
            continue
        if cur is None:
            continue
        m = RE_VALIDATED.search(line)
        if m:
            cur["validated"] = max(cur["validated"], int(m.group(1)))
        for key, needle in SIGNATURES.items():
            if needle in line:
                cur[key] = True
        m = RE_FINISHED.search(line)
        if m:
            cur["finished"] = (float(m.group(1)), int(m.group(2)))
    return attempts


def verdict(a):
    if a["finished"]:
        return "FINISHED"
    if a["ph_begin"] and not a["ph_end"] and not a["started"]:
        return "HANG_PLACEHOLDER_MANIFEST"
    if a["started"]:
        return "STARTED_NO_FINISH"
    return "UNKNOWN"


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="premiere_log_check.py",
        description="Classify Premiere Pro export attempts from its trace log "
                    "(read-only; file paths are not printed).")
    ap.add_argument("log", nargs="?", help="path to 'Premiere Pro Log.txt' "
                    "(default: newest one in the standard location)")
    ap.add_argument("--last", type=int, default=0,
                    help="only show the last N attempts")
    args = ap.parse_args(argv)

    path = args.log
    if not path:
        cands = default_log_paths()
        if not cands:
            ap.error("no log found; pass the path, and make sure you pressed "
                     "'Create Log File' in Premiere's Console panel")
        path = cands[0]
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        attempts = parse(fh)

    if not attempts:
        print("No export attempts with Content Credentials trace lines found.\n"
              "Raise the trace levels (README, Step 1), press 'Create Log File', "
              "then export again.")
        return 3
    if args.last:
        attempts = attempts[-args.last:]
    print("ticks\thasCRInfo\tingredients\tvalidated\tplaceholder\tencoder\tverdict")
    hang = False
    for a in attempts:
        v = verdict(a)
        hang = hang or v == "HANG_PLACEHOLDER_MANIFEST"
        ph = ("begin+end" if a["ph_end"] else "begin-only") if a["ph_begin"] else "none"
        enc = ("finished %.2fs rc=%d" % a["finished"]) if a["finished"] else \
              ("started" if a["started"] else "not-started")
        print("%s\t%d\t%d\t%d\t%s\t%s\t%s" % (a["ticks"], a["hasCRInfo"], a["ingredients"],
                                              a["validated"], ph, enc, v))
    if hang:
        print("\nAt least one export froze inside Content Credentials signing "
              "(GetPlaceholderManifest). See README.md -> Workaround.")
    return 1 if hang else 0


if __name__ == "__main__":
    sys.exit(main())
