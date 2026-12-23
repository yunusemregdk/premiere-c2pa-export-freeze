# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.3.0] - 2026-12-23

### Added
- `scripts/prproj_relink.py`: writes a new project file linked to the C2PA-free
  copies and drops the cached C2PA state. Has `--dry-run`, never overwrites,
  and refuses if a copy still carries C2PA or if anything but the media links
  would change. Checked against the project of the full-film export: all 441
  affected media items match.
- `tests/test_prproj_relink.py`.

### Fixed
- The number of remuxed sources in the full-film test is 340, not 341.

## [0.2.0] - 2026-12-19

### Added
- Relinking large projects: a scripted rewrite of a project **copy**. Each
  `<Media>` element caches C2PA state (`ContentCredentialsInfo`,
  `CCManifestLocation`, `CCFileModTime`), so changing the paths alone is not
  enough. Field-tested on a 21-minute 4K film with 340 sources and 645 clips.
- Field confirmation on a full film: 226 ingredients hung; after the
  workaround the export finished in 431 s, result code 0.
- Pre-export check: custom presets can have audio off ("Audio: No audio
  available" / `Audio export is set to 0`).
- Note that C2PA files sitting only in bins are not ingredients.

### Changed
- `c2pa_scan.py` reads file structure: it walks the MP4 boxes and parses the
  MP3 ID3 tag, and never searches compressed A/V data. This fixes a false
  positive: 1 of 340 clean remuxes was reported as MAYBE. MP3 detection
  accepts the real-world GEOB MIME type `application/c2pa`.
- The chat prompt no longer suggests `grep -a c2pa` as a rough check.

## [0.1.0] - 2026-12-18

### Added
- README with symptom, trace-log evidence, test matrix, step-by-step lossless
  workaround, ruled-out myths, Windows notes (unverified), vendor fix status and
  a transparency / ethics section.
- `SKILL.md` (Claude Agent Skills format) with the assistant procedure, plus
  thin pointers `AGENTS.md`, `GEMINI.md`, `.github/copilot-instructions.md` and a
  model-agnostic chat prompt in `prompts/system-prompt.md`.
- `scripts/c2pa_scan.py`: read-only C2PA detector (MP4 `uuid` box, JUMBF
  signature, keyword fallback).
- `scripts/premiere_log_check.py`: read-only classifier for Premiere trace logs
  (HANG_PLACEHOLDER_MANIFEST / FINISHED), path-free output.
- `scripts/c2pa_mirror.sh`: lossless C2PA-free mirror, md5-verified, never
  overwrites, never deletes, `.partial` staging, `--dry-run`.
- `scripts/c2pa_mirror.ps1`: Windows PowerShell port (untested).
- `docs/log-signatures.md`, `docs/version-reports.md`, sanitized sample log,
  issue templates, contribution guide.

### Verified on
- Premiere Pro 26.5.3 and 27.0.1, macOS (Apple silicon), Google Flow MP4 and
  ElevenLabs MP3 sources.
