# Contributing

Thanks for helping! This repo is useful only if it tracks real-world results
across versions, operating systems and AI generators. Reports from people who
are *not* programmers are just as welcome as code.

## Ground rules

- **English** for everything in the repo (issues may be in any language; a
  maintainer will translate).
- **No personal data.** Before you paste a log or a path: replace your user
  name, project, client and file names with generic ones (`/path/to/media`,
  `shot_010.mp4`). `scripts/premiere_log_check.py` prints no paths, so its
  output is safe to paste.
- **No media files, project files or full logs** in pull requests. Short,
  sanitized excerpts only.
- **Non-destructive by design.** Scripts must never delete or overwrite user
  files: no `rm`/`Remove-Item`, no `-y`/`-Force`/`mv -f`; write new files only,
  stage as `.partial`, verify, then rename without clobbering.
- **No evasion features.** This project works around a software bug. We will
  not accept contributions whose purpose is hiding AI use, e.g. removing or
  defeating invisible watermarks (SynthID and similar), forging provenance, or
  evading platform AI labels.

## Ways to contribute

### 1. Report a version result (no code needed)

Open an issue with the **"Version report"** template: app + exact version,
OS, which AI sources, whether the original hangs, whether the workaround
works, and the output of `python3 scripts/premiere_log_check.py --last 3`.
Or edit [`docs/version-reports.md`](docs/version-reports.md) directly and add a row.

Especially wanted:
- Premiere Pro (Beta) 27.1.66+ / Media Encoder (Beta) 27.1.65+ — does Adobe's fix work?
- **Windows** (paths, `c2pa_mirror.ps1`).
- Other generators: Adobe Firefly, Runway, OpenAI Sora, Midjourney video,
  Kling, Suno/Udio audio, Gemini images, …
- Other NLEs that read C2PA (DaVinci Resolve, Final Cut Pro) — do they choke too?

### 2. Add a new log signature

1. Capture the log (README → Step 1) and reproduce once.
2. Copy only the lines of one export attempt, from
   `PrepareContentCredentials: reached start of method` to the last line before
   the next attempt (or before Cancel).
3. Sanitize: drop the thread id column if you like, replace every path with
   `<path>`.
4. Add a section to [`docs/log-signatures.md`](docs/log-signatures.md) using
   the template at the bottom of that file (next free `S<n>` id), **or** open a
   **"New log signature"** issue with the same information.
5. If the checker misclassifies it, extend `scripts/premiere_log_check.py`
   (add the needle to `SIGNATURES` and a verdict rule) and add a sanitized
   excerpt to `tests/` so others can re-run it.

### 3. Support a new container or generator in the scanner

- `scripts/c2pa_scan.py` looks for: the ISO BMFF `uuid` box
  `d8fec3d61b0e483c92975828877ec481`, the JUMBF `jumd` box of type
  `63327061-0011-0010-8000-00AA00389B71`, and as a weak fallback the bytes
  `c2pa` / `jumb`.
- If a generator stores C2PA somewhere these do not catch, add a detector
  function that returns a new `method` name, keep it read-only and
  standard-library only, and describe the file layout in the PR (box/chunk
  names and offsets, not the file itself).
- If a new container needs a different remux command, add a `case` branch in
  `scripts/c2pa_mirror.sh` **and** `scripts/c2pa_mirror.ps1`, and keep the md5
  verification for every stream type you copy.

### 4. Improve the docs or the assistant files

`SKILL.md` is the single source of truth for assistants. `AGENTS.md`,
`GEMINI.md`, `.github/copilot-instructions.md` and `prompts/system-prompt.md`
are thin pointers or summaries; if you change the procedure in `SKILL.md`,
update `prompts/system-prompt.md` too (it must work without file access).

## Testing your change

```bash
# log checker
python3 scripts/premiere_log_check.py tests/sample_premiere_log.txt   # expects 2x HANG, 1x FINISHED

# project relink (makes its own tiny project)
python3 tests/test_prproj_relink.py

# scanner + mirror on generated media (no C2PA in these; see below)
mkdir -p "$TMPDIR/c2pa_test/src"
ffmpeg -n -f lavfi -i testsrc=d=2:s=320x240:r=24 -f lavfi -i sine=d=2 -shortest \
  -c:v libx264 -c:a aac "$TMPDIR/c2pa_test/src/clean.mp4"
python3 scripts/c2pa_scan.py --show-clean "$TMPDIR/c2pa_test/src"
scripts/c2pa_mirror.sh --dry-run "$TMPDIR/c2pa_test/src" "$TMPDIR/c2pa_test/dst"
```

Locally generated files carry no C2PA. To exercise the mirror end-to-end, test
on a **copy** of one of your own AI clips, or inject a dummy C2PA `uuid` box
into a copy of a generated MP4 (top-level box right after `ftyp`, 16-byte user
type above). Never commit either file.

Bash must run on macOS's bash 3.2 (no `mapfile`, no associative arrays).
Run `bash -n scripts/c2pa_mirror.sh` and, if you have it,
`shellcheck scripts/c2pa_mirror.sh`.

## Pull requests

- One topic per PR; update `CHANGELOG.md` under *Unreleased*.
- Say what you tested on (app version, OS).
- Be kind. Everyone here lost an evening to a frozen progress bar.
