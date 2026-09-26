# P2-111 Investment Meaning Research Loop acceptance (SPEC v1.0).
# Isolated temp root. Does not overwrite production queue/check data.
$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$ServePath = Join-Path $RepoRoot 'serve.ps1'
$ReportPath = Join-Path $RepoRoot 'tmp\p2-111-investment-meaning-research-loop.json'
$script:TestPort = Get-Random -Minimum 18100 -Maximum 18900
$script:TempRoot = Join-Path $env:TEMP ('InvestorTwin-p2-111-' + [guid]::NewGuid().ToString('N'))
$script:ServerProc = $null
$fails = New-Object System.Collections.Generic.List[string]
$Utf8 = New-Object System.Text.UTF8Encoding $false

function Record([string]$name, [bool]$ok, [string]$detail = '') {
  if ($ok) {
    Write-Host ("PASS " + $name)
  } else {
    Write-Host ("FAIL " + $name + $(if ($detail) { ' | ' + $detail } else { '' }))
    [void]$fails.Add($name + $(if ($detail) { ': ' + $detail } else { '' }))
  }
}

function Write-JsonFile($path, $obj) {
  $dir = Split-Path -Parent $path
  if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
  [System.IO.File]::WriteAllText($path, ($obj | ConvertTo-Json -Depth 12), $Utf8)
}

function Read-JsonFile($path) {
  $text = [System.IO.File]::ReadAllText($path, $Utf8)
  return ($text | ConvertFrom-Json)
}

function New-PatchedServeScript($sourcePath, $destPath) {
  $src = [System.IO.File]::ReadAllText($sourcePath, $Utf8)
  $needle = 'Write-Output "Serving HTTP on http://localhost:$port/"'
  $idx = $src.IndexOf($needle)
  if ($idx -lt 0) { throw 'Unable to patch temp serve.ps1 header' }
  $end = $idx + $needle.Length
  if ($end -lt $src.Length -and $src[$end] -eq "`r") { $end++ }
  if ($end -lt $src.Length -and $src[$end] -eq "`n") { $end++ }
  $header = @"
`$root = Split-Path -Parent `$MyInvocation.MyCommand.Path
`$port = [int]`$env:INVESTORTWIN_TEST_PORT
`$listener = New-Object System.Net.HttpListener
`$listener.Prefixes.Add("http://localhost:`$port/")
try {
  `$listener.Start()
} catch {
  Write-Error "Port `$port is in use."
  exit 1
}
Write-Output "Serving HTTP on http://localhost:`$port/"

"@
  # Preserve UTF-8 BOM so Windows PowerShell 5.x keeps CJK forbid-list literals parseable.
  $utf8Bom = New-Object System.Text.UTF8Encoding $true
  [System.IO.File]::WriteAllText($destPath, ($header + $src.Substring($end)), $utf8Bom)
}

function Initialize-TempRoot {
  New-Item -ItemType Directory -Path $script:TempRoot -Force | Out-Null
  foreach ($name in @('data', 'research', 'scripts', 'js', 'tmp')) {
    New-Item -ItemType Directory -Path (Join-Path $script:TempRoot $name) -Force | Out-Null
  }
  New-PatchedServeScript $ServePath (Join-Path $script:TempRoot 'serve.ps1')

  Write-JsonFile (Join-Path $script:TempRoot 'data\research-queue.json') @{ items = @() }
  Write-JsonFile (Join-Path $script:TempRoot 'data\investment-checks.json') @{ schemaVersion = '1.0'; items = @() }
  Write-JsonFile (Join-Path $script:TempRoot 'data\morning-brief.json') @{ date = '2026-09-26'; items = @() }
  Write-JsonFile (Join-Path $script:TempRoot 'data\candidate-gate.json') @{ schemaVersion = '1.0'; dispositions = @() }
  Write-JsonFile (Join-Path $script:TempRoot 'data\research-candidates-handoff.json') @{
    schemaVersion = '1.0'
    generatedAt = '2026-09-26T00:00:00Z'
    news = @()
    events = @()
    evaluations = @()
    researchCandidates = @()
  }
  Write-JsonFile (Join-Path $script:TempRoot 'data\meaning-gate-state.json') @{ schemaVersion = '1.0'; seen = @{} }
  Write-JsonFile (Join-Path $script:TempRoot 'data\knowledge-index.json') @{ cards = @() }
  Write-JsonFile (Join-Path $script:TempRoot 'data\workflow-states.json') @{ items = @() }
  Write-JsonFile (Join-Path $script:TempRoot 'data\opportunity-radar.json') @{ items = @() }
  Write-JsonFile (Join-Path $script:TempRoot 'data\investment-thesis.json') @{ cards = @{} }
  Write-JsonFile (Join-Path $script:TempRoot 'data\investment-cases.json') @{ cases = @() }

  $cardDir = Join-Path $script:TempRoot 'research\cpo'
  New-Item -ItemType Directory -Path $cardDir -Force | Out-Null
  Write-JsonFile (Join-Path $cardDir 'card.json') @{
    id = 'cpo'
    title = 'CPO'
    status = 'researching'
    questions = @('Fixture card for P2-111')
    researchConclusion = @{ conclusion = 'fixture'; status = 'uncertain'; asOf = '2026-09-26' }
  }
}

