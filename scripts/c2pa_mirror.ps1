<#
.SYNOPSIS
  Windows / PowerShell port of c2pa_mirror.sh.  *** UNTESTED ***

.DESCRIPTION
  !!! UNTESTED: this port has not been run on Windows yet. Read it before use,
  try it on a small copy of your media first, and please report results in an
  issue ("Version report" template). Pull requests with fixes are welcome. !!!

  For every audio/video file under SrcRoot that carries a C2PA manifest (found
  with c2pa_scan.py), write a lossless stream-copy remux without the C2PA
  manifest to the same relative path under DstRoot.

  Safety rules (by design):
    * Originals are only read. Nothing under SrcRoot is modified.
    * Nothing is ever deleted (no Remove-Item). Existing files are never
      overwritten (ffmpeg -n, Move-Item without -Force, explicit checks).
    * Output is written as NAME.partial.EXT and renamed only after the
      stream md5 checksums match and the C2PA manifest is gone. A failed run
      leaves the .partial file in place for inspection.

  Requires: PowerShell 5.1+ or 7+, Python 3 (python or py on PATH),
  ffmpeg and ffprobe on PATH.

.PARAMETER SrcRoot
  Folder with the original media (read only).

.PARAMETER DstRoot
  Folder for the C2PA-free copies (must not be inside SrcRoot).

.PARAMETER DryRun
  Only list what would be done.

.PARAMETER Strict
  Only process files with strong C2PA evidence (skip MAYBE).

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\c2pa_mirror.ps1 -SrcRoot D:\Film\media -DstRoot D:\Film\media_noC2PA -DryRun
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory = $true)][string]$SrcRoot,
  [Parameter(Mandatory = $true)][string]$DstRoot,
  [switch]$DryRun,
  [switch]$Strict
)

$ErrorActionPreference = 'Stop'
$Scan = Join-Path $PSScriptRoot 'c2pa_scan.py'

# Find a Python 3 launcher.
$Py = $null
foreach ($cand in @('python', 'py', 'python3')) {
  if (Get-Command $cand -ErrorAction SilentlyContinue) { $Py = $cand; break }
}
if (-not $Py) { Write-Error 'Python 3 not found on PATH.'; exit 2 }
foreach ($tool in @('ffmpeg', 'ffprobe')) {
  if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { Write-Error "Missing required tool: $tool"; exit 2 }
}

