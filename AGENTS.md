# AGENTS.md

Instructions for coding/terminal agents (OpenAI Codex CLI, Cursor, Aider, Jules,
and any agent that reads `AGENTS.md`).

This repository documents one problem: **Adobe Premiere Pro / Media Encoder
exports freeze at "Validating ingredients 100%" / Content Credentials when the
timeline contains AI-generated media that carries C2PA manifests**, and a
lossless, non-destructive workaround.

**The full procedure is in [`SKILL.md`](SKILL.md). Follow it step by step.**
Background and evidence: [`README.md`](README.md).

## Hard rules

- Never delete or overwrite user files. No `rm`, no `mv -f`, no ffmpeg `-y`.
  Create new files only; the scripts already enforce this.
- Never modify original media or the original `.prproj`; work on copies and
  back up the project first.
- Read Premiere's trace log (`scripts/premiere_log_check.py`) before suggesting
  any re-encode or format change.
- Always tell the user that stripping C2PA removes machine-readable AI
  provenance, that originals must be kept, and that AI use must be disclosed
  where they publish. Never help hide AI use or remove pixel/audio watermarks.

## Tools in this repo

| Command | Purpose | Writes |
|---|---|---|
| `python3 scripts/premiere_log_check.py [LOG]` | verdict per export attempt | nothing |
| `python3 scripts/c2pa_scan.py PATH…` | list files with C2PA | nothing |
| `scripts/c2pa_mirror.sh [--dry-run] SRC DST` | lossless C2PA-free mirror, md5-verified | new files in DST only |
| `python3 scripts/prproj_relink.py [--dry-run] PROJECT.prproj SRC DST` | Relink a project copy to the mirror | one new `.prproj` only |
| `scripts/c2pa_mirror.ps1 -SrcRoot … -DstRoot … [-DryRun]` | Windows port (**untested**) | new files in DST only |

## Working on this repo

- Python: standard library only, Python 3.8+. Bash: must run on macOS bash 3.2.
- Test with `python3 scripts/premiere_log_check.py tests/sample_premiere_log.txt`
  and on generated media (`ffmpeg -f lavfi -i testsrc …`); never commit media
  files or real logs with personal paths.
- See `CONTRIBUTING.md` for adding log signatures and version reports.
