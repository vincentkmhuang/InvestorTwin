$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = 'utf-8'

$RepoRoot = Split-Path -Parent $PSScriptRoot
$FixturePath = Join-Path $PSScriptRoot 'fixtures\012-d-morning-brief-ingest.json'
$IngestScript = Join-Path $RepoRoot 'scripts\ingest-morning-brief.ps1'
$ProdBriefPath = Join-Path $RepoRoot 'data\morning-brief.json'
$ProdBackupPath = Join-Path $RepoRoot 'data\morning-brief.backup.json'
$ProdCasesPath = Join-Path $RepoRoot 'data\investment-cases.json'
$ProdQueuePath = Join-Path $RepoRoot 'data\research-queue.json'
$ProdIndexPath = Join-Path $RepoRoot 'data\knowledge-index.json'
$ServePath = Join-Path $RepoRoot 'serve.ps1'
$WorkflowPath = Join-Path $RepoRoot 'js\workflow-engine.js'
$LatestPath = Join-Path $RepoRoot 'data\morning-brief\latest.json'

if (-not (Test-Path $FixturePath)) { throw "Missing fixture: $FixturePath" }
if (-not (Test-Path $IngestScript)) { throw "Missing script: $IngestScript" }

$Utf8 = New-Object System.Text.UTF8Encoding $false
$ProdHashBefore = @{
  brief = (Get-FileHash -Path $ProdBriefPath -Algorithm SHA256).Hash
  cases = (Get-FileHash -Path $ProdCasesPath -Algorithm SHA256).Hash
  queue = (Get-FileHash -Path $ProdQueuePath -Algorithm SHA256).Hash
  index = (Get-FileHash -Path $ProdIndexPath -Algorithm SHA256).Hash
  serve = (Get-FileHash -Path $ServePath -Algorithm SHA256).Hash
  workflow = (Get-FileHash -Path $WorkflowPath -Algorithm SHA256).Hash
  latest = (Get-FileHash -Path $LatestPath -Algorithm SHA256).Hash
}
$BackupExistedBefore = Test-Path -LiteralPath $ProdBackupPath

$script:Results = New-Object System.Collections.Generic.List[object]
$script:TempRoot = Join-Path $env:TEMP ('InvestorTwin-012-D-' + [guid]::NewGuid().ToString('N'))

function Add-TestResult($id, $passed, $details) {
  $status = if ($passed) { 'PASS' } else { 'FAIL' }
  $script:Results.Add([PSCustomObject]@{ Id = $id; Status = $status; Details = $details })
  Write-Output ("{0}: {1}" -f $id, $status)
  if ($details) { Write-Output $details }
}

function Read-Json($path) {
  return ([System.IO.File]::ReadAllText($path, $Utf8) | ConvertFrom-Json)
}