$Src = (Resolve-Path -LiteralPath $SrcRoot).Path.TrimEnd('\', '/')
if (-not (Test-Path -LiteralPath $DstRoot)) {
  if ($DryRun) { $Dst = [System.IO.Path]::GetFullPath($DstRoot).TrimEnd('\', '/') }
  else { New-Item -ItemType Directory -Path $DstRoot | Out-Null; $Dst = (Resolve-Path -LiteralPath $DstRoot).Path.TrimEnd('\', '/') }
} else { $Dst = (Resolve-Path -LiteralPath $DstRoot).Path.TrimEnd('\', '/') }
if (($Dst + '\').StartsWith($Src + '\', [System.StringComparison]::OrdinalIgnoreCase)) {
  Write-Error 'DstRoot must not be SrcRoot or inside it.'; exit 2
}

function Get-StreamMd5([string]$File, [string]$Kind) {
  # md5 of all packets of one stream type (v or a), straight from the container.
  $out = & ffmpeg -nostdin -v error -i $File -map "0:$Kind?" -c copy -f md5 - 2>$null
  return ($out -join '')
}
function Get-StreamList([string]$File, [string]$Pattern) {
  $out = & ffprobe -v error -show_entries stream=codec_type,codec_name -of csv=p=0 $File 2>$null
  return (($out | Where-Object { $_ -match $Pattern }) -join ' ')
}

$nOk = 0; $nSkip = 0; $nFail = 0; $nDry = 0
# Keep non-ASCII file names intact between Python and PowerShell.
$env:PYTHONIOENCODING = 'utf-8'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$lines = & $Py $Scan $Src 2>$null

foreach ($line in $lines) {
  $parts = $line -split "`t", 3
  if ($parts.Count -lt 3) { continue }
  $status = $parts[0]; $method = $parts[1]; $f = $parts[2]
  if ($status -eq 'MAYBE' -and $Strict) { continue }
  if ($status -ne 'C2PA' -and $status -ne 'MAYBE') { continue }

  $rel  = $f.Substring($Src.Length).TrimStart('\', '/')
  $out  = Join-Path $Dst $rel
  $dir  = Split-Path -Parent $out
  $ext  = [System.IO.Path]::GetExtension($out)          # with the dot, original case
  $stem = [System.IO.Path]::GetFileNameWithoutExtension($out)
  $tmp  = Join-Path $dir ($stem + '.partial' + $ext)

  switch ($ext.ToLowerInvariant()) {
    { $_ -in '.mp4', '.mov', '.m4v', '.m4a' } { $kinds = @('v', 'a'); $types = 'video|audio'
      $ffargs = @('-map', '0', '-c', 'copy', '-map_metadata', '-1', '-movflags', '+faststart') }
    '.mp3' { $kinds = @('a'); $types = 'audio'
      $ffargs = @('-map', '0:a', '-c', 'copy', '-map_metadata', '-1', '-id3v2_version', '0') }
    { $_ -in '.wav', '.aif', '.aiff' } { $kinds = @('a'); $types = 'audio'
      $ffargs = @('-map', '0:a', '-c', 'copy', '-map_metadata', '-1') }
    default { $kinds = $null }
  }
  # Note: 'continue' inside a PowerShell switch only leaves the switch, so the
  # loop-level skip happens here.
  if (-not $kinds) {
    "SKIP`t$rel`tnot an audio/video container ($ext); handle images separately"; $nSkip++; continue
  }

  if (Test-Path -LiteralPath $out) { "SKIP`t$rel`tdestination already exists"; $nSkip++; continue }
  if (Test-Path -LiteralPath $tmp) { "SKIP`t$rel`tleftover partial file exists: $tmp (inspect it, then move it aside)"; $nSkip++; continue }
  if ($DryRun) { "DRY`t$rel`t[$status/$method] ffmpeg $($ffargs -join ' ')"; $nDry++; continue }

  if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir | Out-Null }
  & ffmpeg -nostdin -v error -n -i $f @ffargs $tmp
  if ($LASTEXITCODE -ne 0) {
    $note = if (Test-Path -LiteralPath $tmp) { "partial kept: $tmp" } else { 'no output written' }
    "FAIL`t$rel`tffmpeg remux failed ($note)"; $nFail++; continue
  }

  $ok = $true; $why = ''
  foreach ($k in $kinds) {
    if ((Get-StreamMd5 $f $k) -ne (Get-StreamMd5 $tmp $k)) { $ok = $false; $why += " $k-stream md5 differs;" }
  }
  if ((Get-StreamList $f $types) -ne (Get-StreamList $tmp $types)) { $ok = $false; $why += ' stream list differs;' }
  $res = (& $Py $Scan --strict $tmp 2>$null) -join ''
  if ($res -like 'C2PA*') { $ok = $false; $why += ' C2PA still present;' }

  if ($ok) {
    # Move-Item without -Force refuses to replace an existing file.
    try { Move-Item -LiteralPath $tmp -Destination $out; "OK`t$rel"; $nOk++ }
    catch { "FAIL`t$rel`tcould not rename partial (kept: $tmp)"; $nFail++ }
  } else {
    "FAIL`t$rel`t$why (partial kept: $tmp)"; $nFail++
  }
}

Write-Host ("# ok={0} skipped={1} failed={2} dry={3}  (src={4} dst={5})" -f $nOk, $nSkip, $nFail, $nDry, $Src, $Dst)
if ($nFail -gt 0) { exit 1 } else { exit 0 }
