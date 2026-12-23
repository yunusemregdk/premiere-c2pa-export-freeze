---
name: premiere-c2pa-export-freeze
description: Diagnose and work around Adobe Premiere Pro / Media Encoder exports that freeze at "Validating ingredients 100%" or "Checking for Content Credentials" when the timeline contains AI-generated media (Google Flow / Veo MP4, ElevenLabs MP3, other generators) carrying C2PA Content Credentials. Covers enabling and reading Premiere's hidden trace log, scanning media for C2PA, lossless md5-verified remux copies without the manifest, relinking a project copy, exporting with Content Credentials off, and the transparency duties that come with removing provenance metadata. Use when someone reports a Premiere/AME export stuck at 100%, "Validating ingredients", Content Credentials, C2PA, or GetPlaceholderManifest.
license: MIT
---

# Premiere Pro export freezes on AI media (C2PA / Content Credentials)

Full human-readable explanation, evidence and test matrix: `README.md`.
This file is the procedure for an assistant. Follow it in order.

## Ground rules for the assistant

1. **Never delete or overwrite anything.** No `rm`, no `-y` / overwrite flags,
   no `mv -f`, no "clean up". The scripts here only create new files
   (`ffmpeg -n`, `mv -n`, `.partial` staging). If something must go, tell the
   user and let them do it.
2. **Never modify the user's original media or original project.** Work on
   copies. Back up the `.prproj` before anything else.
3. **Diagnose before you transcode.** Do not recommend re-encoding, changing
   sample rates or frame rates until the trace log has been read.
4. **Be honest about provenance.** Stripping C2PA removes machine-readable AI
   disclosure. Always tell the user (see "Transparency" below) and never help
   hide AI use. Do not offer to remove pixel/audio watermarks (e.g. SynthID).
5. Ask before running anything that writes many gigabytes; show the
   `--dry-run` first.

## Symptom checklist

- Export (Premiere or Media Encoder, any preset) stays at
  "Validating ingredients (N of N) 100%" or "Checking for Content Credentials";
  no output file; cancel works.
- Survives restart, Wi-Fi off, video-only, 1-second range, ProRes vs H.264.
- Timeline contains AI-generated media.

## Step 1 — Read the trace log

Tell the user to:

1. Press **Cmd+F12** (Windows: **Ctrl+F12**) in Premiere → Console panel.
2. Panel menu → **Trace Volume View** → set to **10**: `ContentCredential`,
   `ContentAuthenticity`, `ContentAuthenticityCache`, `C2PA.Manifest`,
   `EncoderHost`, `export` (optional: `ExporterMPEG4`, `ExportSettings`,
   `MZ.ExportEncoderManager`).
3. Panel menu → **Create Log File** (once).
4. Start a short export, wait for the hang, cancel.

Log location:
- macOS: `~/Library/Preferences/Adobe/Premiere Pro/<ver>/logs/Premiere Pro Log.txt`
- Windows (unverified): `%AppData%\Adobe\Premiere Pro\<ver>\logs\Premiere Pro Log.txt`

Then run (read-only; does not print file paths):

```bash
python3 scripts/premiere_log_check.py            # or pass the log path
```

**This bug's signature** (per export attempt):
`PrepareContentCredentials: hasCRInfo=… ingredients=N` → `validated ingredient N of N`
→ `Mediacore Exporter with output sequence is created`
→ `PrepareContentCredentialsForInPlaceSigning: reached start of method`
→ `ContentAuthenticity: Begin - GetPlaceholderManifest` with **no** `End - GetPlaceholderManifest`,
no `Mediacore Exporter has been started`. Verdict `HANG_PLACEHOLDER_MANIFEST`.

If the signature does not match, stop: it is a different problem. Suggest
opening a "New log signature" issue with the sanitized excerpt.

## Step 2 — Find C2PA sources

```bash
python3 scripts/c2pa_scan.py "/path/to/media"        # read-only
```