function Start-TempServer {
  $logOut = Join-Path $script:TempRoot 'serve-out.log'
  $logErr = Join-Path $script:TempRoot 'serve-err.log'
  $env:INVESTORTWIN_TEST_PORT = [string]$script:TestPort
  $script:ServerProc = Start-Process -FilePath 'powershell.exe' -WorkingDirectory $script:TempRoot -PassThru -WindowStyle Hidden `
    -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', '.\serve.ps1') `
    -RedirectStandardOutput $logOut -RedirectStandardError $logErr
  for ($i = 0; $i -lt 50; $i++) {
    Start-Sleep -Milliseconds 300
    try {
      $probe = Invoke-WebRequest -Uri ("http://localhost:{0}/api/investment-check" -f $script:TestPort) -UseBasicParsing
      if ($probe.StatusCode -eq 200) { return }
    } catch { }
  }
  $errText = ''
  if (Test-Path $logErr) { $errText = Get-Content $logErr -Raw -ErrorAction SilentlyContinue }
  $outText = ''
  if (Test-Path $logOut) { $outText = Get-Content $logOut -Raw -ErrorAction SilentlyContinue }
  throw ("Temp serve.ps1 failed to start. OUT=$outText ERR=$errText")
}

function Stop-TempServer {
  if ($script:ServerProc -and -not $script:ServerProc.HasExited) {
    Stop-Process -Id $script:ServerProc.Id -Force -ErrorAction SilentlyContinue
  }
}

function Invoke-Check($bodyObj) {
  $uri = "http://localhost:$($script:TestPort)/api/investment-check"
  $json = ($bodyObj | ConvertTo-Json -Depth 10 -Compress)
  try {
    $res = Invoke-WebRequest -Uri $uri -Method POST -Body $json -ContentType 'application/json; charset=utf-8' -UseBasicParsing
    return @{
      ok = $true
      statusCode = [int]$res.StatusCode
      data = ($res.Content | ConvertFrom-Json)
    }
  } catch {
    $resp = $_.Exception.Response
    $code = 0
    $text = ''
    if ($resp) {
      $code = [int]$resp.StatusCode
      $reader = New-Object System.IO.StreamReader($resp.GetResponseStream())
      $text = $reader.ReadToEnd()
      $reader.Close()
    }
    $data = $null
    try { $data = $text | ConvertFrom-Json } catch { $data = @{ message = $text } }
    return @{ ok = $false; statusCode = $code; data = $data }
  }
}

function Get-Checks {
  $uri = "http://localhost:$($script:TestPort)/api/investment-check"
  $res = Invoke-WebRequest -Uri $uri -UseBasicParsing
  return ($res.Content | ConvertFrom-Json)
}

