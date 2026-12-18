# Log signatures

Known patterns in `Premiere Pro Log.txt` around export and Content
Credentials. Each entry: ID, versions seen, the lines (thread ids removed,
paths replaced), what it means, and what to do.

How to capture a log: README → "Step 1 — Turn on Premiere's hidden trace log".
To add a signature, see [CONTRIBUTING.md](../CONTRIBUTING.md#add-a-new-log-signature).

Line format in the log:

```text
Ticks = <ms since start>      <thread id> <Category> <level> <message>
```

---

## S1 — Hang in GetPlaceholderManifest

- **Seen in:** Premiere Pro 26.5.3, 27.0.1 (macOS).
- **Trigger:** at least one timeline source carries a C2PA manifest
  (`hasCRInfo=1 ingredients>=1`), **or** "Apply Content Credentials preferences
  at export" is checked (even with `ingredients=0`).
- **Checker verdict:** `HANG_PLACEHOLDER_MANIFEST`

```text
<ContentCredential>        <10> PrepareContentCredentials: reached start of method
<ContentCredential>        <8>  PrepareContentCredentials: hasCRInfo=1 crInfoProcessed=1 ingredients=2 mProcessingItems=0
<ContentCredential>        <10> PrepareContentCredentials: reached end of method
<ContentAuthenticityCache> <8>  GetCachedEntryForFile Success: <path>
<ContentCredential>        <8>  PrepareContentCredentials: validated ingredient 1 of 2
<ContentAuthenticityCache> <8>  GetCachedEntryForFile Success: <path>
<ContentCredential>        <8>  PrepareContentCredentials: validated ingredient 2 of 2
<EncoderHost>              <6>  Mediacore Exporter with output sequence is created.
<ExporterMPEG4>            <6>  Params version: 1
<ExporterMPEG4>            <6>  SavePrevious, w= 3840, h= 2160, fps = 24
<ContentCredential>        <10> PrepareContentCredentialsForInPlaceSigning: reached start of method
<ContentCredential>        <10> FinishReadingContentCredentials: reached start of method
<ContentCredential>        <10> FinishReadingContentCredentials: reached end of method
<ContentAuthenticityCache> <8>  GetCachedEntryForFile Success: <path>
<ContentAuthenticity>      <7>  Begin - GetPlaceholderManifest
        (nothing more for this export; after Cancel:)
<EncoderHost>              <6>  ExporterModule: H.264 Duration: … Width: 3840 Height: 2160 FrameRate: 24 …
<EncoderHost>              <6>  Encoder destroyed.
```

- **Meaning:** the Content Credentials signer never returns from building the
  placeholder manifest. Encoding never starts.
- **Fix:** README → "Workaround, step by step".

## S0 — Healthy export (for comparison)

- **Seen in:** Premiere Pro 27.0.1 (macOS), C2PA-free sources, checkbox unchecked.
- **Checker verdict:** `FINISHED`

```text
<ContentCredential> <8>  PrepareContentCredentials: hasCRInfo=0 crInfoProcessed=1 ingredients=0 mProcessingItems=0
<EncoderHost>       <6>  Mediacore Exporter with output sequence is created.
<ContentCredential> <10> PrepareContentCredentialsForInPlaceSigning: reached start of method
<ContentCredential> <10> FinishReadingContentCredentials: reached end of method
<EncoderHost>       <6>  Mediacore Exporter has been started.
<H26xCodec>         <1>  Time taken for; video =613 audio=0 mux=115
<ExporterHost::BeginThreadExport> <5> Exporter finished in : 1.25474 seconds. Result code: 0 Destination:<path>
```

Note: no `GetPlaceholderManifest` at all when nothing needs to be signed.

## Related lines (informational)

- `<ContentAuthenticity> Begin - VerifyFile | Path: <path>` …
  `End - VerifyFile | Path: <path> [474.98 milliseconds elapsed]` — Premiere
  checks a newly imported file for Content Credentials. Normal.
- `<MCCallback> wrn_printf: Table A1:Col1 violation. SPS … exceeds level limit …`
  — H.264 level warning on import of some 4K AI clips. Not related to the freeze.

---

## Template for a new signature

~~~markdown
## S<n> — <short title>

- **Seen in:** <app> <version> (<OS>)
- **Trigger:** <what is on the timeline / which settings>
- **Checker verdict:** <output of premiere_log_check.py, or "not detected">

```text
<sanitized lines: thread ids removed, paths replaced with <path>>
```

- **Meaning:** <your interpretation, and how sure you are>
- **Fix / workaround:** <what worked, what did not>
~~~
