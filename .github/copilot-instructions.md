# Copilot instructions

This repo documents and works around a Premiere Pro / Media Encoder export
freeze ("Validating ingredients 100%", Content Credentials signer hanging at
`ContentAuthenticity: Begin - GetPlaceholderManifest`) caused by C2PA manifests
in AI-generated source media.

- The procedure for assistants is in `SKILL.md`; the evidence is in `README.md`.
- Scripts in `scripts/` must stay non-destructive: never delete, never
  overwrite (`ffmpeg -n`, `mv -n`, `.partial` staging), originals read-only.
- Python: standard library only, 3.8+. Bash: compatible with macOS bash 3.2.
  PowerShell: 5.1 and 7+.
- Keep all text in English. No personal data, real names or real file paths in
  examples; use generic ones (`/path/to/project/media`, `shot_010.mp4`).
- When helping a user, always mention the transparency section: stripping C2PA
  removes machine-readable AI provenance; keep originals; disclose AI use.