try {
  Initialize-TempRoot
  Start-TempServer

  $addBody = [PSCustomObject]@{
    action = 'add'
    question = 'Will this change affect my CPO investment thesis?'
    triggerEventRef = 'evt:test/p2111'
    triggerTitle = 'P2-111 fixture event'
  }
  $add = Invoke-Check $addBody
  Record 'T0-add-check' ($add.ok -and $add.data.item.id) ([string]$add.data.message)
  $checkId = [string]$add.data.item.id

  $badLink = Invoke-Check ([PSCustomObject]@{ action = 'linkResearch'; id = $checkId; researchRef = 'no-such-card-xyz' })
  Record 'A2-missing-card-rejected' ((-not $badLink.ok) -and ($badLink.statusCode -eq 404)) ("code=$($badLink.statusCode)")

  $goodLink = Invoke-Check ([PSCustomObject]@{ action = 'linkResearch'; id = $checkId; researchRef = 'cpo' })
  Record 'A1-link-existing-card' ($goodLink.ok -and ([string]$goodLink.data.item.researchRef -eq 'cpo')) ([string]$goodLink.data.item.researchRef)
  $reload = Get-Checks
  $reloaded = @($reload.items | Where-Object { $_.id -eq $checkId })[0]
  Record 'A3-researchRef-persisted' ([string]$reloaded.researchRef -eq 'cpo') ([string]$reloaded.researchRef)

  $handoff1 = Invoke-Check ([PSCustomObject]@{ action = 'handoffToQueue'; id = $checkId })
  Record 'B4-handoff-queue' ($handoff1.ok -and ([bool]$handoff1.data.queueAdded -eq $true)) ("added=$($handoff1.data.queueAdded)")
  $queue1 = Read-JsonFile (Join-Path $script:TempRoot 'data\research-queue.json')
  $ids1 = @($queue1.items | ForEach-Object { [string]$_.id })
  Record 'B4b-queue-has-card-id' ($ids1 -contains 'cpo') (($ids1 -join ','))
  Record 'B4c-queue-not-check-id' (-not ($ids1 -contains $checkId)) (($ids1 -join ','))

  $handoff2 = Invoke-Check ([PSCustomObject]@{ action = 'handoffToQueue'; id = $checkId })
  $queue2 = Read-JsonFile (Join-Path $script:TempRoot 'data\research-queue.json')
  $cpoCount = @($queue2.items | Where-Object { [string]$_.id -eq 'cpo' }).Count
  Record 'B5-duplicate-handoff' ($handoff2.ok -and ([bool]$handoff2.data.queueAdded -eq $false) -and ($cpoCount -eq 1)) ("added=$($handoff2.data.queueAdded);count=$cpoCount")

  $after = Get-Checks
  $still = @($after.items | Where-Object { $_.id -eq $checkId })[0]
  Record 'B6-check-retained' (($null -ne $still) -and ([string]$still.status -eq 'EscalatedToQueue')) ([string]$still.status)

  $statuses = @('SUPPORTED', 'CHALLENGED', 'CHANGED', 'UNKNOWN')
  foreach ($st in $statuses) {
    $assBody = [PSCustomObject]@{
      action = 'addAssessment'
      id = $checkId
      assessment = [PSCustomObject]@{
        status = $st
        researchRef = 'cpo'
        evidenceRefs = @(
          [PSCustomObject]@{ class = 'FACT'; newsRef = ("https://example.test/p2111-" + $st); claim = ("claim-" + $st) }
        )
        note = ("Assessment " + $st + " note - not a trade instruction")
        asOf = '2026-09-26'
      }
    }
    $ass = Invoke-Check $assBody
    Record ("C8-status-" + $st) ($ass.ok -and ([string]$ass.data.assessment.status -eq $st)) ([string]$ass.data.assessment.status)
  }
  $final = Get-Checks
  $finalItem = @($final.items | Where-Object { $_.id -eq $checkId })[0]
  $hist = @($finalItem.assessmentHistory)
  Record 'C7-assessment-written' ($hist.Count -ge 1) ("count=$($hist.Count)")
  Record 'C9-history-accumulates' ($hist.Count -eq 4) ("count=$($hist.Count)")
  $last = $hist[-1]
  $refs = @($last.evidenceRefs)
  Record 'C10-evidenceRefs-traceable' (($refs.Count -ge 1) -and ([string]$refs[0].newsRef -match 'example.test')) ([string]$refs[0].newsRef)

  $blob = ($finalItem | ConvertTo-Json -Depth 12)
  $tradeHit = $blob -match '\bBUY\b|\bSELL\b|\"EXIT\"'
  Record 'C11-no-trade-actions' (-not $tradeHit) ''

  $tradeNote = Invoke-Check ([PSCustomObject]@{
    action = 'addAssessment'
    id = $checkId
    assessment = [PSCustomObject]@{
      status = 'SUPPORTED'
      researchRef = 'cpo'
      evidenceRefs = @()
      note = 'Should BUY now'
      asOf = '2026-09-26'
    }
  })
  Record 'C11b-reject-buy-note' (-not $tradeNote.ok) ([string]$tradeNote.data.message)

  $beforeCount = @((Get-Checks).items).Count
  & python (Join-Path $RepoRoot 'tests\p2-013-investment-meaning-gate.py') | Out-Null
  $mgOk = ($LASTEXITCODE -eq 0)
  $afterCount = @((Get-Checks).items).Count
  Record 'C12-meaning-gate-unit' $mgOk ''
  Record 'C12b-no-auto-check-from-gate-test' ($beforeCount -eq $afterCount) ("before=$beforeCount after=$afterCount")

  $add2 = Invoke-Check ([PSCustomObject]@{ action = 'add'; question = 'Another check question?' })
  $noRefHandoff = Invoke-Check ([PSCustomObject]@{ action = 'handoffToQueue'; id = [string]$add2.data.item.id })
  Record 'B-extra-handoff-requires-ref' (-not $noRefHandoff.ok) ([string]$noRefHandoff.data.message)

} catch {
  Record 'HARNESS' $false ([string]$_.Exception.Message)
} finally {
  Stop-TempServer
  Start-Sleep -Milliseconds 300
}

$report = [ordered]@{
  ok = ($fails.Count -eq 0)
  timestamp = (Get-Date).ToUniversalTime().ToString('o')
  port = $script:TestPort
  tempRoot = $script:TempRoot
  fails = @($fails)
}
New-Item -ItemType Directory -Path (Join-Path $RepoRoot 'tmp') -Force | Out-Null
[System.IO.File]::WriteAllText($ReportPath, ($report | ConvertTo-Json -Depth 6), $Utf8)
Write-Host ("REPORT " + $ReportPath)
if ($fails.Count -gt 0) {
  Write-Host ("FAIL " + ($fails -join '; '))
  exit 1
}
Write-Host 'P2-111 INVESTMENT MEANING RESEARCH LOOP OK'
exit 0
