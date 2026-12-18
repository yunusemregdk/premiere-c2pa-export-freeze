# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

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