`C2PA` lines = strong evidence: an MP4 top-level `uuid` box
`d8fec3d61b0e483c92975828877ec481` (`mp4-uuid`), an MP3 ID3 `GEOB` frame
(`id3-geob`), or a JUMBF `jumd` of type c2pa (`jumbf`). The scanner parses the
structure and never searches compressed A/V data. Never use a raw byte grep for
`c2pa`/`jumb` as proof: it can give false positives inside `mdat`. `MAYBE` (other
formats, keyword only) is weak. Only sources used in the exported sequence
matter; C2PA files sitting only in bins are not ingredients.

## Step 3 — Prove it with one clip (optional but recommended)

```bash
ffmpeg -n -i in.mp4 -map 0 -c copy -map_metadata -1 -movflags +faststart test_noC2PA.mp4
ffmpeg -v error -i in.mp4            -map 0:v -c copy -f md5 -
ffmpeg -v error -i test_noC2PA.mp4   -map 0:v -c copy -f md5 -   # must be identical
```

In a **new test project**, import only `test_noC2PA.mp4`, export with
"Apply Content Credentials preferences at export" **unchecked** → it should
finish in seconds. Expected matrix:

| Sources | Checkbox | Result |
|---|---|---|
| with C2PA | any | hangs (`ingredients=N`) |
| C2PA-free | checked | still hangs (`ingredients=0`) |
| C2PA-free | unchecked | exports |

## Step 4 — Workaround

1. Back up the `.prproj` (timestamped copy, verify md5 / `Get-FileHash`).
2. `scripts/c2pa_mirror.sh --dry-run SRC DST`, show it, then run without
   `--dry-run` (Windows: `scripts/c2pa_mirror.ps1 -SrcRoot … -DstRoot … -DryRun`,
   untested). Only `OK` lines passed md5 + no-C2PA checks; report any `FAIL`.
   - MP4/MOV/M4A: `-map 0 -c copy -map_metadata -1 -movflags +faststart`
   - MP3: `-map 0:a -c copy -map_metadata -1 -id3v2_version 0`
3. Duplicate the project file; open the **copy**.
4. Relink the **copy**, one of two ways:
   - **Few clips:** in Premiere, select the affected clips → Make Offline →
     **"Media Files Remain on Disk"** (never the delete option) → Link Media →
     locate the first file under `DST` → "Relink others automatically".
   - **Many clips:** have the user save and close the project, then run
     `python3 scripts/prproj_relink.py --dry-run PROJECT.prproj SRC DST`, show
     the result, and run it again without `--dry-run`. It replaces step 3: it
     writes `PROJECT_noC2PA.prproj` next to the original and changes only the
     media links. Don't hand-edit the XML: each `<Media>` element caches C2PA
     state (`ContentCredentialsInfo`, `CCManifestLocation`, `CCFileModTime`),
     so **changing the paths alone is not enough**. `NOCOPY` = C2PA file
     without a copy; it matters only if the exported sequence uses it. The
     method is field-tested; the script's own output has not been opened in
     Premiere yet, and Windows is untested. Tell the user.
5. Verify: no offline media, same duration and clip count as the original.
6. Check the export preset: audio on (otherwise you get "Audio: No audio
   available" and the log line `Audio export is set to 0`), resolution, frame
   rate.
7. Export with "Apply Content Credentials preferences at export" **unchecked**.
   Expect `hasCRInfo=0 crInfoProcessed=1 ingredients=0` → `Exporter finished …
   Result code: 0` in the log.
8. Spot-check lip sync on a few MP3 dialogue clips.
9. Keep originals; return to them once Adobe's fix works (Premiere Pro Beta
   27.1.66 / AME Beta 27.1.65 are cited by Adobe as a *potential* fix —
   unverified).

## Do not recommend (ruled out)

VFR fixes, 44.1→48 kHz conversion, PTS/DTS repair, moov/faststart theories,
re-encoding to libx264, exporting audio and video separately, Wi-Fi off,
switching encoder/preset. The encoder never starts, so none of these can help;
re-encoding only "works" because it also drops C2PA, losing quality.

## Transparency (always tell the user)

- The final export will not carry machine-readable AI provenance.
- Originals keep their Content Credentials — keep them.
- Invisible watermarks (e.g. SynthID) are untouched.
- Disclose AI use where they publish (YouTube: "Altered or synthetic content"
  in the upload Details; description credits such as "Video: Google Flow,
  voices: ElevenLabs").
- This is a bug workaround, not a way to hide AI use.
