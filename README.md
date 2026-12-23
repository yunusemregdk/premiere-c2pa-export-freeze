**English** · [Türkçe](README.tr.md)

# Premiere Pro export freezes on AI media ("Validating ingredients 100%") — C2PA / Content Credentials

**Symptom:** Adobe Premiere Pro or Media Encoder export sits at
**"Validating ingredients (N of N) 100%"** (or "Checking for Content Credentials")
and never starts encoding. No output file is written. Cancel still works.

**Cause (proven with Premiere's own trace log):** the timeline contains media
that carries a **C2PA manifest** ("Content Credentials"), typically AI-generated
clips from **Google Flow / Veo** (MP4) or **ElevenLabs** (MP3). Premiere then
tries to sign the export and its signer hangs at
`ContentAuthenticity: Begin - GetPlaceholderManifest`, **before any frame is encoded**.

**Workaround (lossless, non-destructive):** make stream-copy remuxes of the
affected sources without the C2PA manifest (audio/video packets stay
bit-identical, verified by md5), relink a *copy* of the project to them, and
export with **"Apply Content Credentials preferences at export" unchecked**.

> [!IMPORTANT]
> Stripping C2PA removes machine-readable AI provenance from your final file.
> Keep your originals, and disclose AI use where you publish. Read
> [Transparency / ethics](#transparency--ethics) before you use this.

Works with: Claude Code (`SKILL.md`), OpenAI Codex / ChatGPT (`AGENTS.md`,
`prompts/system-prompt.md`), Gemini CLI (`GEMINI.md`), GitHub Copilot
(`.github/copilot-instructions.md`) — or just follow this README by hand.

---

## Contents

- [Symptom](#symptom)
- [Root cause: the log evidence](#root-cause-the-log-evidence)
- [Step 1 — Turn on Premiere's hidden trace log](#step-1--turn-on-premieres-hidden-trace-log)
- [Step 2 — Find the sources that carry C2PA](#step-2--find-the-sources-that-carry-c2pa)
- [Test matrix](#test-matrix)
- [Workaround, step by step](#workaround-step-by-step)
- [Myths we ruled out](#myths-we-ruled-out)
- [Windows notes (unverified)](#windows-notes-unverified)
- [Vendor fix status](#vendor-fix-status)
- [Transparency / ethics](#transparency--ethics)
- [Scripts](#scripts)
- [Contributing](#contributing) · [License](#license)

---

## Symptom

- Export from Premiere Pro **or** Adobe Media Encoder shows
  **"Validating ingredients (2 of 2) 100%"** / "Checking for Content
  Credentials" and stays there. Media Encoder looks grey / not progressing.
- Any preset (H.264, HEVC, ProRes), hardware or software encoding, video-only,
  even a 1-second in/out range.
- Survives restarting Premiere, turning Wi-Fi off, and switching between
  Premiere and Media Encoder.
- Seen by us in **Premiere Pro 26.5.3 and 27.0.1 on macOS** (Apple silicon).
- Only projects that contain AI-generated media are affected.

## Root cause: the log evidence

The progress dialog says "100%", which makes it look like the muxer or the
last frames are stuck. Premiere's trace log shows otherwise. Excerpt from a
frozen export (thread ids removed, file paths replaced; trailing lines are
abridged):

```text
<ContentCredential>        <8>  PrepareContentCredentials: hasCRInfo=1 crInfoProcessed=1 ingredients=2 mProcessingItems=0
<ContentAuthenticityCache> <8>  GetCachedEntryForFile Success: …/voice/dialogue_01.mp3
<ContentCredential>        <8>  PrepareContentCredentials: validated ingredient 1 of 2
<ContentAuthenticityCache> <8>  GetCachedEntryForFile Success: …/clips/shot_010.mp4
<ContentCredential>        <8>  PrepareContentCredentials: validated ingredient 2 of 2      ← the "100%" on screen
<EncoderHost>              <6>  Mediacore Exporter with output sequence is created.
<ExporterMPEG4>            <6>  SavePrevious, w= 3840, h= 2160, fps = 24
<ContentCredential>        <10> PrepareContentCredentialsForInPlaceSigning: reached start of method
<ContentCredential>        <10> FinishReadingContentCredentials: reached end of method
<ContentAuthenticity>      <7>  Begin - GetPlaceholderManifest                              ← last line. No "End".
```

The sequence is always:

1. `PrepareContentCredentials … ingredients=N` — Premiere found N source files with Content Credentials.
2. `validated ingredient k of N` — each one is validated (this is the progress bar).
3. `Mediacore Exporter with output sequence is created` — the encoder object exists…
4. `PrepareContentCredentialsForInPlaceSigning: reached start of method` — …but first the output must be prepared for signing,
5. `ContentAuthenticity: Begin - GetPlaceholderManifest` — **never ends.** No `End - GetPlaceholderManifest`, no `Mediacore Exporter has been started`, no `Exporter finished`.

So the freeze is **inside Content Credentials signing (building the
placeholder manifest), before encoding starts**. It is not the MP4 muxer, not
the sample rate, not timestamps.

A successful export, for comparison:

```text
<ContentCredential> <8>  PrepareContentCredentials: hasCRInfo=0 crInfoProcessed=1 ingredients=0 mProcessingItems=0
<EncoderHost>       <6>  Mediacore Exporter with output sequence is created.
<ContentCredential> <10> PrepareContentCredentialsForInPlaceSigning: reached start of method
<EncoderHost>       <6>  Mediacore Exporter has been started.
<H26xCodec>         <1>  Time taken for; video =613 audio=0 mux=115
<ExporterHost::BeginThreadExport> <5> Exporter finished in : 1.25474 seconds. Result code: 0
```

`scripts/premiere_log_check.py` reads the log and prints exactly this verdict
for every export attempt (without printing your file paths).

More signatures, including ones from other versions, are collected in
[`docs/log-signatures.md`](docs/log-signatures.md).

## Step 1 — Turn on Premiere's hidden trace log

Premiere has a debug console that is not in any menu.

1. In Premiere press **Cmd+F12** (Windows: **Ctrl+F12**). The **Console** panel opens.
2. Open the panel menu (☰ next to the panel title) → **Trace Volume View**.
3. Find each of these categories and raise its value to **10** (the number is
   a scrubbable field: drag it, or click and type):
   - `ContentCredential`
   - `ContentAuthenticity`
   - `ContentAuthenticityCache`
   - `C2PA.Manifest`
   - `EncoderHost`
   - `export`
   - optional: `ExporterMPEG4`, `ExportSettings`, `MZ.ExportEncoderManager`
4. Panel menu → **Create Log File** (once). From now on the log is written live to

   ```text
   macOS:   ~/Library/Preferences/Adobe/Premiere Pro/<version>/logs/Premiere Pro Log.txt
   Windows: %AppData%\Adobe\Premiere Pro\<version>\logs\Premiere Pro Log.txt   (unverified, see below)
   ```

   `<version>` is the major version folder, for example `27.0`.
5. Start a short export (a few seconds is enough), wait until it hangs, cancel.
6. Read the result:

   ```bash
   python3 scripts/premiere_log_check.py            # finds the newest log automatically
   ```

   or by hand:

   ```bash
   grep -E "ContentCred|ContentAuth|EncoderHost|ingredient|Exporter" \
     ~/Library/Preferences/Adobe/"Premiere Pro"/27.0/logs/"Premiere Pro Log.txt" | tail -40
   ```

If the last line of the attempt is `Begin - GetPlaceholderManifest`, you have
this bug. If not, please open a "New log signature" issue — you may have a
different problem.

## Step 2 — Find the sources that carry C2PA

How C2PA is stored:

| Container | Where the manifest lives |
|---|---|
| MP4 / MOV / M4A | a top-level `uuid` box with user type `d8fec3d6-1b0e-483c-9297-5828877ec481` (in Flow/Veo files it sits right after `ftyp`) |
| MP3 | an ID3v2 `GEOB` frame (MIME `application/c2pa`) holding a JUMBF manifest store |
| any | a JUMBF description box `jumd` of type `63327061-0011-0010-8000-00AA00389B71` ("c2pa") |

Scan your media folder (read-only, prints only flagged files):

```bash
python3 scripts/c2pa_scan.py "/path/to/project/media" > c2pa_report.tsv
```

Example output:

```text
C2PA	mp4-uuid	/path/to/project/media/clips/shot_010.mp4
C2PA	id3-geob	/path/to/project/media/voice/dialogue_01.mp3
# scanned=382 c2pa=… maybe=0 clean=… errors=0
```

The scanner reads the file **structure**: for MP4/MOV it walks the top-level
boxes, for MP3 it parses the ID3 tag. It never searches the compressed
audio/video data, because any byte pattern can occur there by chance. (A raw
byte search for `c2pa`/`jumb` flagged 1 of 340 clean remuxes in a real
project.) `MAYBE` lines only appear for other formats (WAV, images…), when
nothing but a loose byte pattern matched; `--strict` hides them.

You only need to fix sources that are **used in the sequence you export**.
C2PA files that only sit in bins are not counted as ingredients.

Optionally also X-ray one file the classic way, to rule out other causes:

```bash
ffprobe -v error -show_format -show_streams "shot_010.mp4"
# check: r_frame_rate == avg_frame_rate (constant frame rate), pix_fmt, audio sample_rate,
# no attached_pic, no ffprobe errors
```

## Test matrix

Short test sequences (1–8 s), Premiere Pro 27.0.1, macOS, H.264 preset; rows
1–2 also reproduced in 26.5.3. The log column is what `premiere_log_check.py`
reports.

| # | Source media | "Apply Content Credentials preferences at export" | Log | Result |
|---|---|---|---|---|
| 1 | Original Flow MP4 + ElevenLabs MP3 (both with C2PA) | checked or unchecked | `hasCRInfo=1 ingredients=2` → `Begin - GetPlaceholderManifest`, no End | **hangs** |
| 2 | Original Flow MP4 only (C2PA) | checked or unchecked | `hasCRInfo=1 ingredients=1` → `Begin - GetPlaceholderManifest`, no End | **hangs** |
| 3 | C2PA-free remux of the same clip | **checked** | `hasCRInfo=0 ingredients=0` → `Begin - GetPlaceholderManifest`, no End | **still hangs** |
| 4 | C2PA-free remux of the same clip | **unchecked** | `ingredients=0` → `Mediacore Exporter has been started` → `Exporter finished in : 1.25474 seconds. Result code: 0` | **exported in 1.25 s** |

What this tells us:

- If any source carries C2PA, Premiere signs the output regardless of the
  checkbox → it hangs (rows 1–2).
- If you ask for Content Credentials yourself, the signer hangs even with zero
  ingredients (row 3). The bug is in the signer, not in the AI files.
- You need **both**: C2PA-free sources **and** the checkbox unchecked (row 4).

**Field confirmation on a full film** (Premiere Pro 27.0.1, macOS, 21-minute
4K timeline):
- **Before:** original sources, box checked. The log showed
  `hasCRInfo=1 … ingredients=226` and stopped after
  `validated ingredient 225 of 226`.
- **After:** 340 sources remuxed and md5-verified, project copy relinked,
  box unchecked. The log showed `hasCRInfo=0 crInfoProcessed=1 ingredients=0`,
  then `Exporter finished in 430.889 seconds. Result code: 0` (H.264
  3840×2160, 24p, hardware encoder). All 645 clips matched the original
  sequence.

## Workaround, step by step

Nothing below modifies or deletes your original media or project.

1. **Back up the project file.** Copy `MyFilm.prproj` to
   `MyFilm_backup_YYYYMMDD-HHMM.prproj` and verify the copy
   (`md5 MyFilm.prproj MyFilm_backup_*.prproj` on macOS,
   `Get-FileHash` on Windows).
2. **Scan** the media folder: `python3 scripts/c2pa_scan.py MEDIA_ROOT`.
3. **Mirror** the affected files into a new folder with the same sub-folder
   layout, as lossless stream copies without C2PA:

   ```bash
   scripts/c2pa_mirror.sh --dry-run MEDIA_ROOT MEDIA_ROOT_noC2PA   # look first
   scripts/c2pa_mirror.sh           MEDIA_ROOT MEDIA_ROOT_noC2PA | tee mirror_log.tsv
   ```

   For each file the script runs

   ```bash
   # MP4 / MOV / M4A
   ffmpeg -n -i in.mp4 -map 0 -c copy -map_metadata -1 -movflags +faststart out.mp4
   # MP3
   ffmpeg -n -i in.mp3 -map 0:a -c copy -map_metadata -1 -id3v2_version 0 out.mp3
   ```

   then checks that the video and audio packet md5 of the copy equal the
   original (`ffmpeg -i X -map 0:v -c copy -f md5 -`), that the stream list is
   the same and that no C2PA manifest is left. Only then is the copy renamed
   from `name.partial.ext` to `name.ext`. Existing files are never overwritten,
   nothing is deleted. Lines starting with `OK` passed all checks.
4. **Make a copy of the project** (e.g. `MyFilm_noC2PA.prproj`) and open the
   **copy** in Premiere.
5. **Relink with Premiere's own Link Media**, not by editing the project file.
   In the project **copy**:
   1. Select the affected clips in the Project panel (the file names from
      `mirror_log.tsv`) → right-click → **Make Offline…** → choose
      **"Media Files Remain on Disk"**.
      ⚠️ Never choose the option that deletes media files.
   2. Right-click one of them → **Link Media…** → **Locate** → navigate to the
      same file inside `MEDIA_ROOT_noC2PA` → **OK**. Keep
      "Relink others automatically" checked: Premiere finds the rest by name
      and relative folder.
   Link Media lets Premiere refresh its own cached C2PA state, and you can see
   what it did.

   **Large projects (hundreds of clips): rewrite a copy of the project file.**
   Link Media is fine for a handful of files. For hundreds, use
   `prproj_relink.py`. Skip step 4 (the script makes the copy itself), save and
   close the project in Premiere, then run:

   ```bash
   python3 scripts/prproj_relink.py --dry-run MyFilm.prproj MEDIA_ROOT MEDIA_ROOT_noC2PA   # look first
   python3 scripts/prproj_relink.py           MyFilm.prproj MEDIA_ROOT MEDIA_ROOT_noC2PA
   ```

   It writes `MyFilm_noC2PA.prproj` next to the original, never overwrites a
   file, and stops without writing if a copy still carries C2PA or if anything
   other than the media links would change. Open the new project and go on
   with step 6. `NOCOPY` lines are C2PA files without a copy; they matter only
   if the exported sequence uses them.

   What it changes, and why: a `.prproj` is gzip-compressed XML, and each
   `<Media>` element caches the C2PA state of its file, so **changing only
   the paths is not enough**: Premiere keeps treating the clip as signed. For
   every media item that has a C2PA-free copy, the script will:
   - rewrite `ActualMediaFilePath`, `FilePath` and `RelativePath` to the new file;
   - remove `ContentCredentialsInfo` and `CCManifestLocation`;
   - set `CCFileModTime` to the new file's modification time in microseconds
     (whole Unix seconds × 1,000,000).

   That is exactly what a freshly imported clean clip looks like: no CC tags,
   `CCFileModTime` = file mtime. Several media items can point to the same
   file, and all of them have to change.

   **How far this is tested:** this method was used on the 21-minute 4K film
   above. The script was written afterwards. Run on a copy of that film's
   project, it produced the same links, C2PA fields and timestamps for all 441
   affected media items as the project that exported successfully. The
   script's own output has not been opened in Premiere yet, so do step 6
   carefully. Windows: untested.
6. **Check the timeline**: no offline media, same clip count, same duration,
   spot-check a few cuts against the original project.
7. **Before you export, check the preset.** Custom presets sometimes have audio
   switched off: the export summary then says "Audio: No audio available" and
   the log says `Audio export is set to 0`. Also check the resolution and frame
   rate.
8. **Export** with **File → Export → Media**, and make sure
   **"Apply Content Credentials preferences at export" is unchecked**
   (in the export settings, General / Content Credentials section). In the
   log you should now see `PrepareContentCredentials: hasCRInfo=0
   crInfoProcessed=1 ingredients=0`, followed by `Exporter finished … Result
   code: 0`.
9. **Spot-check lip sync** on a few MP3 dialogue clips in the exported file.
   The MP3 remux rewrites the ID3 and Xing/LAME info headers; streams were
   md5-identical in our tests, but a quick listen costs little.
10. Keep the originals and the original project. When Adobe ships a working
   fix, go back to them.

## Myths we ruled out

The "100%" display invites the theory that frames are done and the MP4 muxer
chokes on AI audio or timestamps. We tested the common suggestions on 382
scanned source files (MP4 + MP3) before reading the log. None of these was
the cause, and none fixed the export on its own:

| Theory | What we found |
|---|---|
| Variable frame rate (VFR) in AI clips | All clips were CFR (`r_frame_rate == avg_frame_rate`). |
| 44.1 kHz vs 48 kHz audio mismatch | A single 48 kHz video clip with no MP3 also froze. |
| Broken PTS/DTS timestamps | No ffprobe errors; md5-identical remux exports fine once C2PA is gone. |
| Muxer / `moov` atom placement | Log shows the encoder **never started**; the muxer was never reached. |
| Re-encode everything to libx264 | Unnecessary and lossy. It only "works" because re-encoding also drops C2PA. Stream copy does the same losslessly. |
| Export audio and video separately | Video-only and audio-only exports froze the same way. |
| Wi-Fi off / restart / Media Encoder / ProRes / hardware vs software encoding | No change. |
| Uncheck "Apply Content Credentials…" alone | Not enough while C2PA sources are on the timeline. |

The part of that advice that does work — remuxing with `-map_metadata -1` —
works because the remux drops the C2PA `uuid` box, not because of sample
rates or timestamps. **Read the trace log before you transcode anything.**

## Windows notes (unverified)

We have only reproduced this on macOS. On Windows, everything should be the
same, but **none of this has been verified by us yet**:

- Console: **Ctrl+F12** in Premiere, same Trace Volume View.
- Log path: `%AppData%\Adobe\Premiere Pro\<version>\logs\Premiere Pro Log.txt`.
- Scanner and log checker are plain Python 3 and should run unchanged
  (`py scripts\c2pa_scan.py D:\Film\media`).
- `scripts/c2pa_mirror.ps1` is a PowerShell port of the mirror script. It is
  **untested**. Run it with `-DryRun` first.

If you try it on Windows, please file a "Version report" issue.

## Vendor fix status

- Adobe acknowledges the issue in the Adobe Community thread *"Issues with
  Validating Ingredients"* (December 2026). Adobe staff point to **Premiere Pro
  (Beta) 27.1.66** and **Adobe Media Encoder (Beta) 27.1.65** as a *potential*
  fix, and mention rolling back to 26.3.2 / 26.2.2 as an alternative.
- **We have not verified either.** If you test a Beta or a release build, please
  report the result (version, OS, works / still hangs, log excerpt) with the
  "Version report" issue template; we track results in
  [`docs/version-reports.md`](docs/version-reports.md).
- Prefer the vendor fix over this workaround as soon as it works for you: it
  keeps your provenance data intact.

## Transparency / ethics

This repository documents a workaround for a **software bug**. It is **not** a
tool or a guide for hiding AI use. Please read this before using it.

- **What you remove.** C2PA Content Credentials are a machine-readable record
  that says, among other things, that a file was generated or edited with AI.
  Remuxing without the manifest removes that record from the copies, and so
  from the final export.
- **Keep your originals.** The scripts never touch the source files; keep them
  and the original project. They are your proof of where the material came from.
- **Invisible watermarks remain.** AI watermarks embedded in the pixels or the
  audio themselves (for example Google's **SynthID**) are not touched by a
  stream copy. Removing provenance metadata does not make AI media "not AI".
- **Disclose AI use where you publish.** On YouTube, answer the **"Altered or
  synthetic content"** question with *Yes* when it applies (YouTube Studio →
  upload → Details → "Altered content"), and say in the description which tools you used (e.g. "Animation
  generated with Google Flow; voices with ElevenLabs"). Follow the rules of
  every platform you publish on and the law where you live.
- **Re-add credentials if you can.** Once your tools can sign reliably again,
  export with Content Credentials enabled.
- **Do not use this to pass off AI media as human-made, to evade platform
  labelling, or to deceive anyone.** Contributions that aim at hiding AI use
  (e.g. removing pixel watermarks) will not be accepted.

## Scripts

| Script | What it does | Writes? |
|---|---|---|
| `scripts/c2pa_scan.py` | Lists media files that carry C2PA, by structure: MP4 `uuid` box, MP3 ID3 `GEOB` frame, JUMBF for other formats. `--help` | never |
| `scripts/premiere_log_check.py` | Classifies each export attempt in Premiere's trace log (HANG / FINISHED). Does not print file paths. `--help` | never |
| `scripts/c2pa_mirror.sh` | macOS/Linux: lossless C2PA-free mirror, md5-verified, never overwrites, never deletes. `--help`, `--dry-run` | only new files in DST |
| `scripts/prproj_relink.py` | Writes a new project file that points at the C2PA-free copies and drops the cached C2PA state. `--help`, `--dry-run` | only one new `.prproj` |
| `scripts/c2pa_mirror.ps1` | Windows PowerShell port of the mirror. **Untested.** `Get-Help .\c2pa_mirror.ps1`, `-DryRun` | only new files in DST |

Requirements: Python 3.8+ (standard library only), `ffmpeg` and `ffprobe`
on `PATH` (macOS: `brew install ffmpeg`; Windows: `winget install ffmpeg`).

A sanitized sample log for testing the log checker is in
[`tests/sample_premiere_log.txt`](tests/sample_premiere_log.txt):

```bash
python3 scripts/premiere_log_check.py tests/sample_premiere_log.txt
```

## Use it with an AI assistant

| Assistant | File it reads |
|---|---|
| Claude Code / Claude Agent Skills | [`SKILL.md`](SKILL.md) (copy this folder into `~/.claude/skills/` or a project's `.claude/skills/`) |
| OpenAI Codex CLI, other AGENTS.md-aware agents | [`AGENTS.md`](AGENTS.md) |
| Gemini CLI | [`GEMINI.md`](GEMINI.md) |
| GitHub Copilot | [`.github/copilot-instructions.md`](.github/copilot-instructions.md) |
| ChatGPT, Gemini, Claude (chat apps) | paste [`prompts/system-prompt.md`](prompts/system-prompt.md) as custom instructions / system prompt |

All of them point to the same procedure in `SKILL.md`.

## Contributing

New Premiere / Media Encoder versions, Windows results, other AI generators
(Firefly, Runway, Sora, Midjourney video, Suno, …) and new log signatures are
very welcome. See [`CONTRIBUTING.md`](CONTRIBUTING.md).

## License

[MIT](LICENSE). Not affiliated with or endorsed by Adobe, Google, ElevenLabs or
the C2PA. All product names are trademarks of their owners.
