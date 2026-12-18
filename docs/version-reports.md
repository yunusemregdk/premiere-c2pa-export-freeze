# Version reports

One row per tested combination. Add yours with a pull request, or open a
"Version report" issue and a maintainer will add it.

Result values: **hangs** (freezes at Validating ingredients / GetPlaceholderManifest),
**works** (exports normally with C2PA sources), **workaround works** (exports
after the C2PA-free remux + checkbox off), **not tested**.

| App | Version | OS | AI sources on timeline | Original media | Workaround | Log signature | Reported |
|---|---|---|---|---|---|---|---|
| Premiere Pro | 26.5.3 | macOS (Apple silicon) | Google Flow MP4, ElevenLabs MP3 | hangs | workaround works | [S1](log-signatures.md#s1--hang-in-getplaceholdermanifest) | 2026-12 |
| Premiere Pro | 27.0.1 | macOS (Apple silicon) | Google Flow MP4, ElevenLabs MP3 | hangs | workaround works (1.25 s test export) | [S1](log-signatures.md#s1--hang-in-getplaceholdermanifest) | 2026-12 |
| Media Encoder | 26.x / 27.0 (queued from Premiere) | macOS | same | hangs (grey, no progress) | not tested separately | – | 2026-12 |
| Premiere Pro (Beta) | 27.1.66 | – | – | cited by Adobe as potential fix | – | – | **unverified** |
| Media Encoder (Beta) | 27.1.65 | – | – | cited by Adobe as potential fix | – | – | **unverified** |
| Premiere Pro | any | Windows | – | not tested | not tested | – | – |