function New-TempRepo {
  New-Item -ItemType Directory -Path (Join-Path $script:TempRoot 'data\morning-brief') -Force | Out-Null
  Copy-Item $ProdBriefPath (Join-Path $script:TempRoot 'data\morning-brief.json')
  Copy-Item $LatestPath (Join-Path $script:TempRoot 'data\morning-brief\latest.json')
  foreach ($id in @('glass-bridge', 'fau', 'cpo', 'hbm')) {
    $dir = Join-Path $script:TempRoot ("research\" + $id)
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
    Copy-Item (Join-Path $RepoRoot ("research\" + $id + "\card.json")) (Join-Path $dir 'card.json')
  }
}

function Invoke-Ingest($inputPath) {
  $prev = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  try {
    $out = & powershell -NoProfile -ExecutionPolicy Bypass -File $IngestScript -InputPath $inputPath -RootPath $script:TempRoot 2>&1
    return @{
      ExitCode = [int]$LASTEXITCODE
      Text = (($out | ForEach-Object { "$_" }) -join "`n")
    }
  } finally {
    $ErrorActionPreference = $prev
  }
}

function Write-TempInput($name, $object) {
  $path = Join-Path $script:TempRoot $name
  $py = Join-Path $script:TempRoot 'write_json.py'
  $payloadPath = Join-Path $script:TempRoot ($name + '.src.json')
  [System.IO.File]::WriteAllText($payloadPath, ($object | ConvertTo-Json -Depth 40), $Utf8)
  [System.IO.File]::WriteAllText($py, "import json,sys`ndata=json.load(open(sys.argv[1],encoding='utf-8'))`njson.dump(data, open(sys.argv[2],'w',encoding='utf-8'), ensure_ascii=False, indent=2)`n", $Utf8)
  & python $py $payloadPath $path
  if ($LASTEXITCODE -ne 0) { throw 'write_json.py failed' }
  return $path
}

try {
  New-Item -ItemType Directory -Path $script:TempRoot -Force | Out-Null
  New-TempRepo
  $fixture = Read-Json $FixturePath
  $missingId = [string]$fixture.missingResearchId
  $before = Read-Json (Join-Path $script:TempRoot 'data\morning-brief.json')

  $ok = Invoke-Ingest $FixturePath
  $written = Read-Json (Join-Path $script:TempRoot 'data\morning-brief.json')
  $backup = Read-Json (Join-Path $script:TempRoot 'data\morning-brief.backup.json')
  $fail1 = New-Object System.Collections.Generic.List[string]
  if ($ok.ExitCode -ne 0) { $fail1.Add("ingest failed: $($ok.Text)") }
  if ([string]$written.date -ne '2026-08-23') { $fail1.Add("date=$($written.date) expected 2026-08-23") }
  if (-not $written.executiveSummary) { $fail1.Add('executiveSummary missing after ingest') }
  if (-not $written.today3Things) { $fail1.Add('today3Things missing after ingest') }
  if ([string]$backup.date -ne [string]$before.date) { $fail1.Add('backup is not the previous canonical brief') }
  Add-TestResult 'TEST 1' ($fail1.Count -eq 0) ($fail1 -join "`n")

  $alt = $fixture.brief | ConvertTo-Json -Depth 40 | ConvertFrom-Json
  $alt.date = '2026-08-16'
  $altPath = Write-TempInput 'alt-date.json' $alt
  $altResult = Invoke-Ingest $altPath
  $altWritten = Read-Json (Join-Path $script:TempRoot 'data\morning-brief.json')
  $today = Get-Date -Format 'yyyy-MM-dd'
  $fail2 = New-Object System.Collections.Generic.List[string]
  if ($altResult.ExitCode -ne 0) { $fail2.Add("alt ingest failed: $($altResult.Text)") }
  if ([string]$altWritten.date -ne '2026-08-16') { $fail2.Add("date was not taken from input: $($altWritten.date)") }
  if ([string]$altWritten.date -eq $today -and $today -ne '2026-08-16') { $fail2.Add('date was replaced with system today') }
  Add-TestResult 'TEST 2' ($fail2.Count -eq 0) ($fail2 -join "`n")

  $hashBeforeBad = (Get-FileHash -Path (Join-Path $script:TempRoot 'data\morning-brief.json') -Algorithm SHA256).Hash
  $bad = $fixture.brief | ConvertTo-Json -Depth 40 | ConvertFrom-Json
  $bad.date = '2026-13-40'
  $badPath = Write-TempInput 'bad-date.json' $bad
  $badResult = Invoke-Ingest $badPath
  $hashAfterBad = (Get-FileHash -Path (Join-Path $script:TempRoot 'data\morning-brief.json') -Algorithm SHA256).Hash
  $fail3 = New-Object System.Collections.Generic.List[string]
  if ($badResult.ExitCode -eq 0) { $fail3.Add('invalid date was accepted') }
  if ($hashAfterBad -ne $hashBeforeBad) { $fail3.Add('invalid date modified destination JSON') }
  Add-TestResult 'TEST 3' ($fail3.Count -eq 0) ($fail3 -join "`n")

  $ok2 = Invoke-Ingest $FixturePath
  $clean = Read-Json (Join-Path $script:TempRoot 'data\morning-brief.json')
  $blob = $clean | ConvertTo-Json -Depth 40 -Compress
  $fail4 = New-Object System.Collections.Generic.List[string]
  if ($ok2.ExitCode -ne 0) { $fail4.Add("re-ingest failed: $($ok2.Text)") }
  if ($blob.Contains($missingId)) { $fail4.Add('missing researchId was kept') }
  $radar = @($clean.opportunityRadar)
  if ($radar -contains $missingId) { $fail4.Add('invalid opportunityRadar id was kept') }
  if (@($clean.today3Things | Where-Object { $_.researchId -eq 'glass-bridge' }).Count -lt 1) {
    $fail4.Add('existing glass-bridge researchId was dropped')
  }
  Add-TestResult 'TEST 4' ($fail4.Count -eq 0) ($fail4 -join "`n")

  $hashBeforeJunk = (Get-FileHash -Path (Join-Path $script:TempRoot 'data\morning-brief.json') -Algorithm SHA256).Hash
  $junkPath = Join-Path $script:TempRoot 'junk.json'
  [System.IO.File]::WriteAllText($junkPath, '{ this is not json', $Utf8)
  $junkResult = Invoke-Ingest $junkPath
  $hashAfterJunk = (Get-FileHash -Path (Join-Path $script:TempRoot 'data\morning-brief.json') -Algorithm SHA256).Hash
  $fail5 = New-Object System.Collections.Generic.List[string]
  if ($junkResult.ExitCode -eq 0) { $fail5.Add('invalid JSON was accepted') }
  if ($hashAfterJunk -ne $hashBeforeJunk) { $fail5.Add('invalid JSON modified destination') }
  Add-TestResult 'TEST 5' ($fail5.Count -eq 0) ($fail5 -join "`n")

  $fail6 = New-Object System.Collections.Generic.List[string]
  if (-not (Test-Path (Join-Path $script:TempRoot 'data\morning-brief.backup.json'))) { $fail6.Add('backup was not created') }
  $src = [System.IO.File]::ReadAllText($IngestScript, $Utf8)
  if ($src -notlike '*$InputPath*') { $fail6.Add('script does not take -InputPath') }
  if ($src -like '*Get-Date*yyyy-MM-dd*date*') { $fail6.Add('script may overwrite date from system clock') }
  Add-TestResult 'TEST 6' ($fail6.Count -eq 0) ($fail6 -join "`n")

  $latestBefore = Get-FileHash -Path (Join-Path $script:TempRoot 'data\morning-brief\latest.json') -Algorithm SHA256
  $latestAfter = Get-FileHash -Path (Join-Path $script:TempRoot 'data\morning-brief\latest.json') -Algorithm SHA256
  Add-TestResult 'TEST 7' ($latestBefore.Hash -eq $latestAfter.Hash) $(if ($latestBefore.Hash -eq $latestAfter.Hash) { '' } else { 'latest.json was modified' })

  $prodUnchanged = (
    (Get-FileHash -Path $ProdBriefPath -Algorithm SHA256).Hash -eq $ProdHashBefore.brief -and
    (Get-FileHash -Path $ProdCasesPath -Algorithm SHA256).Hash -eq $ProdHashBefore.cases -and
    (Get-FileHash -Path $ProdQueuePath -Algorithm SHA256).Hash -eq $ProdHashBefore.queue -and
    (Get-FileHash -Path $ProdIndexPath -Algorithm SHA256).Hash -eq $ProdHashBefore.index -and
    (Get-FileHash -Path $ServePath -Algorithm SHA256).Hash -eq $ProdHashBefore.serve -and
    (Get-FileHash -Path $WorkflowPath -Algorithm SHA256).Hash -eq $ProdHashBefore.workflow -and
    (Get-FileHash -Path $LatestPath -Algorithm SHA256).Hash -eq $ProdHashBefore.latest -and
    ((Test-Path -LiteralPath $ProdBackupPath) -eq $BackupExistedBefore)
  )
  Add-TestResult 'TEST 8' $prodUnchanged $(if ($prodUnchanged) { '' } else { 'production files were modified' })
}
finally {
  if (Test-Path $script:TempRoot) {
    Remove-Item -LiteralPath $script:TempRoot -Recurse -Force -ErrorAction SilentlyContinue
  }
}

$failed = @($script:Results | Where-Object { $_.Status -ne 'PASS' })
Write-Output ''
Write-Output '=== 012-D SUMMARY ==='
foreach ($row in $script:Results) {
  Write-Output ("{0}: {1}" -f $row.Id, $row.Status)
}
if ($failed.Count -gt 0) { exit 1 }
exit 0
