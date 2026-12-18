# GEMINI.md

Context for Gemini CLI (and other Gemini-based agents).

This repository is about one problem: **Adobe Premiere Pro / Media Encoder
export freezes at "Validating ingredients 100%" / Content Credentials when the
timeline contains AI-generated media with C2PA manifests** (Google Flow / Veo,
ElevenLabs, …).

- Procedure to follow: @./SKILL.md
- Evidence, test matrix, myths, ethics: @./README.md

Hard rules (same as `AGENTS.md`):

1. Never delete or overwrite files; create new files only.
2. Never touch original media or the original project; back up and work on copies.
3. Read the Premiere trace log (`python3 scripts/premiere_log_check.py`) before
   suggesting any re-encode.
4. Always explain that removing C2PA removes machine-readable AI provenance,
   keep originals, and disclose AI use where the video is published. Never help
   hide AI use.
