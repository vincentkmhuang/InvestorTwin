# 031-E1 Morning Brief daily update (manual or future Task Scheduler).
# Collector then Generator. One-shot. Do not register a scheduled task here.
param(
  [string]$RootPath,
  [string]$InputPath,
  [string]$PythonPath,
  [switch]$Live
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = 'utf-8'
$Utf8 = New-Object System.Text.UTF8Encoding $false

if (-not $RootPath) {
  $RootPath = Split-Path -Parent $PSScriptRoot
}
$RootPath = [System.IO.Path]::GetFullPath($RootPath)

$CollectScript = Join-Path $PSScriptRoot 'collect-evidence.ps1'
$NewsCollectPy = Join-Path $PSScriptRoot 'collect-news.py'
$GenerateScript = Join-Path $PSScriptRoot 'generate-morning-brief.ps1'
$GenerateAiPy = Join-Path $PSScriptRoot 'generate-morning-brief-ai.py'
$LockPath = Join-Path $RootPath 'data\morning-brief-update.lock'
$StatusPath = Join-Path $RootPath 'data\morning-brief-update-status.json'
$HandoffPath = Join-Path $RootPath 'data\research-candidates-handoff.json'
$NewsStoreRoot = Join-Path $RootPath 'data\news'
$FreshnessPy = Join-Path $PSScriptRoot 'morning-brief-handoff-freshness.py'
$EvidenceRunsRoot = Join-Path $RootPath 'data\evidence\runs'
$script:LockOwned = $false
$script:StartedAt = $null

if (-not (Test-Path -LiteralPath $CollectScript)) { throw "Missing collector wrapper: $CollectScript" }
if (-not (Test-Path -LiteralPath $GenerateScript)) { throw "Missing generator wrapper: $GenerateScript" }
if (-not (Test-Path -LiteralPath $NewsCollectPy)) { throw "Missing news collect pipeline: $NewsCollectPy" }
if (-not (Test-Path -LiteralPath $FreshnessPy)) { throw "Missing freshness helper: $FreshnessPy" }

if ($Live -and $InputPath) {
  throw "Use either -InputPath or -Live, not both."
}
if (-not $Live -and -not $InputPath) {
  throw "InputPath fixture is required unless -Live is set."
}

function Get-UtcStamp {
  return [DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ssZ')
}

function Write-UpdateStatus {
  param(
    [bool]$Ok,
    [int]$ExitCode,
    [string]$Stage,
    [string]$ErrorText,
    [string]$BriefDate,
    [string]$RunId,
    [object]$Freshness = $null
  )
  $dir = Split-Path -Parent $StatusPath
  if (-not (Test-Path -LiteralPath $dir)) {
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
  }
  $payload = [ordered]@{
    ok = [bool]$Ok
    startedAt = $script:StartedAt
    finishedAt = (Get-UtcStamp)
    briefDate = $(if ($BriefDate) { $BriefDate } else { $null })
    runId = $(if ($RunId) { $RunId } else { $null })
    exitCode = [int]$ExitCode
    stage = $Stage
    error = $(if ($ErrorText) { $ErrorText } else { $null })
    freshness = $null
  }
  if ($null -ne $Freshness) {
    $payload.freshness = $Freshness
  }
  [System.IO.File]::WriteAllText($StatusPath, (($payload | ConvertTo-Json -Depth 8 -Compress) + "`n"), $Utf8)
}

function Complete-Update {
  param(
    [int]$Code,
    [string]$Stage,
    [string]$ErrorText,
    [string]$BriefDate,
    [string]$RunId,
    [object]$Freshness = $null
  )
  $ok = ($Code -eq 0)
  if (-not $script:StartedAt) { $script:StartedAt = (Get-UtcStamp) }
  Write-UpdateStatus -Ok $ok -ExitCode $Code -Stage $Stage -ErrorText $ErrorText -BriefDate $BriefDate -RunId $RunId -Freshness $Freshness
  if ($ok) { Write-Output 'DAILY_UPDATE_OK' } else { Write-Output 'DAILY_UPDATE_FAIL' }
  exit $Code
}

function Get-EvidenceBriefDate([string]$RunId) {
  if (-not $RunId) { return $null }
  $runJson = Join-Path $EvidenceRunsRoot ($RunId + '\run.json')
  if (-not (Test-Path -LiteralPath $runJson)) { return $null }
  try {
    $obj = ([System.IO.File]::ReadAllText($runJson, $Utf8) | ConvertFrom-Json)
    $asOf = [string]$obj.expectedAsOf
    if ($asOf -match '^\d{4}-\d{2}-\d{2}$') { return $asOf }
  } catch { }
  return $null
}

function Get-NewsPipelineStatusFromText([string]$NewsText, [int]$NewsCode) {
  # Prefer collect-news summary JSON status; fall back on exit code.
  if ($NewsText -match '"status"\s*:\s*"(?<st>[^"]+)"') {
    # First "status" in schema may be nested; prefer top-level after kind/news-collect.
    $matchesAll = [regex]::Matches($NewsText, '"status"\s*:\s*"(?<st>[^"]+)"')
    foreach ($m in $matchesAll) {
      $st = [string]$m.Groups['st'].Value
      if ($st -in @('ok', 'reuse', 'failed', 'skipped_no_new_news', 'skipped_insufficient_news')) {
        return $st
      }
    }
  }
  if ($NewsCode -ne 0) { return 'failed' }
  return 'ok'
}

function Invoke-HandoffFreshnessGate {
  param(
    [string]$PythonExe,
    [string]$BriefDate,
    [string]$PipelineStatus
  )
  $prev = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  try {
    $out = & $PythonExe $FreshnessPy `
      --handoff $HandoffPath `
      --brief-date $BriefDate `
      --pipeline-status $PipelineStatus 2>&1
    $code = [int]$LASTEXITCODE
  } finally {
    $ErrorActionPreference = $prev
  }
  $text = (($out | ForEach-Object { "$_" }) -join "`n")
  if ($code -ne 0) {
    return @{
      ok = $false
      raw = $text
      obj = [PSCustomObject]@{
        status = 'INCOMPLETE'
        allowGenerate = $false
        blockReason = 'freshness_cli_failed'
        newsPipelineStatus = $PipelineStatus
        briefDate = $BriefDate
      }
    }
  }
  try {
    $obj = $text | ConvertFrom-Json
  } catch {
    return @{
      ok = $false
      raw = $text
      obj = [PSCustomObject]@{
        status = 'INCOMPLETE'
        allowGenerate = $false
        blockReason = 'freshness_json_parse_failed'
        newsPipelineStatus = $PipelineStatus
        briefDate = $BriefDate
      }
    }
  }
  return @{ ok = $true; raw = $text; obj = $obj }
}

function Test-ProcessAlive([int]$ProcessId) {
  if ($ProcessId -le 0) { return $false }
  try {
    Get-Process -Id $ProcessId -ErrorAction Stop | Out-Null
    return $true
  } catch {
    return $false
  }
}

function Read-LockPid($path) {
  try {
    if (-not (Test-Path -LiteralPath $path)) { return 0 }
    $obj = ([System.IO.File]::ReadAllText($path, $Utf8) | ConvertFrom-Json)
    return [int]$obj.pid
  } catch {
    return 0
  }
}

function Enter-UpdateLock {
  $dir = Split-Path -Parent $LockPath
  if (-not (Test-Path -LiteralPath $dir)) {
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
  }
  if (Test-Path -LiteralPath $LockPath) {
    $existing = Read-LockPid $LockPath
    if (Test-ProcessAlive $existing) {
      return $false
    }
    Remove-Item -LiteralPath $LockPath -Force -ErrorAction SilentlyContinue
  }
  $payload = (@{ pid = $PID; startedAt = (Get-UtcStamp) } | ConvertTo-Json -Compress) + "`n"
  [System.IO.File]::WriteAllText($LockPath, $payload, $Utf8)
  Start-Sleep -Milliseconds 50
  if ((Read-LockPid $LockPath) -ne $PID) {
    return $false
  }
  $script:LockOwned = $true
  return $true
}

function Exit-UpdateLock {
  if (-not $script:LockOwned) { return }
  if (Test-Path -LiteralPath $LockPath) {
    $existing = Read-LockPid $LockPath
    if (($existing -eq $PID) -or ($existing -eq 0)) {
      Remove-Item -LiteralPath $LockPath -Force -ErrorAction SilentlyContinue
    }
  }
  $script:LockOwned = $false
}

function Test-PythonExe([string]$Path) {
  if (-not $Path) { return $false }
  if ($Path -ne 'python' -and -not (Test-Path -LiteralPath $Path)) { return $false }
  $prev = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  try {
    & $Path -c "import sys; raise SystemExit(0)" 2>&1 | Out-Null
    return ($LASTEXITCODE -eq 0)
  } catch {
    return $false
  } finally {
    $ErrorActionPreference = $prev
  }
}

function Resolve-InvestorTwinPython([string]$Requested) {
  if ($Requested) {
    if (Test-PythonExe $Requested) { return $Requested }
    return $null
  }
  if ($env:INVESTORTWIN_PYTHON) {
    if (Test-PythonExe $env:INVESTORTWIN_PYTHON) { return $env:INVESTORTWIN_PYTHON }
    return $null
  }
  $py = Get-Command py -ErrorAction SilentlyContinue
  if ($py) {
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
      $exe = (& py -3 -c "import sys; print(sys.executable)" 2>$null | Select-Object -First 1)
      if ($LASTEXITCODE -eq 0 -and $exe) {
        $exe = [string]$exe.Trim()
        if (Test-PythonExe $exe) { return $exe }
      }
    } catch { }
    finally { $ErrorActionPreference = $prev }
  }
  $cmd = Get-Command python -ErrorAction SilentlyContinue
  if ($cmd -and $cmd.Source -and (Test-PythonExe $cmd.Source)) { return $cmd.Source }
  return $null
}

function Invoke-ChildScript($file, $argSplat) {
  $pwsh = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
  if (-not (Test-Path -LiteralPath $pwsh)) {
    throw "Windows PowerShell not found: $pwsh"
  }
  $named = @{}
  $flags = New-Object System.Collections.Generic.List[string]
  foreach ($key in @($argSplat.Keys)) {
    $val = $argSplat[$key]
    if ($val -is [switch]) {
      if ($val.IsPresent) { [void]$flags.Add('-' + $key) }
    } elseif ($val -is [bool]) {
      if ($val) { [void]$flags.Add('-' + $key) }
    } elseif ($null -ne $val -and [string]$val -ne '') {
      $named[$key] = [string]$val
    }
  }
  $prev = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  try {
    $out = & $pwsh -NoProfile -ExecutionPolicy Bypass -File $file @named @($flags.ToArray()) 2>&1
    return @{ ExitCode = [int]$LASTEXITCODE; Text = (($out | ForEach-Object { "$_" }) -join "`n") }
  } finally {
    $ErrorActionPreference = $prev
  }
}

$script:StartedAt = Get-UtcStamp

try {
  $resolvedPython = Resolve-InvestorTwinPython $PythonPath
  if (-not $resolvedPython) {
    Write-Output 'DAILY_UPDATE_PYTHON_MISSING'
    Complete-Update -Code 3 -Stage 'python' -ErrorText 'Python executable was not found. Set -PythonPath or INVESTORTWIN_PYTHON to an absolute interpreter path.'
  }
  $env:INVESTORTWIN_PYTHON = $resolvedPython

  if (-not (Enter-UpdateLock)) {
    Write-Output 'DAILY_UPDATE_LOCK'
    Write-Output 'DAILY_UPDATE_FAIL'
    exit 4
  }

  $collectArgs = @{
    RootPath = $RootPath
    PythonPath = $resolvedPython
  }
  if ($Live) { $collectArgs.Live = $true }
  if ($InputPath) { $collectArgs.InputPath = $InputPath }

  Write-Output 'DAILY_UPDATE_COLLECT'
  $collect = Invoke-ChildScript $CollectScript $collectArgs
  Write-Output $collect.Text
  $runId = $null
  if ($collect.Text -match 'runId=(run-\S+)') { $runId = $Matches[1].Trim() }
  $hasAiGenerator = ($Live -and (Test-Path -LiteralPath $GenerateAiPy))
  $hasGeminiKey = ($env:GEMINI_API_KEY -or (Test-Path -LiteralPath (Join-Path $RootPath '.env.local')) -or (Test-Path -LiteralPath (Join-Path $RootPath '.env')))
  if ($collect.ExitCode -ne 0 -and -not ($hasAiGenerator -and $hasGeminiKey)) {
    Complete-Update -Code $collect.ExitCode -Stage 'collect' -ErrorText $collect.Text -RunId $runId
  }

  # P2-022 / P2-066: News Collect → integrate → handoff.
  # Discovery stage is wired inside collect-news.py but gated by
  # web-discovery-daily.enabled (default false). Discovery failures are fail-soft at collect.
  # P2-MB-F01 Step 2B: Freshness Gate decides whether generate may run.
  Write-Output 'DAILY_UPDATE_NEWS'
  $prev = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  try {
    $newsOut = & $resolvedPython $NewsCollectPy `
      --store-root $NewsStoreRoot `
      --publish-handoff $HandoffPath `
      --replace-handoff 2>&1
    $newsCode = [int]$LASTEXITCODE
  } finally {
    $ErrorActionPreference = $prev
  }
  $newsText = (($newsOut | ForEach-Object { "$_" }) -join "`n")
  Write-Output $newsText
  if ($newsCode -ne 0) {
    Write-Output 'DAILY_UPDATE_NEWS_SOFT_FAIL'
  }

  # Stage 2 (Option A): AI Rev A8 generator with Google Search Grounding (Live only).
  # If GEMINI_API_KEY is missing (exit 10) or API fails, falls back seamlessly to local generator.
  if ($hasAiGenerator) {
    Write-Output 'DAILY_UPDATE_AI_REVA8'
    $prevAi = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
      $aiOut = & $resolvedPython $GenerateAiPy --root $RootPath 2>&1
      $aiCode = [int]$LASTEXITCODE
    } finally {
      $ErrorActionPreference = $prevAi
    }
    $aiText = (($aiOut | ForEach-Object { "$_" }) -join "`n")
    Write-Output $aiText
    if ($aiCode -eq 0) {
      $aiBriefDate = (Get-Date).ToString('yyyy-MM-dd')
      if ($aiText -match 'date=(\d{4}-\d{2}-\d{2})') { $aiBriefDate = $Matches[1] }
      $aiFresh = [PSCustomObject]@{
        schemaVersion = '1.0'
        kind = 'handoff-freshness'
        briefDate = $aiBriefDate
        handoffAsOf = $aiBriefDate
        contentLagDays = 0
        contentMaxLagDays = 1
        contentWithinWindow = $true
        newsPipelineStatus = 'ok'
        status = 'FRESH'
        notes = @('ai_rev_a8_search_grounded')
        allowGenerate = $true
      }
      Complete-Update -Code 0 -Stage 'complete_ai_reva8' -BriefDate $aiBriefDate -RunId $runId -Freshness $aiFresh
    } elseif ($aiCode -eq 10) {
      Write-Output 'DAILY_UPDATE_AI_SKIP_NO_KEY'
    } else {
      Write-Output 'DAILY_UPDATE_AI_FALLBACK_LOCAL'
    }
  }

  $briefDate = Get-EvidenceBriefDate $runId
  if (-not $briefDate) {
    $briefDate = [DateTime]::UtcNow.ToString('yyyy-MM-dd')
  }
  $pipelineStatus = Get-NewsPipelineStatusFromText -NewsText $newsText -NewsCode $newsCode

  Write-Output 'DAILY_UPDATE_FRESHNESS_GATE'
  Write-Output ("briefDate=" + $briefDate)
  Write-Output ("newsPipelineStatus=" + $pipelineStatus)
  $gate = Invoke-HandoffFreshnessGate -PythonExe $resolvedPython -BriefDate $briefDate -PipelineStatus $pipelineStatus
  Write-Output $gate.raw
  $freshObj = $gate.obj
  $freshStatus = [string]$freshObj.status
  $allowGenerate = $false
  if ($null -ne $freshObj.PSObject.Properties['allowGenerate']) {
    $allowGenerate = [bool]$freshObj.allowGenerate
  }

  if (-not $allowGenerate) {
    # Do NOT delete or rewrite data/morning-brief.json. Leave canonical Brief untouched.
    Write-Output 'DAILY_UPDATE_FRESHNESS_BLOCK'
    Write-Output ("freshness.status=" + $freshStatus)
    if ($freshStatus -eq 'STALE') {
      Complete-Update -Code 5 -Stage 'freshness_stale' -ErrorText 'Handoff/content freshness STALE; generate blocked (canonical Brief preserved).' -BriefDate $briefDate -RunId $runId -Freshness $freshObj
    }
    Complete-Update -Code 6 -Stage 'freshness_incomplete' -ErrorText 'Handoff/content freshness INCOMPLETE; generate blocked (canonical Brief preserved).' -BriefDate $briefDate -RunId $runId -Freshness $freshObj
  }

  Write-Output ("DAILY_UPDATE_FRESHNESS_ALLOW status=" + $freshStatus)
  Write-Output 'DAILY_UPDATE_GENERATE'
  # Step 2C: pass pipeline status so Generator stamps NO_NEW_NEWS (not fake FRESH).
  # Does not change gate rules — Generator reuses Step 2A classify with this axis.
  $env:INVESTORTWIN_NEWS_PIPELINE_STATUS = $pipelineStatus
  $gen = Invoke-ChildScript $GenerateScript @{
    RootPath = $RootPath
    PythonPath = $resolvedPython
  }
  Write-Output $gen.Text
  if ($gen.Text -match 'date=(\d{4}-\d{2}-\d{2})') { $briefDate = $Matches[1] }
  if ($gen.ExitCode -ne 0) {
    Complete-Update -Code $gen.ExitCode -Stage 'generate' -ErrorText $gen.Text -BriefDate $briefDate -RunId $runId -Freshness $freshObj
  }

  Complete-Update -Code 0 -Stage 'complete' -BriefDate $briefDate -RunId $runId -Freshness $freshObj
}
catch {
  Write-Output ('DAILY_UPDATE_EXCEPTION ' + $_.Exception.Message)
  Complete-Update -Code 1 -Stage 'exception' -ErrorText ([string]$_.Exception.Message) -BriefDate $briefDate -RunId $runId
}
finally {
  Exit-UpdateLock
}
