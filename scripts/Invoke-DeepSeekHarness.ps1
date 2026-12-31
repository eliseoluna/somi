#Requires -Version 7.0
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidateNotNullOrEmpty()]
    [string]$Task
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$harness = Get-Command dsh -CommandType Application -ErrorAction Stop |
    Select-Object -First 1

$temp = [System.IO.Path]::GetFullPath([System.IO.Path]::GetTempPath())
$repo = [System.IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
$prefix = $repo + [System.IO.Path]::DirectorySeparatorChar
if ($temp.TrimEnd('\', '/').Equals($repo, [StringComparison]::OrdinalIgnoreCase) -or
    $temp.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'The temporary directory must be outside the Somi checkout.'
}

$runDir = New-Item -ItemType Directory -Path (Join-Path $temp "somi-dsh-$([guid]::NewGuid())")
$scratch = New-Item -ItemType Directory -Path (Join-Path $runDir.FullName 'work')
$events = Join-Path $runDir.FullName 'events.jsonl'
$diagnostics = Join-Path $runDir.FullName 'stderr.log'
$prompt = @"
$Task

Stay inside this scratch directory. Do not delegate, use Git, install dependencies,
run generated code, or access files outside this directory.
"@

Push-Location -LiteralPath $scratch.FullName
try {
    $prompt | & $harness.Source headless --permission-mode workspace-write --approval-policy never --json - > $events 2> $diagnostics
    $harnessExit = $LASTEXITCODE
}
finally {
    Pop-Location
}

$finalStatus = 'missing'
foreach ($line in [System.IO.File]::ReadLines($events)) {
    if (-not $line.TrimStart().StartsWith('{')) { continue }
    try {
        $entry = ConvertFrom-Json -InputObject $line -AsHashtable -ErrorAction Stop
    }
    catch {
        continue
    }
    if ($entry -is [System.Collections.IDictionary] -and $entry['type'] -eq 'final') {
        $finalStatus = if ($entry['status'] -eq 'completed') { 'completed' } else { 'incomplete' }
    }
}

[pscustomobject]@{
    ScratchDirectory = $scratch.FullName
    EventsLog = $events
    DiagnosticsLog = $diagnostics
    HarnessExitCode = $harnessExit
    FinalStatus = $finalStatus
}

if ($harnessExit -ne 0) { exit $harnessExit }
if ($finalStatus -ne 'completed') { exit 1 }
