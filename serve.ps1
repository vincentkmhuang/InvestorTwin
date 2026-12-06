$root = Split-Path -Parent $MyInvocation.MyCommand.Path
. (Join-Path $root 'scripts\generate-knowledge-index.ps1')
Update-KnowledgeIndex -RootPath $root | Out-Null
Write-Output 'Knowledge index generated.'
$port = 8765
$myPid = $PID
$myParentPid = (Get-CimInstance Win32_Process -Filter "ProcessId=$myPid" -ErrorAction SilentlyContinue).ParentProcessId
Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" -ErrorAction SilentlyContinue |
  Where-Object { $_.ProcessId -ne $myPid -and $_.ProcessId -ne $myParentPid -and $_.CommandLine -like "*serve.ps1*" } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 1

$listener = New-Object System.Net.HttpListener
$listener.Prefixes.Add("http://localhost:$port/")
$listener.Prefixes.Add("http://vincent.tailb392b5.ts.net:$port/")
try {
  $listener.Start()
} catch {
  Write-Error "Port $port is in use. Close the existing server and run serve.ps1 again."
  exit 1
}
Write-Output "Serving HTTP on http://localhost:$port/"

function Send-Json($response, $obj, $statusCode = 200) {
  $response.StatusCode = $statusCode
  $response.ContentType = 'application/json; charset=utf-8'
  $json = $obj | ConvertTo-Json -Depth 10 -Compress
  $bytes = [System.Text.Encoding]::UTF8.GetBytes($json)
  $response.OutputStream.Write($bytes, 0, $bytes.Length)
}

function Read-Body($request) {
  if (-not $request.HasEntityBody) { return $null }
  $reader = New-Object System.IO.StreamReader($request.InputStream, [System.Text.Encoding]::UTF8)
  $text = $reader.ReadToEnd()
  if ([string]::IsNullOrWhiteSpace($text)) { return $null }
  return $text | ConvertFrom-Json
}

function Get-GitCommit($rootPath) {
  try {
    $hash = git -C $rootPath rev-parse --short HEAD 2>$null
    if ($hash) { return $hash.Trim() }
  } catch {}
  return 'unknown'
}

function Get-GitBuildDate($rootPath, $fallback) {
  try {
    $dt = git -C $rootPath log -1 --format=%cs 2>$null
    if ($dt) { return $dt.Trim() }
  } catch {}
  if ($fallback) { return [string]$fallback }
  return 'unknown'
}

function Get-Utf8NoBom {
  return New-Object System.Text.UTF8Encoding $false
}

function Read-Utf8Json($path) {
  $text = [System.IO.File]::ReadAllText($path, (Get-Utf8NoBom))
  return $text | ConvertFrom-Json
}

function Write-Utf8Text($path, $text) {
  [System.IO.File]::WriteAllText($path, $text, (Get-Utf8NoBom))
}

function Resolve-InvestorTwinPython {
  $candidates = @(
    $env:INVESTORTWIN_PYTHON,
    'C:\Users\Vince\AppData\Local\Python\pythoncore-3.14-64\python.exe',
    'C:\Users\Vince\AppData\Local\Python\bin\python.exe'
  ) | Where-Object { $_ -and (Test-Path -LiteralPath $_) }
  $found = $candidates | Select-Object -First 1
  if ($found) { return $found }
  $cmd = Get-Command python -ErrorAction SilentlyContinue
  if ($cmd) { return $cmd.Source }
  return $null
}

function Invoke-MarketResearchRunner($rootPath, [string[]]$argList) {
  return Invoke-PythonWorkflowRunner $rootPath 'scripts\run-market-research-ai.py' $argList
}

function Invoke-ModelBuilderRunner($rootPath, [string[]]$argList) {
  return Invoke-PythonWorkflowRunner $rootPath 'scripts\run-model-builder-ai.py' $argList
}

function Invoke-EarningsReviewRunner($rootPath, [string[]]$argList) {
  return Invoke-PythonWorkflowRunner $rootPath 'scripts\run-earnings-review-ai.py' $argList
}

function Invoke-TodayVerifyRunner($rootPath, [string[]]$argList) {
  return Invoke-PythonWorkflowRunner $rootPath 'scripts\run-today-verify-ai.py' $argList
}

function Invoke-QueueScreenRunner($rootPath, [string[]]$argList) {
  return Invoke-PythonWorkflowRunner $rootPath 'scripts\run-queue-screen-ai.py' $argList
}

function Invoke-DecisionMemoRunner($rootPath, [string[]]$argList) {
  return Invoke-PythonWorkflowRunner $rootPath 'scripts\run-decision-memo-ai.py' $argList
}

function Invoke-PortfolioReviewRunner($rootPath, [string[]]$argList) {
  return Invoke-PythonWorkflowRunner $rootPath 'scripts\run-portfolio-review-ai.py' $argList
}

function Invoke-PythonWorkflowRunner($rootPath, [string]$relativeScript, [string[]]$argList) {
  $pyExe = Resolve-InvestorTwinPython
  if (-not $pyExe) {
    return [PSCustomObject]@{ exitCode = 1; payload = @{ ok = $false; error = 'python_not_found'; message = '找不到本機 Python 執行檔' } }
  }
  $scriptPath = Join-Path $rootPath $relativeScript
  if (-not (Test-Path -LiteralPath $scriptPath)) {
    return [PSCustomObject]@{ exitCode = 1; payload = @{ ok = $false; error = 'runner_missing'; message = "找不到 $relativeScript" } }
  }
  $psi = New-Object System.Diagnostics.ProcessStartInfo
  $psi.FileName = $pyExe
  $quoted = @($scriptPath, '--root', $rootPath) + $argList | ForEach-Object {
    $s = [string]$_
    if ($s -match '[\s"]') { '"' + ($s -replace '"', '\"') + '"' } else { $s }
  }
  $psi.Arguments = ($quoted -join ' ')
  $psi.WorkingDirectory = $rootPath
  $psi.UseShellExecute = $false
  $psi.RedirectStandardOutput = $true
  $psi.RedirectStandardError = $true
  $psi.StandardOutputEncoding = [System.Text.Encoding]::UTF8
  $psi.StandardErrorEncoding = [System.Text.Encoding]::UTF8
  $psi.EnvironmentVariables['PYTHONIOENCODING'] = 'utf-8'
  $proc = New-Object System.Diagnostics.Process
  $proc.StartInfo = $psi
  [void]$proc.Start()
  $stdout = $proc.StandardOutput.ReadToEnd()
  $stderr = $proc.StandardError.ReadToEnd()
  $proc.WaitForExit()
  $code = $proc.ExitCode
  $parsed = $null
  if (-not [string]::IsNullOrWhiteSpace($stdout)) {
    try { $parsed = $stdout.Trim() | ConvertFrom-Json } catch { $parsed = $null }
  }
  if ($null -eq $parsed) {
    $errMsg = if (-not [string]::IsNullOrWhiteSpace($stderr)) { $stderr.Trim() } else { $stdout.Trim() }
    $parsed = @{ ok = $false; error = 'runner_output_error'; message = $errMsg }
  }
  return [PSCustomObject]@{ exitCode = $code; payload = $parsed }
}

function ConvertTo-JsonArrayText($items) {
  $list = @($items)
  if ($list.Count -eq 0) { return '[]' }
  $parts = foreach ($item in $list) {
    ($item | ConvertTo-Json -Depth 10 -Compress)
  }
  return '[' + ($parts -join ',') + ']'
}

function Write-ResearchCardJson($cardPath, $cardObj, $questions) {
  $arrayKeys = @('tags', 'related', 'researchConclusionHistory', 'candidateLinks')
  $parts = New-Object System.Collections.Generic.List[string]
  $wroteQuestions = $false
  foreach ($prop in $cardObj.PSObject.Properties) {
    $key = $prop.Name
    if ($key -eq 'questions') {
      $wroteQuestions = $true
      [void]$parts.Add('"questions":' + (ConvertTo-JsonArrayText $questions))
    } elseif ($key -in $arrayKeys) {
      [void]$parts.Add('"' + $key + '":' + (ConvertTo-JsonArrayText @($prop.Value)))
    } else {
      [void]$parts.Add('"' + $key + '":' + ($prop.Value | ConvertTo-Json -Depth 10 -Compress))
    }
  }
  if (-not $wroteQuestions) {
    [void]$parts.Add('"questions":' + (ConvertTo-JsonArrayText $questions))
  }
  Write-Utf8Text $cardPath ('{' + ($parts -join ',') + '}')
}

function Get-AsArray($value) {
  if ($null -eq $value) { return @() }
  return @($value)
}

function Get-JsonString($value) {
  return ([string]$value | ConvertTo-Json -Compress)
}

function Get-JsonNullOrString($value) {
  if ($null -eq $value -or $value -eq '') { return 'null' }
  return Get-JsonString $value
}

function Get-JsonNullOrNumber($value) {
  if ($null -eq $value -or $value -eq '') { return 'null' }
  try {
    return ([double]$value).ToString([System.Globalization.CultureInfo]::InvariantCulture)
  } catch {
    return 'null'
  }
}

function ConvertTo-EvidenceJson($items) {
  $list = Get-AsArray $items
  if ($list.Count -eq 0) { return '[]' }
  $parts = foreach ($item in $list) {
    $text = Get-JsonString $item.text
    $rid = if ($null -eq $item.researchId -or $item.researchId -eq '') { 'null' } else { Get-JsonString $item.researchId }
    ('{"text":' + $text + ',"researchId":' + $rid + '}')
  }
  return '[' + ($parts -join ',') + ']'
}

function Get-AllowedDecisionStances {
  return @('watch', 'pass', 'initiate', 'hold', 'reduce', 'exit', 'review')
}

function Test-IsJsonObject($value) {
  if ($null -eq $value) { return $false }
  return ($value -is [System.Management.Automation.PSObject] -or $value -is [System.Collections.IDictionary])
}

function Get-PersistedDecision($raw) {
  if (-not (Test-IsJsonObject $raw)) { return $null }
  $stance = ''
  if ($raw.PSObject.Properties['stance'] -and $raw.stance) { $stance = [string]$raw.stance }
  $validStance = (Get-AllowedDecisionStances) -contains $stance
  if (-not $validStance) { $stance = '' }

  $decisionText = ''
  if ((Test-HasJsonProperty $raw 'decision') -and $raw.decision -and -not (Test-IsJsonObject $raw.decision)) {
    $decisionText = ([string]$raw.decision).Trim()
  }
  if (-not $decisionText -and (Test-HasJsonProperty $raw 'decisionText') -and $raw.decisionText) {
    $decisionText = ([string]$raw.decisionText).Trim()
  }
  if (-not $validStance -and -not $decisionText) { return $null }

  $asOf = ''
  if ($raw.PSObject.Properties['asOf'] -and $null -ne $raw.asOf) { $asOf = [string]$raw.asOf }
  $reason = ''
  if ($raw.PSObject.Properties['reason'] -and $null -ne $raw.reason) { $reason = [string]$raw.reason }
  $status = $null
  if ((Test-HasJsonProperty $raw 'status') -and $raw.status) {
    $status = [string]$raw.status
  }

  $researchIds = @()
  $supportingCount = $null
  $counterCount = $null
  $thesisStatus = $null
  $basedOnRaw = $null
  if ($raw.PSObject.Properties['basedOn']) { $basedOnRaw = $raw.basedOn }
  if (Test-IsJsonObject $basedOnRaw) {
    if ($basedOnRaw.PSObject.Properties['researchIds']) {
      $researchIds = @(Get-AsArray $basedOnRaw.researchIds)
    }
    if ($basedOnRaw.PSObject.Properties['supportingCount'] -and $null -ne $basedOnRaw.supportingCount -and $basedOnRaw.supportingCount -ne '') {
      try { $supportingCount = [int]$basedOnRaw.supportingCount } catch { $supportingCount = $null }
    }
    if ($basedOnRaw.PSObject.Properties['counterCount'] -and $null -ne $basedOnRaw.counterCount -and $basedOnRaw.counterCount -ne '') {
      try { $counterCount = [int]$basedOnRaw.counterCount } catch { $counterCount = $null }
    }
    if ($basedOnRaw.PSObject.Properties['thesisStatus'] -and $basedOnRaw.thesisStatus) {
      $thesisStatus = [string]$basedOnRaw.thesisStatus
    }
  }

  return [PSCustomObject]@{
    stance = $stance
    decisionText = $decisionText
    asOf = $asOf
    reason = $reason
    status = $status
    basedOn = [PSCustomObject]@{
      researchIds = $researchIds
      supportingCount = $supportingCount
      counterCount = $counterCount
      thesisStatus = $thesisStatus
    }
  }
}

function ConvertTo-DecisionJson($raw) {
  $decision = Get-PersistedDecision $raw
  if ($null -eq $decision) { return 'null' }
  $basedOn = $decision.basedOn
  $parts = New-Object System.Collections.Generic.List[string]
  if ($decision.stance) {
    [void]$parts.Add('"stance":' + (Get-JsonString $decision.stance))
  }
  if ($decision.decisionText) {
    [void]$parts.Add('"decision":' + (Get-JsonString $decision.decisionText))
  }
  [void]$parts.Add('"asOf":' + (Get-JsonString $decision.asOf))
  [void]$parts.Add('"reason":' + (Get-JsonString $decision.reason))
  if ($decision.status) {
    [void]$parts.Add('"status":' + (Get-JsonString $decision.status))
  }
  [void]$parts.Add('"basedOn":{"researchIds":' + (ConvertTo-JsonArrayText (Get-AsArray $basedOn.researchIds)) +
    ',"supportingCount":' + (Get-JsonNullOrNumber $basedOn.supportingCount) +
    ',"counterCount":' + (Get-JsonNullOrNumber $basedOn.counterCount) +
    ',"thesisStatus":' + (Get-JsonNullOrString $basedOn.thesisStatus) + '}')
  return '{' + ($parts -join ',') + '}'
}

function ConvertTo-DecisionHistoryJson($raw) {
  $list = Get-AsArray $raw
  if ($list.Count -eq 0) { return '[]' }
  $parts = foreach ($item in $list) {
    $json = ConvertTo-DecisionJson $item
    if ($json -ne 'null') { $json }
  }
  $kept = @($parts)
  if ($kept.Count -eq 0) { return '[]' }
  return '[' + ($kept -join ',') + ']'
}

function ConvertTo-PositionPlaybookJson($raw) {
  if (-not (Test-IsJsonObject $raw)) { return 'null' }
  $target = $null
  $initial = $null
  $add = $null
  if ($raw.PSObject.Properties['targetPosition'] -and $null -ne $raw.targetPosition -and $raw.targetPosition -ne '') {
    $target = $raw.targetPosition
  }
  if ($raw.PSObject.Properties['initialPosition'] -and $null -ne $raw.initialPosition -and $raw.initialPosition -ne '') {
    $initial = $raw.initialPosition
  }
  if ($raw.PSObject.Properties['addPosition'] -and $null -ne $raw.addPosition -and $raw.addPosition -ne '') {
    $add = $raw.addPosition
  }
  $entryTriggers = @()
  $addConditions = @()
  $exitConditions = @()
  if ($raw.PSObject.Properties['entryTriggers']) { $entryTriggers = @(Get-AsArray $raw.entryTriggers) }
  if ($raw.PSObject.Properties['addConditions']) { $addConditions = @(Get-AsArray $raw.addConditions) }
  if ($raw.PSObject.Properties['exitConditions']) { $exitConditions = @(Get-AsArray $raw.exitConditions) }
  $monitoringRaw = $null
  if (Test-HasJsonProperty $raw 'monitoringItems') { $monitoringRaw = $raw.monitoringItems }
  return ('{"targetPosition":' + (Get-JsonNullOrString $target) +
    ',"initialPosition":' + (Get-JsonNullOrString $initial) +
    ',"addPosition":' + (Get-JsonNullOrString $add) +
    ',"entryTriggers":' + (ConvertTo-JsonArrayText $entryTriggers) +
    ',"addConditions":' + (ConvertTo-JsonArrayText $addConditions) +
    ',"exitConditions":' + (ConvertTo-JsonArrayText $exitConditions) +
    ',"monitoringItems":' + (ConvertTo-MonitoringItemsJson $monitoringRaw) + '}')
}

function New-EmptyPositionPlaybook {
  return [PSCustomObject]@{
    targetPosition = $null
    initialPosition = $null
    addPosition = $null
    entryTriggers = @()
    addConditions = @()
    exitConditions = @()
    monitoringItems = @()
  }
}

function Get-PlaybookTextOrNull($value) {
  if ($null -eq $value -or $value -eq '') { return $null }
  $text = ([string]$value).Trim()
  if ([string]::IsNullOrWhiteSpace($text)) { return $null }
  return $text
}

function Get-PlaybookStringList($raw) {
  $result = @()
  foreach ($item in (Get-AsArray $raw)) {
    if ($null -eq $item -or $item -eq '') { continue }
    $text = ([string]$item).Trim()
    if (-not [string]::IsNullOrWhiteSpace($text)) {
      $result += $text
    }
  }
  return $result
}

function Test-HasJsonProperty($obj, $name) {
  if ($null -eq $obj) { return $false }
  if ($obj -is [System.Collections.IDictionary]) {
    return $obj.Contains($name)
  }
  return [bool]$obj.PSObject.Properties[$name]
}

function Get-ExistingPlaybookText($base, $name) {
  if (-not (Test-HasJsonProperty $base $name)) { return $null }
  return $base.$name
}

function Get-ExistingPlaybookList($base, $name) {
  if (-not (Test-HasJsonProperty $base $name)) { return @() }
  return @(Get-AsArray $base.$name)
}

function Merge-PlaybookTextField($base, $incoming, $name) {
  if (-not (Test-HasJsonProperty $incoming $name)) {
    return Get-ExistingPlaybookText $base $name
  }
  return Get-PlaybookTextOrNull $incoming.$name
}

function Merge-PlaybookListField($base, $incoming, $name) {
  if (-not (Test-HasJsonProperty $incoming $name)) {
    return @(Get-ExistingPlaybookList $base $name)
  }
  $raw = $incoming.$name
  if ($null -eq $raw) { return @() }
  return @(Get-PlaybookStringList $raw)
}

function Normalize-MonitoringItem($item) {
  if ($null -eq $item -or $item -eq '') { return $null }
  if (Test-IsJsonObject $item) {
    $text = Get-PlaybookTextOrNull $item.text
    if ($null -eq $text) { return $null }
    $researchId = $null
    if (Test-HasJsonProperty $item 'researchId') {
      $researchId = Get-PlaybookTextOrNull $item.researchId
    }
    return [PSCustomObject]@{
      text = $text
      researchId = $researchId
    }
  }
  return Get-PlaybookTextOrNull $item
}

function Get-MonitoringItemList($raw) {
  $items = New-Object System.Collections.Generic.List[object]
  if ($null -eq $raw) { return ,$items }
  if ($raw -is [string]) {
    [void]$items.Add($raw)
    return ,$items
  }
  # A 1-element JSON array is often unwrapped to a single object. If it has
  # `text`, it is one monitoring item — do not enumerate PSObject properties.
  if (Test-HasJsonProperty $raw 'text') {
    [void]$items.Add($raw)
    return ,$items
  }
  if ($raw -is [System.Collections.IDictionary]) {
    [void]$items.Add($raw)
    return ,$items
  }
  if ($raw -is [System.Collections.IEnumerable]) {
    $tmp = New-Object System.Collections.Generic.List[object]
    $allChars = $true
    foreach ($item in $raw) {
      if ($null -eq $item) { continue }
      if ($item -isnot [char]) { $allChars = $false }
      [void]$tmp.Add($item)
    }
    if ($allChars -and $tmp.Count -gt 0) {
      [void]$items.Add([string]$raw)
      return ,$items
    }
    foreach ($item in $tmp) { [void]$items.Add($item) }
    return ,$items
  }
  [void]$items.Add($raw)
  return ,$items
}

function Get-NormalizedMonitoringItems($raw) {
  $result = New-Object System.Collections.Generic.List[object]
  foreach ($item in (Get-MonitoringItemList $raw)) {
    $norm = Normalize-MonitoringItem $item
    if ($null -ne $norm) { [void]$result.Add($norm) }
  }
  return ,$result
}

function ConvertTo-MonitoringItemsJson($items) {
  $kept = New-Object System.Collections.Generic.List[string]
  foreach ($item in (Get-MonitoringItemList (Get-NormalizedMonitoringItems $items))) {
    if (Test-IsJsonObject $item) {
      [void]$kept.Add(('{"text":' + (Get-JsonString $item.text) + ',"researchId":' + (Get-JsonNullOrString $item.researchId) + '}'))
    } else {
      [void]$kept.Add((Get-JsonString $item))
    }
  }
  if ($kept.Count -eq 0) { return '[]' }
  return '[' + ($kept -join ',') + ']'
}

function Merge-PlaybookMonitoringItemsField($base, $incoming) {
  if (-not (Test-HasJsonProperty $incoming 'monitoringItems')) {
    $existing = $null
    if (Test-HasJsonProperty $base 'monitoringItems') { $existing = $base.monitoringItems }
    return Get-NormalizedMonitoringItems $existing
  }
  $raw = $incoming.monitoringItems
  if ($null -eq $raw) { return Get-NormalizedMonitoringItems @() }
  return Get-NormalizedMonitoringItems $raw
}

function Merge-PositionPlaybookFromEditor($existing, $incoming) {
  if (-not (Test-IsJsonObject $incoming)) { return $null }
  $base = if (Test-IsJsonObject $existing) { $existing } else { New-EmptyPositionPlaybook }

  return [PSCustomObject]@{
    targetPosition = Merge-PlaybookTextField $base $incoming 'targetPosition'
    initialPosition = Merge-PlaybookTextField $base $incoming 'initialPosition'
    addPosition = Merge-PlaybookTextField $base $incoming 'addPosition'
    entryTriggers = Merge-PlaybookListField $base $incoming 'entryTriggers'
    addConditions = Merge-PlaybookListField $base $incoming 'addConditions'
    exitConditions = Merge-PlaybookListField $base $incoming 'exitConditions'
    monitoringItems = Merge-PlaybookMonitoringItemsField $base $incoming
  }
}

function Test-EvidenceDuplicate($items, $text, $researchId) {
  foreach ($item in (Get-AsArray $items)) {
    if (([string]$item.text) -eq $text -and ([string]$item.researchId) -eq $researchId) {
      return $true
    }
  }
  return $false
}

function New-EmptyValuationProfile {
  return [PSCustomObject]@{
    companyType = $null
    primaryMethod = $null
    secondaryMethod = $null
    crossCheckMethod = $null
    userConfirmed = $false
  }
}

function Get-ValuationRecommendation($companyType) {
  switch ($companyType) {
    'Growth' {
      return [PSCustomObject]@{
        primaryMethod = 'Forward PE'
        secondaryMethod = 'Historical PE'
        crossCheckMethod = 'DCF'
      }
    }
    'Financial / Bank' {
      return [PSCustomObject]@{
        primaryMethod = 'PB / ROE'
        secondaryMethod = 'Historical PE'
        crossCheckMethod = 'Dividend Discount'
      }
    }
    'Mature / Value' {
      return [PSCustomObject]@{
        primaryMethod = 'Historical PE'
        secondaryMethod = 'Forward PE'
        crossCheckMethod = 'DCF'
      }
    }
    'Asset-heavy' {
      return [PSCustomObject]@{
        primaryMethod = 'NAV'
        secondaryMethod = 'PB / ROE'
        crossCheckMethod = 'DCF'
      }
    }
    default { return $null }
  }
}

function Ensure-ValuationProfile($caseObj) {
  if (-not $caseObj.valuationProfile) {
    $caseObj | Add-Member -NotePropertyName valuationProfile -NotePropertyValue (New-EmptyValuationProfile) -Force
  }
  return $caseObj.valuationProfile
}

function Get-MethodInputFields {
  return [ordered]@{
    'Forward PE' = @('forwardEPS', 'reasonablePE')
    'Historical PE' = @('referenceEPS', 'historicalPEBear', 'historicalPEBase', 'historicalPEBull')
    'PB / ROE' = @('BVPS', 'ROE', 'reasonablePB')
    'DCF' = @('freeCashFlow', 'growthRate', 'discountRate', 'terminalGrowthRate')
    'EV/EBITDA' = @('EBITDA', 'reasonableEVEBITDA', 'netDebt', 'sharesOutstanding')
    'EV/Sales' = @('revenue', 'reasonableEVSales', 'netDebt', 'sharesOutstanding')
    'Dividend Discount' = @('DPS', 'dividendGrowthRate', 'requiredReturn')
    'NAV' = @('assetValue', 'liabilities', 'sharesOutstanding')
  }
}

function Get-MethodInputObject($methodInputs, $method) {
  if (-not $methodInputs) { return $null }
  $prop = $methodInputs.PSObject.Properties[$method]
  if ($prop) { return $prop.Value }
  return $null
}

function ConvertTo-MethodInputLeafJson($raw) {
  $value = $null
  $sourceType = $null
  $researchId = $null
  $period = $null
  $asOf = $null

  if ($null -ne $raw -and $raw -ne '') {
    $isObject = $raw -is [System.Management.Automation.PSObject] -or $raw -is [System.Collections.IDictionary]
    if ($isObject) {
      if ($raw.PSObject.Properties['value']) { $value = $raw.value }
      if ($raw.PSObject.Properties['sourceType'] -and $raw.sourceType) { $sourceType = [string]$raw.sourceType }
      if ($raw.PSObject.Properties['researchId'] -and $raw.researchId) { $researchId = [string]$raw.researchId }
      if ($raw.PSObject.Properties['period'] -and $raw.period) { $period = [string]$raw.period }
      if ($raw.PSObject.Properties['asOf'] -and $raw.asOf) { $asOf = [string]$raw.asOf }
    } else {
      try { $value = [double]$raw } catch { $value = $null }
    }
  }

  return ('{"value":' + (Get-JsonNullOrNumber $value) + ',"sourceType":' + (Get-JsonNullOrString $sourceType) + ',"researchId":' + (Get-JsonNullOrString $researchId) + ',"period":' + (Get-JsonNullOrString $period) + ',"asOf":' + (Get-JsonNullOrString $asOf) + '}')
}

function ConvertTo-MethodInputsJson($methodInputs) {
  $catalog = Get-MethodInputFields
  $methodParts = New-Object System.Collections.Generic.List[string]
  foreach ($method in $catalog.Keys) {
    $src = Get-MethodInputObject $methodInputs $method
    $fieldParts = foreach ($field in $catalog[$method]) {
      $raw = $null
      if ($src) {
        $fieldProp = $src.PSObject.Properties[$field]
        if ($fieldProp) { $raw = $fieldProp.Value }
      }
      '"' + $field + '":' + (ConvertTo-MethodInputLeafJson $raw)
    }
    [void]$methodParts.Add(('"' + $method + '":{' + ($fieldParts -join ',') + '}'))
  }
  return '{' + ($methodParts -join ',') + '}'
}

function Ensure-MethodInputs($valuation) {
  if (-not $valuation) {
    $valuation = [PSCustomObject]@{
      bear = $null; base = $null; bull = $null; marginOfSafety = $null; buyUnder = $null
      currentPrice = $null; currentDiscount = $null; methodInputs = $null
    }
  }
  if (-not $valuation.PSObject.Properties['methodInputs']) {
    $valuation | Add-Member -NotePropertyName methodInputs -NotePropertyValue $null
  }
  return $valuation
}

function Get-BuyUnder($base, $mos) {
  if ($null -eq $base -or $base -eq '' -or $null -eq $mos -or $mos -eq '') { return $null }
  try {
    return [double]$base * (1 - [double]$mos)
  } catch {
    return $null
  }
}

function New-EmptyMethodFairValue {
  return [PSCustomObject]@{
    bear = $null
    base = $null
    bull = $null
    asOf = $null
  }
}

function Get-MethodInputNumericValue($methodInputs, $method, $field) {
  $methodObj = Get-MethodInputObject $methodInputs $method
  if (-not $methodObj) { return $null }
  $prop = $methodObj.PSObject.Properties[$field]
  if (-not $prop) { return $null }
  $raw = $prop.Value
  if ($null -eq $raw -or $raw -eq '') { return $null }
  $value = $null
  if ($raw -is [System.Management.Automation.PSObject] -or $raw -is [System.Collections.IDictionary]) {
    if ($raw.PSObject.Properties['value']) { $value = $raw.value }
  } else {
    $value = $raw
  }
  if ($null -eq $value -or $value -eq '') { return $null }
  try {
    $n = [double]$value
    if ([double]::IsNaN($n) -or [double]::IsInfinity($n)) { return $null }
    return $n
  } catch {
    return $null
  }
}

function Get-ProductOrNull($left, $right) {
  if ($null -eq $left -or $null -eq $right) { return $null }
  try {
    $n = [double]$left * [double]$right
    if ([double]::IsNaN($n) -or [double]::IsInfinity($n)) { return $null }
    return $n
  } catch {
    return $null
  }
}

function New-MethodFairValue($bear, $base, $bull, $today) {
  $hasValue = $null -ne $bear -or $null -ne $base -or $null -ne $bull
  return [PSCustomObject]@{
    bear = $bear
    base = $base
    bull = $bull
    asOf = if ($hasValue) { $today } else { $null }
  }
}

function Get-ComputedMethodFairValues($methodInputs, $userConfirmed, $today) {
  if (-not $userConfirmed) {
    return [PSCustomObject]@{
      'Forward PE' = (New-EmptyMethodFairValue)
      'Historical PE' = (New-EmptyMethodFairValue)
      'PB / ROE' = (New-EmptyMethodFairValue)
    }
  }

  $fwdBase = Get-ProductOrNull `
    (Get-MethodInputNumericValue $methodInputs 'Forward PE' 'forwardEPS') `
    (Get-MethodInputNumericValue $methodInputs 'Forward PE' 'reasonablePE')
  $refEps = Get-MethodInputNumericValue $methodInputs 'Historical PE' 'referenceEPS'
  $pbBase = Get-ProductOrNull `
    (Get-MethodInputNumericValue $methodInputs 'PB / ROE' 'BVPS') `
    (Get-MethodInputNumericValue $methodInputs 'PB / ROE' 'reasonablePB')

  return [PSCustomObject]@{
    'Forward PE' = (New-MethodFairValue $null $fwdBase $null $today)
    'Historical PE' = (New-MethodFairValue `
      (Get-ProductOrNull $refEps (Get-MethodInputNumericValue $methodInputs 'Historical PE' 'historicalPEBear')) `
      (Get-ProductOrNull $refEps (Get-MethodInputNumericValue $methodInputs 'Historical PE' 'historicalPEBase')) `
      (Get-ProductOrNull $refEps (Get-MethodInputNumericValue $methodInputs 'Historical PE' 'historicalPEBull')) `
      $today)
    'PB / ROE' = (New-MethodFairValue $null $pbBase $null $today)
  }
}

function ConvertTo-MethodFairValuesJson($methodFairValues) {
  $methods = @('Forward PE', 'Historical PE', 'PB / ROE')
  $parts = foreach ($method in $methods) {
    $src = $null
    if ($methodFairValues) {
      $prop = $methodFairValues.PSObject.Properties[$method]
      if ($prop) { $src = $prop.Value }
    }
    $bear = $null
    $base = $null
    $bull = $null
    $asOf = $null
    if ($src) {
      if ($src.PSObject.Properties['bear']) { $bear = $src.bear }
      if ($src.PSObject.Properties['base']) { $base = $src.base }
      if ($src.PSObject.Properties['bull']) { $bull = $src.bull }
      if ($src.PSObject.Properties['asOf'] -and $src.asOf) { $asOf = [string]$src.asOf }
    }
    ('"' + $method + '":{"bear":' + (Get-JsonNullOrNumber $bear) + ',"base":' + (Get-JsonNullOrNumber $base) + ',"bull":' + (Get-JsonNullOrNumber $bull) + ',"asOf":' + (Get-JsonNullOrString $asOf) + '}')
  }
  return '{' + ($parts -join ',') + '}'
}

function Set-CaseMethodFairValues($caseObj, $today) {
  if (-not $caseObj.valuation) { return }
  $confirmed = $false
  if ($caseObj.valuationProfile -and $caseObj.valuationProfile.userConfirmed) {
    $confirmed = [bool]$caseObj.valuationProfile.userConfirmed
  }
  $computed = Get-ComputedMethodFairValues $caseObj.valuation.methodInputs $confirmed $today
  if ($caseObj.valuation.PSObject.Properties['methodFairValues']) {
    $caseObj.valuation.methodFairValues = $computed
  } else {
    $caseObj.valuation | Add-Member -NotePropertyName methodFairValues -NotePropertyValue $computed -Force
  }
  Set-CaseLevelValuation $caseObj
}

function Get-FiniteNumber($raw) {
  if ($null -eq $raw -or $raw -eq '') { return $null }
  try {
    $n = [double]$raw
    if ([double]::IsNaN($n) -or [double]::IsInfinity($n)) { return $null }
    return $n
  } catch {
    return $null
  }
}

function Set-CaseLevelValuation($caseObj) {
  if (-not $caseObj.valuation) { return }
  $confirmed = $false
  $primary = $null
  if ($caseObj.valuationProfile) {
    if ($caseObj.valuationProfile.userConfirmed) { $confirmed = [bool]$caseObj.valuationProfile.userConfirmed }
    if ($caseObj.valuationProfile.primaryMethod) { $primary = [string]$caseObj.valuationProfile.primaryMethod }
  }
  $bear = $null
  $base = $null
  $bull = $null
  if ($confirmed -and $primary) {
    $fv = Get-MethodInputObject $caseObj.valuation.methodFairValues $primary
    if ($fv) {
      if ($fv.PSObject.Properties['bear']) { $bear = Get-FiniteNumber $fv.bear }
      if ($fv.PSObject.Properties['base']) { $base = Get-FiniteNumber $fv.base }
      if ($fv.PSObject.Properties['bull']) { $bull = Get-FiniteNumber $fv.bull }
    }
  }
  $caseObj.valuation.bear = $bear
  $caseObj.valuation.base = $base
  $caseObj.valuation.bull = $bull
  $caseObj.valuation.buyUnder = Get-BuyUnder $base $caseObj.valuation.marginOfSafety
}

function Get-CaseThesisId($caseObj) {
  if (-not (Test-HasJsonProperty $caseObj 'thesisId')) { return $null }
  $raw = $caseObj.thesisId
  if ($null -eq $raw -or $raw -eq '') { return $null }
  if (Test-IsJsonObject $raw) { return $null }
  if ($raw -is [System.Collections.IEnumerable] -and $raw -isnot [string]) { return $null }
  $text = ([string]$raw).Trim()
  if ([string]::IsNullOrWhiteSpace($text)) { return $null }
  return $text
}

function Resolve-CaseThesisId($rootPath, $caseObj) {
  if (Test-HasJsonProperty $caseObj 'thesisId') {
    $raw = $caseObj.thesisId
    if ($null -ne $raw) {
      if (Test-IsJsonObject $raw) {
        return @{ ok = $false; value = $null; message = 'thesisId must be a string or null' }
      }
      if ($raw -is [System.Collections.IEnumerable] -and $raw -isnot [string]) {
        return @{ ok = $false; value = $null; message = 'thesisId must be a string or null' }
      }
    }
  }
  $thesisId = Get-CaseThesisId $caseObj
  if ($null -eq $thesisId) {
    return @{ ok = $true; value = $null; message = $null }
  }
  if ($thesisId -match '[\\/]' -or $thesisId -eq '.' -or $thesisId -eq '..') {
    return @{ ok = $false; value = $null; message = 'thesisId is invalid' }
  }
  $path = Join-Path $rootPath ('data\theses\' + $thesisId + '.json')
  if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
    return @{ ok = $false; value = $null; message = 'thesisId does not match an existing Thesis' }
  }
  return @{ ok = $true; value = $thesisId; message = $null }
}

function Get-ThesesDir($rootPath) {
  return (Join-Path $rootPath 'data\theses')
}

function Get-ThesisFilePath($rootPath, $thesisId) {
  return (Join-Path (Get-ThesesDir $rootPath) ($thesisId + '.json'))
}

function Test-ValidThesisId($thesisId) {
  if ([string]::IsNullOrWhiteSpace($thesisId)) { return $false }
  if ($thesisId -match '[\\/]' -or $thesisId -eq '.' -or $thesisId -eq '..') { return $false }
  if ($thesisId -eq 'schema') { return $false }
  return [bool]($thesisId -match '^[A-Za-z0-9][A-Za-z0-9_-]*$')
}

function Read-ThesisFile($rootPath, $thesisId) {
  if (-not (Test-ValidThesisId $thesisId)) { return $null }
  $path = Get-ThesisFilePath $rootPath $thesisId
  if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { return $null }
  return Read-Utf8Json $path
}

function ConvertTo-ThesisJson($thesisObj) {
  $parts = @(
    '"thesisId":' + (Get-JsonString $thesisObj.thesisId)
    '"type":' + (Get-JsonString $thesisObj.type)
    '"title":' + (Get-JsonString $thesisObj.title)
    '"subject":' + (Get-JsonString $thesisObj.subject)
    '"thesis":' + (Get-JsonString $thesisObj.thesis)
    '"rationale":' + (Get-JsonString $thesisObj.rationale)
    '"supportingEvidence":' + (ConvertTo-JsonArrayText @(Get-AsArray $thesisObj.supportingEvidence))
    '"contradictingEvidence":' + (ConvertTo-JsonArrayText @(Get-AsArray $thesisObj.contradictingEvidence))
    '"keyIndicators":' + (ConvertTo-JsonArrayText @(Get-AsArray $thesisObj.keyIndicators))
    '"invalidationConditions":' + (ConvertTo-JsonArrayText @(Get-AsArray $thesisObj.invalidationConditions))
    '"status":' + (Get-JsonString $thesisObj.status)
    '"confidence":' + (Get-JsonString $thesisObj.confidence)
    '"linkedResearch":' + (ConvertTo-JsonArrayText @(Get-AsArray $thesisObj.linkedResearch))
    '"linkedDecision":' + (Get-JsonNullOrString $thesisObj.linkedDecision)
    '"updatedAt":' + (Get-JsonString $thesisObj.updatedAt)
  )
  return '{' + ($parts -join ',') + '}'
}

function Write-ThesisFile($rootPath, $thesisObj) {
  $thesisId = [string]$thesisObj.thesisId
  $path = Get-ThesisFilePath $rootPath $thesisId
  Write-Utf8Text $path (ConvertTo-ThesisJson $thesisObj)
}

function Get-ThesisList($rootPath) {
  $dir = Get-ThesesDir $rootPath
  $items = New-Object System.Collections.Generic.List[object]
  if (-not (Test-Path -LiteralPath $dir)) { return @() }
  $files = @(Get-ChildItem -LiteralPath $dir -Filter '*.json' | Where-Object { $_.BaseName -ne 'schema' })
  foreach ($file in $files) {
    try {
      $obj = Read-Utf8Json $file.FullName
      if ($null -eq $obj) { continue }
      if (-not (Test-HasJsonProperty $obj 'thesisId') -and -not $file.BaseName) { continue }
      $id = if ($obj.PSObject.Properties['thesisId'] -and $obj.thesisId) { [string]$obj.thesisId } else { $file.BaseName }
      $linked = @()
      foreach ($ref in @(Get-AsArray $obj.linkedResearch)) {
        if ($ref -and $ref.researchId) {
          $linked += [PSCustomObject]@{ researchId = [string]$ref.researchId }
        }
      }
      [void]$items.Add([PSCustomObject]@{
        thesisId = $id
        title = [string]$obj.title
        thesis = [string]$obj.thesis
        status = [string]$obj.status
        linkedResearch = $linked
        linkedDecision = $(if ($null -eq $obj.linkedDecision -or $obj.linkedDecision -eq '') { $null } else { [string]$obj.linkedDecision })
      })
    } catch {
      continue
    }
  }
  return @($items.ToArray())
}

function Get-CardThesisId($cardObj) {
  if (-not (Test-HasJsonProperty $cardObj 'thesisId')) { return $null }
  $raw = $cardObj.thesisId
  if ($null -eq $raw -or $raw -eq '') { return $null }
  $text = ([string]$raw).Trim()
  if ([string]::IsNullOrWhiteSpace($text)) { return $null }
  return $text
}

function Add-ThesisLinkedResearch($rootPath, $thesisId, $researchId) {
  $thesis = Read-ThesisFile $rootPath $thesisId
  if (-not $thesis) { return $false }
  $statusBefore = [string]$thesis.status
  $refs = @(Get-AsArray $thesis.linkedResearch)
  $exists = $false
  foreach ($ref in $refs) {
    if ($ref -and [string]$ref.researchId -eq $researchId) { $exists = $true; break }
  }
  if ($exists) { return $true }
  $refs = @($refs + @([PSCustomObject]@{ researchId = $researchId }))
  $thesis | Add-Member -NotePropertyName linkedResearch -NotePropertyValue $refs -Force
  $thesis | Add-Member -NotePropertyName status -NotePropertyValue $statusBefore -Force
  Write-ThesisFile $rootPath $thesis
  $after = Read-ThesisFile $rootPath $thesisId
  return ([string]$after.status -eq $statusBefore)
}

function Set-CardThesisId($rootPath, $researchId, $thesisId) {
  $cardPath = Join-Path $rootPath ("research\" + $researchId + "\card.json")
  if (-not (Test-Path -LiteralPath $cardPath -PathType Leaf)) { return $false }
  $card = Read-Utf8Json $cardPath
  $questions = @(Get-AsArray $card.questions)
  $card | Add-Member -NotePropertyName thesisId -NotePropertyValue $thesisId -Force
  Write-ResearchCardJson $cardPath $card $questions
  return $true
}

function New-ThesisRecord($thesisId, $title, $thesisText, $researchId) {
  $today = Get-Date -Format 'yyyy-MM-dd'
  $linked = @()
  if ($researchId) {
    $linked = @([PSCustomObject]@{ researchId = $researchId })
  }
  return [PSCustomObject]@{
    thesisId = $thesisId
    type = 'industry'
    title = $title
    subject = $title
    thesis = $thesisText
    rationale = ''
    supportingEvidence = @()
    contradictingEvidence = @()
    keyIndicators = @('To be filled during Thesis Review')
    invalidationConditions = @('To be filled during Thesis Review')
    status = 'under_review'
    confidence = 'medium'
    linkedResearch = $linked
    linkedDecision = $null
    updatedAt = $today
  }
}

function ConvertTo-InvestmentCaseJson($caseObj) {
  $company = $caseObj.company
  if (-not $company) { $company = [PSCustomObject]@{ name = ''; ticker = ''; exchange = $null; currency = $null } }
  $origin = $caseObj.origin
  if (-not $origin) { $origin = [PSCustomObject]@{ source = 'Manual'; createdAt = ''; updatedAt = '' } }
  $thesis = $caseObj.thesis
  if (-not $thesis) {
    $thesis = [PSCustomObject]@{
      thesis = ''; growthDrivers = @(); competitiveAdvantage = ''; earningsTranslation = ''; duration = ''
      supportingEvidence = @(); counterEvidence = @(); toBeVerified = @(); killCriteria = @(); status = 'forming'
    }
  }
  $profile = $caseObj.valuationProfile
  if (-not $profile) {
    $profile = [PSCustomObject]@{
      companyType = $null; primaryMethod = $null; secondaryMethod = $null; crossCheckMethod = $null; userConfirmed = $false
    }
  }
  $val = $caseObj.valuation
  if (-not $val) {
    $val = [PSCustomObject]@{
      bear = $null; base = $null; bull = $null; marginOfSafety = $null; buyUnder = $null
      currentPrice = $null; currentDiscount = $null; methodInputs = $null
    }
  }
  $val = Ensure-MethodInputs $val
  $confirmed = $false
  if ($profile.userConfirmed) { $confirmed = [bool]$profile.userConfirmed }

  $parts = @(
    '"id":' + (Get-JsonString $caseObj.id)
    '"title":' + (Get-JsonString $caseObj.title)
    '"status":' + (Get-JsonString $caseObj.status)
    '"company":{"name":' + (Get-JsonString $company.name) + ',"ticker":' + (Get-JsonString $company.ticker) + ',"exchange":' + (Get-JsonNullOrString $company.exchange) + ',"currency":' + (Get-JsonNullOrString $company.currency) + '}'
    '"origin":{"source":' + (Get-JsonString $origin.source) + ',"createdAt":' + (Get-JsonString $origin.createdAt) + ',"updatedAt":' + (Get-JsonString $origin.updatedAt) + '}'
    '"researchIds":' + (ConvertTo-JsonArrayText (Get-AsArray $caseObj.researchIds))
    '"thesisId":' + (Get-JsonNullOrString (Get-CaseThesisId $caseObj))
    '"thesis":{"thesis":' + (Get-JsonString $thesis.thesis) + ',"growthDrivers":' + (ConvertTo-JsonArrayText (Get-AsArray $thesis.growthDrivers)) + ',"competitiveAdvantage":' + (Get-JsonString $thesis.competitiveAdvantage) + ',"earningsTranslation":' + (Get-JsonString $thesis.earningsTranslation) + ',"duration":' + (Get-JsonString $thesis.duration) + ',"supportingEvidence":' + (ConvertTo-EvidenceJson $thesis.supportingEvidence) + ',"counterEvidence":' + (ConvertTo-EvidenceJson $thesis.counterEvidence) + ',"toBeVerified":' + (ConvertTo-EvidenceJson $thesis.toBeVerified) + ',"killCriteria":' + (ConvertTo-JsonArrayText (Get-AsArray $thesis.killCriteria)) + ',"status":' + (Get-JsonString $thesis.status) + '}'
    '"valuationProfile":{"companyType":' + (Get-JsonNullOrString $profile.companyType) + ',"primaryMethod":' + (Get-JsonNullOrString $profile.primaryMethod) + ',"secondaryMethod":' + (Get-JsonNullOrString $profile.secondaryMethod) + ',"crossCheckMethod":' + (Get-JsonNullOrString $profile.crossCheckMethod) + ',"userConfirmed":' + $(if ($confirmed) { 'true' } else { 'false' }) + '}'
    '"valuation":{"bear":' + (Get-JsonNullOrNumber $val.bear) + ',"base":' + (Get-JsonNullOrNumber $val.base) + ',"bull":' + (Get-JsonNullOrNumber $val.bull) + ',"marginOfSafety":' + (Get-JsonNullOrNumber $val.marginOfSafety) + ',"buyUnder":' + (Get-JsonNullOrNumber $val.buyUnder) + ',"currentPrice":null,"currentDiscount":null,"methodInputs":' + (ConvertTo-MethodInputsJson $val.methodInputs) + ',"methodFairValues":' + (ConvertTo-MethodFairValuesJson $val.methodFairValues) + '}'
    '"decision":' + (ConvertTo-DecisionJson $caseObj.decision)
    '"decisionHistory":' + (ConvertTo-DecisionHistoryJson $caseObj.decisionHistory)
    '"positionPlaybook":' + (ConvertTo-PositionPlaybookJson $caseObj.positionPlaybook)
    '"monitoring":null'
  )
  return '{' + ($parts -join ',') + '}'
}

function Read-InvestmentCases($path) {
  if (-not (Test-Path $path)) {
    return [PSCustomObject]@{
      schemaVersion = '1.0'
      updated = (Get-Date -Format 'yyyy-MM-dd')
      cases = @()
    }
  }
  $store = Read-Utf8Json $path
  if (-not $store) {
    return [PSCustomObject]@{
      schemaVersion = '1.0'
      updated = (Get-Date -Format 'yyyy-MM-dd')
      cases = @()
    }
  }
  $store.cases = @(Get-AsArray $store.cases)
  return $store
}

function Write-InvestmentCasesFile($path, $store) {
  $caseJsons = foreach ($caseObj in (Get-AsArray $store.cases)) {
    ConvertTo-InvestmentCaseJson $caseObj
  }
  $list = @($caseJsons)
  $casesJson = if ($list.Count -eq 0) { '[]' } else { '[' + ($list -join ',') + ']' }
  $json = '{"schemaVersion":' + (Get-JsonString $store.schemaVersion) + ',"updated":' + (Get-JsonString $store.updated) + ',"cases":' + $casesJson + '}'
  Write-Utf8Text $path $json
}

function Get-RequiredTriggerString($obj, $name) {
  if (-not (Test-HasJsonProperty $obj $name)) { return $null }
  $raw = $obj.$name
  if ($null -eq $raw) { return $null }
  if (Test-IsJsonObject $raw) { return $null }
  if ($raw -is [System.Collections.IEnumerable] -and $raw -isnot [string]) { return $null }
  return Get-PlaybookTextOrNull $raw
}

function Read-ResearchQueue($rootPath) {
  $queuePath = Join-Path $rootPath 'data\research-queue.json'
  $queue = Get-Content $queuePath -Raw | ConvertFrom-Json
  if (-not $queue) {
    return [PSCustomObject]@{ items = @() }
  }
  if (-not (Test-HasJsonProperty $queue 'items')) {
    $queue | Add-Member -NotePropertyName items -NotePropertyValue @() -Force
  }
  return $queue
}

function Write-ResearchQueue($rootPath, $queue) {
  $queuePath = Join-Path $rootPath 'data\research-queue.json'
  $queue | ConvertTo-Json -Depth 10 | Set-Content $queuePath -Encoding UTF8
}

function Get-CandidateGateLedgerPath($rootPath) {
  return (Join-Path $rootPath 'data\candidate-gate.json')
}

function Get-CandidateHandoffPath($rootPath) {
  return (Join-Path $rootPath 'data\research-candidates-handoff.json')
}

function Read-CandidateGateLedger($rootPath) {
  $path = Get-CandidateGateLedgerPath $rootPath
  if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
    return [PSCustomObject]@{ schemaVersion = '1.0'; dispositions = @() }
  }
  $ledger = Read-Utf8Json $path
  if (-not $ledger) {
    return [PSCustomObject]@{ schemaVersion = '1.0'; dispositions = @() }
  }
  if (-not (Test-HasJsonProperty $ledger 'dispositions')) {
    $ledger | Add-Member -NotePropertyName dispositions -NotePropertyValue @() -Force
  }
  if (-not (Test-HasJsonProperty $ledger 'schemaVersion')) {
    $ledger | Add-Member -NotePropertyName schemaVersion -NotePropertyValue '1.0' -Force
  }
  return $ledger
}

function Write-CandidateGateLedger($rootPath, $ledger) {
  $path = Get-CandidateGateLedgerPath $rootPath
  $dir = Split-Path -Parent $path
  if (-not (Test-Path -LiteralPath $dir)) {
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
  }
  $payload = [PSCustomObject]@{
    schemaVersion = if ($ledger.schemaVersion) { [string]$ledger.schemaVersion } else { '1.0' }
    dispositions = @(Get-AsArray $ledger.dispositions)
  }
  Write-Utf8Text $path ($payload | ConvertTo-Json -Depth 10)
}

function Get-InvestorWatchPath($rootPath) {
  return (Join-Path $rootPath 'data\investor-watch.json')
}

function Get-PortfolioPath($rootPath) {
  return (Join-Path $rootPath 'data\portfolio.json')
}

function Read-Portfolio($rootPath) {
  $path = Get-PortfolioPath $rootPath
  if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
    return [PSCustomObject]@{ schemaVersion = '1.0'; updated = $null; items = @() }
  }
  $store = Read-Utf8Json $path
  if (-not $store) {
    return [PSCustomObject]@{ schemaVersion = '1.0'; updated = $null; items = @() }
  }
  if (-not (Test-HasJsonProperty $store 'items')) {
    $store | Add-Member -NotePropertyName items -NotePropertyValue @() -Force
  }
  if (-not (Test-HasJsonProperty $store 'schemaVersion')) {
    $store | Add-Member -NotePropertyName schemaVersion -NotePropertyValue '1.0' -Force
  }
  if (-not (Test-HasJsonProperty $store 'updated')) {
    $store | Add-Member -NotePropertyName updated -NotePropertyValue $null -Force
  }
  return $store
}

function Write-Portfolio($rootPath, $store) {
  $path = Get-PortfolioPath $rootPath
  $dir = Split-Path -Parent $path
  if (-not (Test-Path -LiteralPath $dir)) {
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
  }
  $payload = [PSCustomObject]@{
    schemaVersion = if ($store.schemaVersion) { [string]$store.schemaVersion } else { '1.0' }
    updated = (Get-Date -Format 'yyyy-MM-dd')
    items = @(Get-AsArray $store.items)
  }
  Write-Utf8Text $path ($payload | ConvertTo-Json -Depth 10)
}

function ConvertTo-OptionalNumber($raw) {
  if ($null -eq $raw) { return $null }
  $s = ([string]$raw).Trim()
  if (-not $s) { return $null }
  $out = 0.0
  if ([double]::TryParse($s, [System.Globalization.NumberStyles]::Float, [System.Globalization.CultureInfo]::InvariantCulture, [ref]$out)) {
    return $out
  }
  return $null
}

function Invoke-PortfolioAction($rootPath, $bodyText) {
  $req = $null
  try { $req = $bodyText | ConvertFrom-Json } catch { $req = $null }
  if (-not $req) {
    return [PSCustomObject]@{ ok = $false; statusCode = 400; error = 'invalid_json'; message = 'Invalid JSON payload' }
  }
  $action = if (Test-HasJsonProperty $req 'action') { ([string]$req.action).Trim().ToLowerInvariant() } else { '' }
  $store = Read-Portfolio $rootPath
  $items = [System.Collections.Generic.List[object]]::new()
  foreach ($row in @(Get-AsArray $store.items)) { if ($null -ne $row) { [void]$items.Add($row) } }

  if ($action -eq 'delete') {
    $id = if (Test-HasJsonProperty $req 'id') { ([string]$req.id).Trim() } else { '' }
    if (-not $id) {
      return [PSCustomObject]@{ ok = $false; statusCode = 400; error = 'missing_id'; message = 'id is required' }
    }
    $kept = @($items | Where-Object { ([string]$_.id) -ne $id })
    $store.items = $kept
    Write-Portfolio $rootPath $store
    return [PSCustomObject]@{ ok = $true; items = $kept }
  }

  if ($action -eq 'upsert' -or $action -eq 'add' -or $action -eq 'update') {
    $itemIn = if (Test-HasJsonProperty $req 'item') { $req.item } else { $req }
    $ticker = if (Test-HasJsonProperty $itemIn 'ticker') { ([string]$itemIn.ticker).Trim().ToUpperInvariant() } else { '' }
    $name = if (Test-HasJsonProperty $itemIn 'name') { ([string]$itemIn.name).Trim() } else { '' }
    if (-not $ticker -and -not $name) {
      return [PSCustomObject]@{ ok = $false; statusCode = 400; error = 'missing_identity'; message = 'ticker or name is required' }
    }
    $tierRaw = if (Test-HasJsonProperty $itemIn 'tier') { ([string]$itemIn.tier).Trim().ToLowerInvariant() } else { 'core' }
    $tier = if ($tierRaw -eq 'satellite') { 'satellite' } else { 'core' }
    $marketRaw = if (Test-HasJsonProperty $itemIn 'market') { ([string]$itemIn.market).Trim().ToLowerInvariant() } else { 'tw' }
    $market = if ($marketRaw -eq 'intl' -or $marketRaw -eq 'us') { 'intl' } else { 'tw' }
    $category = if (Test-HasJsonProperty $itemIn 'category') { ([string]$itemIn.category).Trim() } else { '' }
    $caseId = if (Test-HasJsonProperty $itemIn 'caseId') { ([string]$itemIn.caseId).Trim() } else { '' }
    $notes = if (Test-HasJsonProperty $itemIn 'notes') { ([string]$itemIn.notes).Trim() } else { '' }
    $shares = ConvertTo-OptionalNumber (if (Test-HasJsonProperty $itemIn 'shares') { $itemIn.shares } else { $null })
    $avgCost = ConvertTo-OptionalNumber (if (Test-HasJsonProperty $itemIn 'avgCost') { $itemIn.avgCost } else { $null })
    $currentPrice = ConvertTo-OptionalNumber (if (Test-HasJsonProperty $itemIn 'currentPrice') { $itemIn.currentPrice } else { $null })
    $targetWeightPct = ConvertTo-OptionalNumber (if (Test-HasJsonProperty $itemIn 'targetWeightPct') { $itemIn.targetWeightPct } else { $null })

    $now = Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK'
    $id = if (Test-HasJsonProperty $itemIn 'id') { ([string]$itemIn.id).Trim() } else { '' }
    $existingIdx = -1
    if ($id) {
      for ($i = 0; $i -lt $items.Count; $i++) {
        if (([string]$items[$i].id) -eq $id) { $existingIdx = $i; break }
      }
    }
    if (-not $id) {
      $id = 'pos-' + (Get-Date -Format 'yyyyMMddHHmmss') + '-' + ([guid]::NewGuid().ToString('N').Substring(0, 6))
    }
    $createdAt = if ($existingIdx -ge 0 -and (Test-HasJsonProperty $items[$existingIdx] 'createdAt')) {
      [string]$items[$existingIdx].createdAt
    } else { $now }

    $row = [PSCustomObject]@{
      id = $id
      ticker = $ticker
      name = $name
      market = $market
      tier = $tier
      category = $category
      shares = $shares
      avgCost = $avgCost
      currentPrice = $currentPrice
      targetWeightPct = $targetWeightPct
      caseId = if ($caseId) { $caseId } else { $null }
      notes = $notes
      createdAt = $createdAt
      updatedAt = $now
    }
    if ($existingIdx -ge 0) {
      $items[$existingIdx] = $row
    } else {
      [void]$items.Add($row)
    }
    $outItems = @($items.ToArray())
    $store.items = $outItems
    Write-Portfolio $rootPath $store
    return [PSCustomObject]@{ ok = $true; item = $row; items = $outItems }
  }

  return [PSCustomObject]@{ ok = $false; statusCode = 400; error = 'unsupported_action'; message = 'Unsupported action' }
}

function Read-InvestorWatch($rootPath) {
  $path = Get-InvestorWatchPath $rootPath
  if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
    return [PSCustomObject]@{ schemaVersion = '1.0'; items = @() }
  }
  $store = Read-Utf8Json $path
  if (-not $store) {
    return [PSCustomObject]@{ schemaVersion = '1.0'; items = @() }
  }
  if (-not (Test-HasJsonProperty $store 'items')) {
    $store | Add-Member -NotePropertyName items -NotePropertyValue @() -Force
  }
  if (-not (Test-HasJsonProperty $store 'schemaVersion')) {
    $store | Add-Member -NotePropertyName schemaVersion -NotePropertyValue '1.0' -Force
  }
  return $store
}

function Write-InvestorWatch($rootPath, $store) {
  $path = Get-InvestorWatchPath $rootPath
  $dir = Split-Path -Parent $path
  if (-not (Test-Path -LiteralPath $dir)) {
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
  }
  $payload = [PSCustomObject]@{
    schemaVersion = if ($store.schemaVersion) { [string]$store.schemaVersion } else { '1.0' }
    items = @(Get-AsArray $store.items)
  }
  Write-Utf8Text $path ($payload | ConvertTo-Json -Depth 10)
}

function ConvertTo-InvestorWatchTheme($rawText) {
  # Client usually sends watchTheme already shaped. Server only normalizes lightly
  # with Unicode code points (avoid encoding-fragile literals in this file).
  $text = ([string]$rawText).Trim()
  if (-not $text) { return '' }
  $period = [string][char]0x3002
  $qFull = [string][char]0xFF1F
  while ($text.EndsWith('.') -or $text.EndsWith('!') -or $text.EndsWith($period)) {
    $text = $text.Substring(0, $text.Length - 1).TrimEnd()
  }
  if (-not ($text.EndsWith('?') -or $text.EndsWith($qFull))) {
    $text = $text + $qFull
  }
  return $text
}

function New-InvestorWatchItem($rawText, $watchTheme, $eventRef, $source) {
  $raw = ([string]$rawText).Trim()
  $theme = ([string]$watchTheme).Trim()
  if (-not $theme) { $theme = ConvertTo-InvestorWatchTheme $raw }
  else { $theme = ConvertTo-InvestorWatchTheme $theme }
  $now = Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK'
  $id = 'watch-' + (Get-Date -Format 'yyyyMMddHHmmss') + '-' + ([guid]::NewGuid().ToString('N').Substring(0, 6))
  $dirMsg = 'Seek Evidence that can verify or challenge this observation; stay quiet until material new Evidence appears.'
  $verifyMsg = 'Awaiting Evidence. User observation is not FACT and not an investment conclusion.'
  $row = [PSCustomObject]@{
    id = $id
    rawObservation = $raw
    watchTheme = $theme
    attentionDirection = $dirMsg
    status = 'Pending'
    createdAt = $now
    updatedAt = $now
    verificationNote = $verifyMsg
    evidenceClass = 'UNKNOWN'
  }
  $eref = if ($null -ne $eventRef) { ([string]$eventRef).Trim() } else { '' }
  if ($eref) {
    $row | Add-Member -NotePropertyName eventRef -NotePropertyValue $eref -Force
  }
  $src = if ($null -ne $source) { ([string]$source).Trim() } else { '' }
  if ($src) {
    $row | Add-Member -NotePropertyName source -NotePropertyValue $src -Force
  }
  return $row
}

function Invoke-InvestorWatchAction($rootPath, $body) {
  $action = if ($body -and $body.action) { ([string]$body.action).Trim().ToLowerInvariant() } else { '' }
  $store = Read-InvestorWatch $rootPath
  $allowed = @('Pending', 'Watching', 'NewEvidence', 'Challenge', 'Supported', 'ThesisImpact', 'Closed')

  if ($action -eq 'add') {
    $text = if ($body -and $body.text) { ([string]$body.text).Trim() } else { '' }
    $theme = if ($body -and $body.watchTheme) { ([string]$body.watchTheme).Trim() } else { '' }
    $eventRef = if ($body -and $body.eventRef) { ([string]$body.eventRef).Trim() } else { '' }
    $source = if ($body -and $body.source) { ([string]$body.source).Trim() } else { '' }
    if (-not $text) {
      return @{ ok = $false; statusCode = 400; error = 'invalid_payload'; message = 'text is required' }
    }
    $item = New-InvestorWatchItem $text $theme $eventRef $source
    $store.items = @(Get-AsArray $store.items) + @($item)
    Write-InvestorWatch $rootPath $store
    return @{ ok = $true; statusCode = 200; item = $item; items = @(Get-AsArray $store.items) }
  }

  if ($action -eq 'updatestatus' -or $action -eq 'update_status') {
    $id = if ($body -and $body.id) { ([string]$body.id).Trim() } else { '' }
    $status = if ($body -and $body.status) { ([string]$body.status).Trim() } else { '' }
    if (-not $id -or -not $status) {
      return @{ ok = $false; statusCode = 400; error = 'invalid_payload'; message = 'id and status are required' }
    }
    if ($allowed -notcontains $status) {
      return @{ ok = $false; statusCode = 400; error = 'invalid_status'; message = 'Unsupported Investor Watch status' }
    }
    $found = $false
    $next = @()
    foreach ($row in @(Get-AsArray $store.items)) {
      if ([string]$row.id -eq $id) {
        $found = $true
        $row.status = $status
        $row | Add-Member -NotePropertyName updatedAt -NotePropertyValue (Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK') -Force
      }
      $next += $row
    }
    if (-not $found) {
      return @{ ok = $false; statusCode = 404; error = 'missing_watch'; message = 'Investor Watch item not found' }
    }
    $store.items = $next
    Write-InvestorWatch $rootPath $store
    return @{ ok = $true; statusCode = 200; items = @(Get-AsArray $store.items) }
  }

  if ($action -eq 'updateverification' -or $action -eq 'update_verification') {
    $id = if ($body -and $body.id) { ([string]$body.id).Trim() } else { '' }
    $note = if ($body -and $body.verificationNote) { ([string]$body.verificationNote).Trim() } else { '' }
    $status = if ($body -and $body.status) { ([string]$body.status).Trim() } else { '' }
    if (-not $id -or -not $note) {
      return @{ ok = $false; statusCode = 400; error = 'invalid_payload'; message = 'id and verificationNote are required' }
    }
    if ($status -and ($allowed -notcontains $status)) {
      return @{ ok = $false; statusCode = 400; error = 'invalid_status'; message = 'Unsupported Investor Watch status' }
    }
    $found = $false
    $next = @()
    foreach ($row in @(Get-AsArray $store.items)) {
      if ([string]$row.id -eq $id) {
        $found = $true
        $row | Add-Member -NotePropertyName verificationNote -NotePropertyValue $note -Force
        if ($status) { $row.status = $status }
        $row | Add-Member -NotePropertyName updatedAt -NotePropertyValue (Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK') -Force
      }
      $next += $row
    }
    if (-not $found) {
      return @{ ok = $false; statusCode = 404; error = 'missing_watch'; message = 'Investor Watch item not found' }
    }
    $store.items = $next
    Write-InvestorWatch $rootPath $store
    return @{ ok = $true; statusCode = 200; items = @(Get-AsArray $store.items) }
  }

  if ($action -eq 'close') {
    $id = if ($body -and $body.id) { ([string]$body.id).Trim() } else { '' }
    if (-not $id) {
      return @{ ok = $false; statusCode = 400; error = 'invalid_payload'; message = 'id is required' }
    }
    $found = $false
    $next = @()
    foreach ($row in @(Get-AsArray $store.items)) {
      if ([string]$row.id -eq $id) {
        $found = $true
        $row.status = 'Closed'
        $row | Add-Member -NotePropertyName updatedAt -NotePropertyValue (Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK') -Force
      }
      $next += $row
    }
    if (-not $found) {
      return @{ ok = $false; statusCode = 404; error = 'missing_watch'; message = 'Investor Watch item not found' }
    }
    $store.items = $next
    Write-InvestorWatch $rootPath $store
    return @{ ok = $true; statusCode = 200; items = @(Get-AsArray $store.items) }
  }

  return @{ ok = $false; statusCode = 400; error = 'invalid_action'; message = 'Unknown Investor Watch action' }
}

function Get-InvestmentCheckPath($rootPath) {
  return (Join-Path $rootPath 'data\investment-checks.json')
}

function Read-InvestmentCheck($rootPath) {
  $path = Get-InvestmentCheckPath $rootPath
  if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
    return [PSCustomObject]@{ schemaVersion = '1.0'; items = @() }
  }
  $store = Read-Utf8Json $path
  if (-not $store) {
    return [PSCustomObject]@{ schemaVersion = '1.0'; items = @() }
  }
  if (-not (Test-HasJsonProperty $store 'items')) {
    $store | Add-Member -NotePropertyName items -NotePropertyValue @() -Force
  }
  if (-not (Test-HasJsonProperty $store 'schemaVersion')) {
    $store | Add-Member -NotePropertyName schemaVersion -NotePropertyValue '1.0' -Force
  }
  return $store
}

function Write-InvestmentCheck($rootPath, $store) {
  $path = Get-InvestmentCheckPath $rootPath
  $dir = Split-Path -Parent $path
  if (-not (Test-Path -LiteralPath $dir)) {
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
  }
  $payload = [PSCustomObject]@{
    schemaVersion = if ($store.schemaVersion) { [string]$store.schemaVersion } else { '1.0' }
    items = @(Get-AsArray $store.items)
  }
  Write-Utf8Text $path ($payload | ConvertTo-Json -Depth 10)
}

function ConvertTo-InvestmentCheckQuestion($rawText) {
  $text = ([string]$rawText).Trim()
  if (-not $text) { return '' }
  $period = [string][char]0x3002
  $qFull = [string][char]0xFF1F
  while ($text.EndsWith('.') -or $text.EndsWith('!') -or $text.EndsWith($period)) {
    $text = $text.Substring(0, $text.Length - 1).TrimEnd()
  }
  if (-not ($text.EndsWith('?') -or $text.EndsWith($qFull))) {
    $text = $text + $qFull
  }
  return $text
}

function Normalize-InvestmentCheckQuestionKey($rawText) {
  $text = ConvertTo-InvestmentCheckQuestion $rawText
  $qFull = [string][char]0xFF1F
  $text = $text.Replace($qFull, '?').Trim().ToLowerInvariant()
  return $text
}

function Find-ActiveInvestmentCheckDuplicate($store, $triggerEventRef, $question) {
  $keyEvent = ([string]$triggerEventRef).Trim()
  $keyQuestion = Normalize-InvestmentCheckQuestionKey $question
  if (-not $keyQuestion) { return $null }
  foreach ($row in @(Get-AsArray $store.items)) {
    $status = if ($row.status) { [string]$row.status } else { 'Pending' }
    if ($status -eq 'Closed') { continue }
    $rowEvent = if ($row.triggerEventRef) { ([string]$row.triggerEventRef).Trim() } else { '' }
    $rowQuestion = Normalize-InvestmentCheckQuestionKey $row.question
    if ($keyEvent) {
      if ($rowEvent -eq $keyEvent -and $rowQuestion -eq $keyQuestion) { return $row }
    } else {
      if (-not $rowEvent -and $rowQuestion -eq $keyQuestion) { return $row }
    }
  }
  return $null
}

function New-InvestmentCheckItem($question, $triggerEventRef, $triggerTitle, $relatedCompany) {
  $q = ConvertTo-InvestmentCheckQuestion $question
  $now = Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK'
  $id = 'check-' + (Get-Date -Format 'yyyyMMddHHmmss') + '-' + ([guid]::NewGuid().ToString('N').Substring(0, 6))
  $row = [PSCustomObject]@{
    id = $id
    question = $q
    triggerEventRef = if ($triggerEventRef) { ([string]$triggerEventRef).Trim() } else { $null }
    triggerTitle = if ($triggerTitle) { ([string]$triggerTitle).Trim() } else { $null }
    relatedCompany = if ($relatedCompany) { ([string]$relatedCompany).Trim() } else { $null }
    status = 'Pending'
    createdAt = $now
    updatedAt = $now
    evidenceClass = 'UNKNOWN'
    note = 'Entry only. User question is not FACT and not a valuation conclusion.'
    researchRef = $null
    latestAssessment = $null
    assessmentHistory = @()
  }
  return $row
}

function Test-ResearchCardExists($rootPath, $researchId) {
  $id = ([string]$researchId).Trim()
  if (-not $id) { return $false }
  if ($id -match '[\\/]' -or $id.Contains('..')) { return $false }
  $cardPath = Join-Path $rootPath ('research\' + $id + '\card.json')
  return (Test-Path -LiteralPath $cardPath -PathType Leaf)
}

function Normalize-InvestmentCheckAssessmentStatus($raw) {
  $s = ([string]$raw).Trim().ToUpperInvariant()
  $allowed = @('SUPPORTED', 'CHALLENGED', 'CHANGED', 'UNKNOWN')
  if ($allowed -contains $s) { return $s }
  return $null
}

function ConvertTo-InvestmentCheckEvidenceRefs($raw) {
  $out = @()
  foreach ($row in @(Get-AsArray $raw)) {
    if ($null -eq $row) { continue }
    if ($row -is [string]) {
      $text = ([string]$row).Trim()
      if ($text) {
        $out += [PSCustomObject]@{
          class = 'UNKNOWN'
          newsRef = $text
          claim = $null
          source = $null
        }
      }
      continue
    }
    $cls = if (Test-HasJsonProperty $row 'class') { ([string]$row.class).Trim().ToUpperInvariant() } else { 'UNKNOWN' }
    if (-not $cls) { $cls = 'UNKNOWN' }
    if (@('FACT', 'ESTIMATE', 'INFERENCE', 'UNKNOWN') -notcontains $cls) { $cls = 'UNKNOWN' }
    $newsRef = if (Test-HasJsonProperty $row 'newsRef') { ([string]$row.newsRef).Trim() } else { '' }
    $claim = if (Test-HasJsonProperty $row 'claim') { ([string]$row.claim).Trim() } else { '' }
    $source = if (Test-HasJsonProperty $row 'source') { ([string]$row.source).Trim() } else { '' }
    if (-not $newsRef -and -not $claim) { continue }
    $out += [PSCustomObject]@{
      class = $cls
      newsRef = if ($newsRef) { $newsRef } else { $null }
      claim = if ($claim) { $claim } else { $null }
      source = if ($source) { $source } else { $null }
    }
  }
  return $out
}

function Find-InvestmentCheckById($store, $id) {
  $want = ([string]$id).Trim()
  if (-not $want) { return $null }
  foreach ($row in @(Get-AsArray $store.items)) {
    if ([string]$row.id -eq $want) { return $row }
  }
  return $null
}

function Invoke-InvestmentCheckAction($rootPath, $body) {
  $action = if ($body -and $body.action) { ([string]$body.action).Trim().ToLowerInvariant() } else { '' }
  $store = Read-InvestmentCheck $rootPath
  $allowed = @('Pending', 'Open', 'EscalatedToQueue', 'Closed')

  if ($action -eq 'add') {
    $question = if ($body -and $body.question) { ([string]$body.question).Trim() } else { '' }
    if (-not $question) {
      return @{ ok = $false; statusCode = 400; error = 'invalid_payload'; message = 'question is required' }
    }
    $triggerEventRef = if ($body -and $body.triggerEventRef) { ([string]$body.triggerEventRef).Trim() } else { '' }
    $triggerTitle = if ($body -and $body.triggerTitle) { ([string]$body.triggerTitle).Trim() } else { '' }
    $relatedCompany = if ($body -and $body.relatedCompany) { ([string]$body.relatedCompany).Trim() } else { '' }
    $existing = Find-ActiveInvestmentCheckDuplicate $store $triggerEventRef $question
    if ($existing) {
      return @{
        ok = $true
        statusCode = 200
        reused = $true
        item = $existing
        items = @(Get-AsArray $store.items)
        message = 'This Investment Check is already open; duplicate not created.'
      }
    }
    $item = New-InvestmentCheckItem $question $triggerEventRef $triggerTitle $relatedCompany
    $store.items = @(Get-AsArray $store.items) + @($item)
    Write-InvestmentCheck $rootPath $store
    return @{
      ok = $true
      statusCode = 200
      reused = $false
      item = $item
      items = @(Get-AsArray $store.items)
    }
  }

  if ($action -eq 'linkresearch' -or $action -eq 'link_research') {
    $id = if ($body -and $body.id) { ([string]$body.id).Trim() } else { '' }
    $researchRef = if ($body -and $body.researchRef) { ([string]$body.researchRef).Trim() } else { '' }
    if (-not $id -or -not $researchRef) {
      return @{ ok = $false; statusCode = 400; error = 'invalid_payload'; message = 'id and researchRef are required' }
    }
    if (-not (Test-ResearchCardExists $rootPath $researchRef)) {
      return @{
        ok = $false
        statusCode = 404
        error = 'missing_research'
        message = 'Research Card not found; linkage rejected (no auto-create).'
      }
    }
    $found = $false
    $updated = $null
    $next = @()
    $now = Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK'
    foreach ($row in @(Get-AsArray $store.items)) {
      if ([string]$row.id -eq $id) {
        $found = $true
        $row | Add-Member -NotePropertyName researchRef -NotePropertyValue $researchRef -Force
        $row | Add-Member -NotePropertyName updatedAt -NotePropertyValue $now -Force
        if (-not (Test-HasJsonProperty $row 'assessmentHistory')) {
          $row | Add-Member -NotePropertyName assessmentHistory -NotePropertyValue @() -Force
        }
        $updated = $row
      }
      $next += $row
    }
    if (-not $found) {
      return @{ ok = $false; statusCode = 404; error = 'missing_check'; message = 'Investment Check item not found' }
    }
    $store.items = $next
    Write-InvestmentCheck $rootPath $store
    return @{
      ok = $true
      statusCode = 200
      item = $updated
      items = @(Get-AsArray $store.items)
    }
  }

  if ($action -eq 'handofftoqueue' -or $action -eq 'handoff_to_queue') {
    $id = if ($body -and $body.id) { ([string]$body.id).Trim() } else { '' }
    if (-not $id) {
      return @{ ok = $false; statusCode = 400; error = 'invalid_payload'; message = 'id is required' }
    }
    $check = Find-InvestmentCheckById $store $id
    if (-not $check) {
      return @{ ok = $false; statusCode = 404; error = 'missing_check'; message = 'Investment Check item not found' }
    }
    $researchRef = if (Test-HasJsonProperty $check 'researchRef') { ([string]$check.researchRef).Trim() } else { '' }
    if (-not $researchRef) {
      return @{
        ok = $false
        statusCode = 400
        error = 'missing_research_ref'
        message = 'researchRef required before queue handoff; link an existing Research Card first.'
      }
    }
    if (-not (Test-ResearchCardExists $rootPath $researchRef)) {
      return @{
        ok = $false
        statusCode = 404
        error = 'missing_research'
        message = 'Research Card not found; handoff rejected.'
      }
    }
    # Card-centric queue only — never enqueue Investment Check id.
    $queueResult = Ensure-QueueItem $rootPath $researchRef 'Investment Check'
    $found = $false
    $updated = $null
    $next = @()
    $now = Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK'
    foreach ($row in @(Get-AsArray $store.items)) {
      if ([string]$row.id -eq $id) {
        $found = $true
        if ([string]$row.status -ne 'Closed') {
          $row.status = 'EscalatedToQueue'
        }
        $row | Add-Member -NotePropertyName updatedAt -NotePropertyValue $now -Force
        $updated = $row
      }
      $next += $row
    }
    if (-not $found) {
      return @{ ok = $false; statusCode = 404; error = 'missing_check'; message = 'Investment Check item not found' }
    }
    $store.items = $next
    Write-InvestmentCheck $rootPath $store
    return @{
      ok = $true
      statusCode = 200
      item = $updated
      items = @(Get-AsArray $store.items)
      queueAdded = [bool]$queueResult.added
      queueItems = @(Get-AsArray $queueResult.items)
    }
  }

  if ($action -eq 'addassessment' -or $action -eq 'add_assessment') {
    $id = if ($body -and $body.id) { ([string]$body.id).Trim() } else { '' }
    $assessmentIn = $null
    if ($body -and (Test-HasJsonProperty $body 'assessment')) { $assessmentIn = $body.assessment }
    if (-not $id -or $null -eq $assessmentIn) {
      return @{ ok = $false; statusCode = 400; error = 'invalid_payload'; message = 'id and assessment are required' }
    }
    $status = Normalize-InvestmentCheckAssessmentStatus $(
      if (Test-HasJsonProperty $assessmentIn 'status') { $assessmentIn.status } else { '' }
    )
    if (-not $status) {
      return @{
        ok = $false
        statusCode = 400
        error = 'invalid_assessment_status'
        message = 'assessment.status must be SUPPORTED|CHALLENGED|CHANGED|UNKNOWN'
      }
    }
    $researchRef = if (Test-HasJsonProperty $assessmentIn 'researchRef') { ([string]$assessmentIn.researchRef).Trim() } else { '' }
    $check = Find-InvestmentCheckById $store $id
    if (-not $check) {
      return @{ ok = $false; statusCode = 404; error = 'missing_check'; message = 'Investment Check item not found' }
    }
    if (-not $researchRef -and (Test-HasJsonProperty $check 'researchRef')) {
      $researchRef = ([string]$check.researchRef).Trim()
    }
    if (-not $researchRef) {
      return @{
        ok = $false
        statusCode = 400
        error = 'missing_research_ref'
        message = 'assessment.researchRef required'
      }
    }
    if (-not (Test-ResearchCardExists $rootPath $researchRef)) {
      return @{
        ok = $false
        statusCode = 404
        error = 'missing_research'
        message = 'Research Card not found; assessment rejected.'
      }
    }
    $note = if (Test-HasJsonProperty $assessmentIn 'note') { ([string]$assessmentIn.note).Trim() } else { '' }
    # Reject trade-instruction notes (safety; not a scoring system).
    # CJK tokens require UTF-8 BOM so Windows PowerShell 5.x parses them correctly.
    $noteLower = $note.ToLowerInvariant()
    foreach ($bad in @('buy', 'sell', 'add position', 'exit', '加碼', '減碼', '應該買', '應該賣')) {
      if ($noteLower.Contains($bad.ToLowerInvariant())) {
        return @{
          ok = $false
          statusCode = 400
          error = 'trade_instruction_forbidden'
          message = 'Assessment must not contain BUY/SELL/ADD/EXIT instructions.'
        }
      }
    }
    $asOf = if (Test-HasJsonProperty $assessmentIn 'asOf') { ([string]$assessmentIn.asOf).Trim() } else { '' }
    if (-not $asOf) { $asOf = Get-Date -Format 'yyyy-MM-dd' }
    $evidenceRefs = ConvertTo-InvestmentCheckEvidenceRefs $(
      if (Test-HasJsonProperty $assessmentIn 'evidenceRefs') { $assessmentIn.evidenceRefs } else { @() }
    )
    $createdAt = Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK'
    $assessment = [PSCustomObject]@{
      status = $status
      researchRef = $researchRef
      evidenceRefs = @($evidenceRefs)
      note = $note
      asOf = $asOf
      createdAt = $createdAt
    }
    $found = $false
    $updated = $null
    $next = @()
    foreach ($row in @(Get-AsArray $store.items)) {
      if ([string]$row.id -eq $id) {
        $found = $true
        $history = @()
        if (Test-HasJsonProperty $row 'assessmentHistory') {
          $history = @(Get-AsArray $row.assessmentHistory)
        }
        $history += $assessment
        $row | Add-Member -NotePropertyName assessmentHistory -NotePropertyValue $history -Force
        $row | Add-Member -NotePropertyName latestAssessment -NotePropertyValue $assessment -Force
        if (-not (Test-HasJsonProperty $row 'researchRef') -or -not ([string]$row.researchRef).Trim()) {
          $row | Add-Member -NotePropertyName researchRef -NotePropertyValue $researchRef -Force
        }
        $row | Add-Member -NotePropertyName updatedAt -NotePropertyValue $createdAt -Force
        $updated = $row
      }
      $next += $row
    }
    if (-not $found) {
      return @{ ok = $false; statusCode = 404; error = 'missing_check'; message = 'Investment Check item not found' }
    }
    $store.items = $next
    Write-InvestmentCheck $rootPath $store
    return @{
      ok = $true
      statusCode = 200
      item = $updated
      items = @(Get-AsArray $store.items)
      assessment = $assessment
    }
  }

  if ($action -eq 'updatestatus' -or $action -eq 'update_status') {
    $id = if ($body -and $body.id) { ([string]$body.id).Trim() } else { '' }
    $status = if ($body -and $body.status) { ([string]$body.status).Trim() } else { '' }
    if (-not $id -or -not $status) {
      return @{ ok = $false; statusCode = 400; error = 'invalid_payload'; message = 'id and status are required' }
    }
    if ($allowed -notcontains $status) {
      return @{ ok = $false; statusCode = 400; error = 'invalid_status'; message = 'Unsupported Investment Check status' }
    }
    $found = $false
    $next = @()
    foreach ($row in @(Get-AsArray $store.items)) {
      if ([string]$row.id -eq $id) {
        $found = $true
        $row.status = $status
        $row | Add-Member -NotePropertyName updatedAt -NotePropertyValue (Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK') -Force
      }
      $next += $row
    }
    if (-not $found) {
      return @{ ok = $false; statusCode = 404; error = 'missing_check'; message = 'Investment Check item not found' }
    }
    $store.items = $next
    Write-InvestmentCheck $rootPath $store
    return @{ ok = $true; statusCode = 200; items = @(Get-AsArray $store.items) }
  }

  if ($action -eq 'close') {
    $id = if ($body -and $body.id) { ([string]$body.id).Trim() } else { '' }
    if (-not $id) {
      return @{ ok = $false; statusCode = 400; error = 'invalid_payload'; message = 'id is required' }
    }
    $found = $false
    $next = @()
    foreach ($row in @(Get-AsArray $store.items)) {
      if ([string]$row.id -eq $id) {
        $found = $true
        $row.status = 'Closed'
        $row | Add-Member -NotePropertyName updatedAt -NotePropertyValue (Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK') -Force
      }
      $next += $row
    }
    if (-not $found) {
      return @{ ok = $false; statusCode = 404; error = 'missing_check'; message = 'Investment Check item not found' }
    }
    $store.items = $next
    Write-InvestmentCheck $rootPath $store
    return @{ ok = $true; statusCode = 200; items = @(Get-AsArray $store.items) }
  }

  return @{ ok = $false; statusCode = 400; error = 'invalid_action'; message = 'Unknown Investment Check action' }
}

function Get-MeaningGateStatePath($rootPath) {
  return (Join-Path $rootPath 'data\meaning-gate-state.json')
}

function Read-MeaningGateState($rootPath) {
  $path = Get-MeaningGateStatePath $rootPath
  if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
    return [PSCustomObject]@{ schemaVersion = '1.0'; seen = [PSCustomObject]@{} }
  }
  $store = Read-Utf8Json $path
  if (-not $store) {
    return [PSCustomObject]@{ schemaVersion = '1.0'; seen = [PSCustomObject]@{} }
  }
  if (-not (Test-HasJsonProperty $store 'seen') -or $null -eq $store.seen) {
    $store | Add-Member -NotePropertyName seen -NotePropertyValue ([PSCustomObject]@{}) -Force
  }
  if (-not (Test-HasJsonProperty $store 'schemaVersion')) {
    $store | Add-Member -NotePropertyName schemaVersion -NotePropertyValue '1.0' -Force
  }
  return $store
}

function Write-MeaningGateState($rootPath, $store) {
  $path = Get-MeaningGateStatePath $rootPath
  $dir = Split-Path -Parent $path
  if (-not (Test-Path -LiteralPath $dir)) {
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
  }
  $payload = [PSCustomObject]@{
    schemaVersion = if ($store.schemaVersion) { [string]$store.schemaVersion } else { '1.0' }
    seen = if ($null -ne $store.seen) { $store.seen } else { [PSCustomObject]@{} }
  }
  Write-Utf8Text $path ($payload | ConvertTo-Json -Depth 10)
}

function Invoke-MeaningGateStateAction($rootPath, $body) {
  $action = if ($body -and $body.action) { ([string]$body.action).Trim().ToLowerInvariant() } else { '' }
  $store = Read-MeaningGateState $rootPath
  if ($action -ne 'recordpassed' -and $action -ne 'record_passed') {
    return @{ ok = $false; statusCode = 400; error = 'invalid_action'; message = 'Unknown meaning-gate-state action' }
  }
  $updates = @()
  if ($body -and $body.updates) { $updates = @(Get-AsArray $body.updates) }
  $seenMap = @{}
  if ($store.seen) {
    foreach ($prop in $store.seen.PSObject.Properties) {
      $seenMap[$prop.Name] = $prop.Value
    }
  }
  $now = Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK'
  foreach ($row in $updates) {
    if (-not $row) { continue }
    $eventRef = if ($row.eventRef) { ([string]$row.eventRef).Trim() } else { '' }
    if (-not $eventRef) { continue }
    $fp = if ($row.evidenceFingerprint) { ([string]$row.evidenceFingerprint) } else { '' }
    $meaningType = if ($row.meaningType) { ([string]$row.meaningType) } else { $null }
    $evaluatedAt = if ($row.evaluatedAt) { ([string]$row.evaluatedAt).Trim() } else { $now }
    $seenMap[$eventRef] = [PSCustomObject]@{
      evidenceFingerprint = $fp
      meaningType = $meaningType
      lastPassedAt = $now
      evaluatedAt = $evaluatedAt
    }
  }
  $seenObj = [PSCustomObject]@{}
  foreach ($key in @($seenMap.Keys)) {
    $seenObj | Add-Member -NotePropertyName $key -NotePropertyValue $seenMap[$key] -Force
  }
  $store.seen = $seenObj
  try {
    Write-MeaningGateState $rootPath $store
  } catch {
    return @{
      ok = $false
      statusCode = 500
      error = 'persistence_failure'
      message = $_.Exception.Message
    }
  }
  # Re-read to confirm disk write (do not report success on write failure).
  $verify = Read-MeaningGateState $rootPath
  return @{ ok = $true; statusCode = 200; seen = $verify.seen }
}

function Read-CandidateHandoff($rootPath) {
  $path = Get-CandidateHandoffPath $rootPath
  if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
    return [PSCustomObject]@{
      news = @()
      events = @()
      evaluations = @()
      researchCandidates = @()
    }
  }
  return Read-Utf8Json $path
}

function Get-CandidateDisposition($ledger, $eventRef) {
  $key = [string]$eventRef
  foreach ($item in @(Get-AsArray $ledger.dispositions)) {
    if ([string]$item.eventRef -eq $key) { return $item }
  }
  return $null
}

function Set-CandidateDisposition($ledger, $eventRef, $status, $researchQuestion, $cardId) {
  $key = [string]$eventRef
  $updatedAt = Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK'
  $existing = Get-CandidateDisposition $ledger $key
  if ($existing) {
    $existing.status = $status
    $existing.updatedAt = $updatedAt
    if ($null -ne $researchQuestion -and $researchQuestion -ne '') {
      $existing | Add-Member -NotePropertyName researchQuestion -NotePropertyValue ([string]$researchQuestion) -Force
    }
    if ($null -ne $cardId -and $cardId -ne '') {
      $existing | Add-Member -NotePropertyName cardId -NotePropertyValue ([string]$cardId) -Force
    }
  } else {
    $row = [PSCustomObject]@{
      eventRef = $key
      status = $status
      updatedAt = $updatedAt
    }
    if ($null -ne $researchQuestion -and $researchQuestion -ne '') {
      $row | Add-Member -NotePropertyName researchQuestion -NotePropertyValue ([string]$researchQuestion) -Force
    }
    if ($null -ne $cardId -and $cardId -ne '') {
      $row | Add-Member -NotePropertyName cardId -NotePropertyValue ([string]$cardId) -Force
    }
    $ledger.dispositions = @(Get-AsArray $ledger.dispositions) + @($row)
  }
  return $ledger
}

function Build-CandidateGateView($rootPath) {
  $handoff = Read-CandidateHandoff $rootPath
  $ledger = Read-CandidateGateLedger $rootPath
  $eventsById = @{}
  foreach ($event in @(Get-AsArray $handoff.events)) {
    $eventsById[[string]$event.eventId] = $event
  }
  $evalsByRef = @{}
  foreach ($evaluation in @(Get-AsArray $handoff.evaluations)) {
    $evalsByRef[[string]$evaluation.eventRef] = $evaluation
  }
  $candidates = @()
  foreach ($candidate in @(Get-AsArray $handoff.researchCandidates)) {
    $eligibleProp = $candidate.PSObject.Properties['eligible']
    if ($eligibleProp -and $candidate.eligible -ne $true) { continue }
    $eventRef = [string]$candidate.eventRef
    if (-not $eventRef) { continue }
    $evaluation = $evalsByRef[$eventRef]
    $event = $eventsById[$eventRef]
    $disposition = Get-CandidateDisposition $ledger $eventRef
    $status = 'Pending'
    if ($disposition -and $disposition.status) { $status = [string]$disposition.status }
    $question = [string]$candidate.researchQuestion
    if (-not $question -and $evaluation -and $evaluation.researchCandidate) {
      $question = [string]$evaluation.researchCandidate.researchQuestion
    }
    if (-not $question -and $disposition -and $disposition.researchQuestion) {
      $question = [string]$disposition.researchQuestion
    }
    $impact = $null
    if ($evaluation -and $evaluation.impact) { $impact = $evaluation.impact }
    $evidenceRefs = @()
    if ($evaluation -and $evaluation.evidenceRefs) {
      $evidenceRefs = @(Get-AsArray $evaluation.evidenceRefs)
    }
    $importance = $null
    $relevance = $null
    $relevanceBasis = $null
    if ($evaluation) {
      $importance = $evaluation.importance
      $relevance = $evaluation.relevance
      $relevanceBasis = $evaluation.relevanceBasis
    }
    $reason = $null
    if ($candidate.reason) { $reason = [string]$candidate.reason }
    $cardId = $null
    if ($disposition -and $disposition.cardId) { $cardId = [string]$disposition.cardId }
    $updatedAt = $null
    if ($disposition -and $disposition.updatedAt) { $updatedAt = [string]$disposition.updatedAt }
    $row = [PSCustomObject]@{
      eventRef = $eventRef
      status = $status
      researchQuestion = $question
      importance = $importance
      relevance = $relevance
      relevanceBasis = $relevanceBasis
      impact = $impact
      evidenceRefs = $evidenceRefs
      event = $event
      reason = $reason
      cardId = $cardId
      updatedAt = $updatedAt
    }
    $candidates += $row
  }
  return [PSCustomObject]@{
    candidates = @($candidates)
    handoffPath = 'data/research-candidates-handoff.json'
    ledgerPath = 'data/candidate-gate.json'
  }
}

function Apply-CandidateCardLink($rootPath, $cardId, $linkPayload) {
  $id = ([string]$cardId).Trim()
  if ([string]::IsNullOrWhiteSpace($id) -or $id -match '[\\/]' -or $id -eq '.' -or $id -eq '..') {
    return @{ ok = $false; error = 'invalid_card'; message = 'Please select an existing Research Card.' }
  }
  $dir = Join-Path $rootPath ("research\" + $id)
  $cardPath = Join-Path $dir 'card.json'
  if (-not (Test-Path -LiteralPath $cardPath -PathType Leaf)) {
    return @{ ok = $false; error = 'missing_card'; message = 'Please select an existing Research Card.' }
  }
  $card = Read-Utf8Json $cardPath
  $questions = @()
  if ((Test-HasJsonProperty $card 'questions') -and $card.questions) {
    $questions = @(Get-AsArray $card.questions)
  }
  $questionText = [string]$linkPayload.researchQuestion
  if ($questionText -and -not ($questions | Where-Object { [string]$_ -eq $questionText })) {
    $questions += $questionText
  }
  $links = @()
  if ((Test-HasJsonProperty $card 'candidateLinks') -and $card.candidateLinks) {
    $links = @(Get-AsArray $card.candidateLinks)
  }
  $eventRef = [string]$linkPayload.eventRef
  $existingLink = $links | Where-Object { [string]$_.eventRef -eq $eventRef } | Select-Object -First 1
  if (-not $existingLink) {
    $links += [PSCustomObject]@{
      eventRef = $eventRef
      researchQuestion = $questionText
      importance = $linkPayload.importance
      relevance = $linkPayload.relevance
      impact = $linkPayload.impact
      evidenceRefs = @(Get-AsArray $linkPayload.evidenceRefs)
      linkedAt = Get-Date -Format 'yyyy-MM-dd'
      status = 'Linked'
    }
  }
  $card | Add-Member -NotePropertyName candidateLinks -NotePropertyValue $links -Force
  $card | Add-Member -NotePropertyName questions -NotePropertyValue $questions -Force
  $card | Add-Member -NotePropertyName updated -NotePropertyValue (Get-Date -Format 'yyyy-MM-dd') -Force
  Write-ResearchCardJson $cardPath $card $questions
  return @{
    ok = $true
    cardId = $id
    questions = $questions
    candidateLinks = $links
  }
}

function Invoke-CandidateGateAction($rootPath, $body) {
  $action = if ($body -and $body.action) { ([string]$body.action).Trim().ToLowerInvariant() } else { '' }
  $eventRef = if ($body -and $body.eventRef) { ([string]$body.eventRef).Trim() } else { '' }
  $cardId = if ($body -and $body.cardId) { ([string]$body.cardId).Trim() } else { '' }
  if (-not $eventRef) {
    return @{ ok = $false; statusCode = 400; error = 'invalid_payload'; message = 'eventRef is required' }
  }
  $view = Build-CandidateGateView $rootPath
  $candidate = @($view.candidates | Where-Object { [string]$_.eventRef -eq $eventRef } | Select-Object -First 1)
  if (-not $candidate -or $candidate.Count -eq 0) {
    return @{ ok = $false; statusCode = 404; error = 'missing_candidate'; message = 'Candidate not found in handoff' }
  }
  $candidate = $candidate[0]
  $ledger = Read-CandidateGateLedger $rootPath
  $current = Get-CandidateDisposition $ledger $eventRef
  $currentStatus = if ($current -and $current.status) { [string]$current.status } else { 'Pending' }

  if ($action -eq 'ignore') {
    if ($currentStatus -in @('Linked', 'Queued')) {
      return @{ ok = $false; statusCode = 400; error = 'invalid_state'; message = 'Linked/Queued Candidate cannot be Ignored' }
    }
    $ledger = Set-CandidateDisposition $ledger $eventRef 'Ignored' $candidate.researchQuestion $null
    Write-CandidateGateLedger $rootPath $ledger
    return @{ ok = $true; statusCode = 200; status = 'Ignored'; eventRef = $eventRef; view = (Build-CandidateGateView $rootPath) }
  }

  if ($action -eq 'watch') {
    if ($currentStatus -in @('Ignored', 'Linked', 'Queued')) {
      return @{ ok = $false; statusCode = 400; error = 'invalid_state'; message = 'Cannot Watch from ' + $currentStatus }
    }
    $ledger = Set-CandidateDisposition $ledger $eventRef 'Watching' $candidate.researchQuestion $null
    Write-CandidateGateLedger $rootPath $ledger
    return @{ ok = $true; statusCode = 200; status = 'Watching'; eventRef = $eventRef; view = (Build-CandidateGateView $rootPath) }
  }

  if ($action -eq 'link' -or $action -eq 'queue') {
    if (-not $cardId) {
      return @{ ok = $false; statusCode = 400; error = 'missing_card'; message = 'Please select an existing Research Card.' }
    }
    if ($currentStatus -eq 'Ignored') {
      return @{ ok = $false; statusCode = 400; error = 'invalid_state'; message = 'Ignored Candidate cannot be Linked/Queued' }
    }
    $linkImpact = $null
    if ($candidate.impact) {
      $linkImpact = [PSCustomObject]@{
        target = $candidate.impact.target
        direction = $candidate.impact.direction
        strength = $candidate.impact.strength
      }
    }
    $linkEvidence = @()
    foreach ($ref in @(Get-AsArray $candidate.evidenceRefs)) {
      $linkEvidence += [PSCustomObject]@{
        newsRef = $ref.newsRef
        source = $ref.source
        class = $ref.class
        claim = $ref.claim
        url = $ref.url
      }
    }
    $linkPayload = [PSCustomObject]@{
      eventRef = $eventRef
      researchQuestion = $candidate.researchQuestion
      importance = $candidate.importance
      relevance = $candidate.relevance
      impact = $linkImpact
      evidenceRefs = $linkEvidence
    }
    $linked = Apply-CandidateCardLink $rootPath $cardId $linkPayload
    if (-not $linked.ok) {
      return @{ ok = $false; statusCode = 400; error = $linked.error; message = $linked.message }
    }
    $status = if ($action -eq 'queue') { 'Queued' } else { 'Linked' }
    $queueResult = $null
    if ($action -eq 'queue') {
      $queueResult = Ensure-QueueItem $rootPath $cardId 'Research Candidate'
    }
    $ledger = Set-CandidateDisposition $ledger $eventRef $status $candidate.researchQuestion $cardId
    Write-CandidateGateLedger $rootPath $ledger
    return @{
      ok = $true
      statusCode = 200
      status = $status
      eventRef = $eventRef
      cardId = $cardId
      queue = $queueResult
      candidateLinks = $linked.candidateLinks
      questions = $linked.questions
      view = (Build-CandidateGateView $rootPath)
    }
  }

  return @{ ok = $false; statusCode = 400; error = 'invalid_action'; message = 'action must be ignore, watch, link, or queue' }
}

function Get-LatestEvidenceItems($rootPath) {
  $map = @{}
  $candidates = @()

  $historyRoot = Join-Path $rootPath 'data\evidence\history'
  if (Test-Path -LiteralPath $historyRoot) {
    foreach ($instDir in @(Get-ChildItem -LiteralPath $historyRoot -Directory -ErrorAction SilentlyContinue)) {
      $latest = @(Get-ChildItem -LiteralPath $instDir.FullName -Filter '*.json' -ErrorAction SilentlyContinue |
        Sort-Object BaseName -Descending |
        Select-Object -First 1)[0]
      if ($latest) {
        $candidates += [PSCustomObject]@{ File = $latest; Instrument = $instDir.Name; Rank = 2 }
      }
    }
  }

  $runsRoot = Join-Path $rootPath 'data\evidence\runs'
  if (Test-Path -LiteralPath $runsRoot) {
    $run = @(Get-ChildItem -LiteralPath $runsRoot -Directory -ErrorAction SilentlyContinue |
      Sort-Object Name -Descending |
      Select-Object -First 1)[0]
    if ($run) {
      $norm = Join-Path $run.FullName 'normalized'
      if (Test-Path -LiteralPath $norm) {
        foreach ($file in @(Get-ChildItem -LiteralPath $norm -Filter '*.json' -ErrorAction SilentlyContinue)) {
          $candidates += [PSCustomObject]@{ File = $file; Instrument = $file.BaseName; Rank = 1 }
        }
      }
    }
  }

  $pathSeps = [char[]]@(
    [System.IO.Path]::DirectorySeparatorChar,
    [System.IO.Path]::AltDirectorySeparatorChar
  )
  $rootFull = [System.IO.Path]::GetFullPath($rootPath).TrimEnd($pathSeps)
  foreach ($candidate in @($candidates)) {
    $file = @($candidate.File)[0]
    if (-not $file) { continue }
    $instrument = [string]$candidate.Instrument
    $rank = [int]$candidate.Rank
    $obj = $null
    try { $obj = Read-Utf8Json $file.FullName } catch { continue }
    if ($obj -and $obj.instrument) { $instrument = [string]$obj.instrument }
    if (-not $instrument) { continue }
    $asOf = ''
    if ($obj -and $obj.asOf) {
      $asOf = [string]$obj.asOf
    } elseif ($file.BaseName -match '^\d{4}-\d{2}-\d{2}$') {
      $asOf = $file.BaseName
    } elseif ($obj -and $obj.expectedAsOf) {
      $asOf = [string]$obj.expectedAsOf
    }
    $status = 'fresh'
    if ($obj -and $obj.status) { $status = [string]$obj.status }
    $sourceId = $null
    if ($obj -and $obj.sourceId) { $sourceId = [string]$obj.sourceId }
    $itemFull = [System.IO.Path]::GetFullPath([string]$file.FullName)
    $rel = $itemFull
    if ($itemFull.Length -gt $rootFull.Length -and $itemFull.Substring(0, $rootFull.Length).ToLowerInvariant() -eq $rootFull.ToLowerInvariant()) {
      $rel = $itemFull.Substring($rootFull.Length).TrimStart($pathSeps)
    }
    $rel = ([string]$rel).Replace('\', '/')
    $item = [PSCustomObject]@{
      instrument = $instrument
      asOf = $asOf
      status = $status
      sourceId = $sourceId
      evidencePath = $rel
      writesBrief = $false
      rank = $rank
    }
    $existing = $map[$instrument]
    if (-not $existing) {
      $map[$instrument] = $item
    } elseif ($rank -gt [int]$existing.rank) {
      $map[$instrument] = $item
    } elseif ($rank -eq [int]$existing.rank -and [string]$asOf -gt [string]$existing.asOf) {
      $map[$instrument] = $item
    }
  }

  $items = @()
  foreach ($key in @($map.Keys)) {
    $row = $map[$key]
    $items += [PSCustomObject]@{
      instrument = [string]$row.instrument
      asOf = [string]$row.asOf
      status = [string]$row.status
      sourceId = $(if ($null -eq $row.sourceId) { $null } else { [string]$row.sourceId })
      path = [string]$row.evidencePath
      writesBrief = $false
    }
  }
  return $items
}

function Get-LatestRecheck($rootPath) {
  $empty = [PSCustomObject]@{
    runId = $null
    items = @()
  }
  $runsRoot = Join-Path $rootPath 'data\evidence\runs'
  if (-not (Test-Path -LiteralPath $runsRoot)) { return $empty }

  $runs = @(Get-ChildItem -LiteralPath $runsRoot -Directory -ErrorAction SilentlyContinue |
    Sort-Object Name -Descending)
  foreach ($run in $runs) {
    $recheckPath = Join-Path $run.FullName 'recheck.json'
    if (-not (Test-Path -LiteralPath $recheckPath -PathType Leaf)) { continue }
    $obj = $null
    try { $obj = Read-Utf8Json $recheckPath } catch { continue }
    if (-not (Test-IsJsonObject $obj)) { continue }
    if (-not (Test-HasJsonProperty $obj 'items')) { continue }

    $mapped = @()
    foreach ($item in @(Get-AsArray $obj.items)) {
      if (-not (Test-IsJsonObject $item)) { continue }
      $researchId = ''
      if (Test-HasJsonProperty $item 'researchId' -and $item.researchId) {
        $researchId = ([string]$item.researchId).Trim()
      }
      if (-not $researchId) { continue }
      $needsReview = $false
      if (Test-HasJsonProperty $item 'needsReview') {
        $needsReview = [bool]$item.needsReview
      }
      $impact = 'UNKNOWN'
      if (Test-HasJsonProperty $item 'conclusionImpact' -and $item.conclusionImpact) {
        $impact = [string]$item.conclusionImpact
      }
      $thesisId = $null
      if (Test-HasJsonProperty $item 'thesisId' -and $item.thesisId) {
        $thesisId = [string]$item.thesisId
      }
      $instrument = ''
      if (Test-HasJsonProperty $item 'instrument' -and $item.instrument) {
        $instrument = [string]$item.instrument
      }
      $evidenceAsOf = ''
      if (Test-HasJsonProperty $item 'evidenceAsOf' -and $item.evidenceAsOf) {
        $evidenceAsOf = [string]$item.evidenceAsOf
      }
      $mapped += [PSCustomObject]@{
        researchId = $researchId
        thesisId = $thesisId
        instrument = $instrument
        needsReview = $needsReview
        evidenceAsOf = $evidenceAsOf
        conclusionImpact = $impact
      }
    }

    $runId = $run.Name
    if (Test-HasJsonProperty $obj 'runId' -and $obj.runId) {
      $runId = [string]$obj.runId
    }
    return [PSCustomObject]@{
      runId = $runId
      items = $mapped
    }
  }
  return $empty
}

function Ensure-QueueItem($rootPath, $id, $addedFrom) {
  $queue = Read-ResearchQueue $rootPath
  $added = $false
  if ($id -and -not ($queue.items | Where-Object { $_.id -eq $id })) {
    $queue.items += [PSCustomObject]@{ id = $id; addedFrom = $addedFrom }
    Write-ResearchQueue $rootPath $queue
    $added = $true
  }
  return @{ added = $added; items = $queue.items }
}

function Add-ResearchNoteAndQuestion($rootPath, $id, $noteText, $questionText) {
  $dir = Join-Path $rootPath ("research\" + $id)
  if (-not (Test-Path $dir)) { return $false }

  $notesPath = Join-Path $dir 'notes.json'
  $existingNotes = @()
  if (Test-Path $notesPath) {
    $parsedNotes = Read-Utf8Json $notesPath
    if ($parsedNotes -is [System.Array]) {
      $existingNotes = @($parsedNotes)
    } elseif ($parsedNotes -and ($parsedNotes.PSObject.Properties.Name -contains 'notes')) {
      $existingNotes = @($parsedNotes.notes)
    }
  }
  $noteEntry = [PSCustomObject]@{
    date = (Get-Date -Format 'yyyy-MM-dd')
    text = $noteText
  }
  $allNotes = @($existingNotes + $noteEntry)
  Write-Utf8Text $notesPath ('{"notes":' + (ConvertTo-JsonArrayText $allNotes) + '}')

  if ($questionText) {
    $cardPath = Join-Path $dir 'card.json'
    if (-not (Test-Path $cardPath)) {
      throw 'card.json missing for existing research'
    }
    $cardObj = Read-Utf8Json $cardPath
    $questions = @()
    if ($cardObj.PSObject.Properties.Name -contains 'questions' -and $cardObj.questions) {
      $questions = @($cardObj.questions)
    }
    $questions += $questionText
    $cardObj.updated = (Get-Date -Format 'yyyy-MM-dd')
    Write-ResearchCardJson $cardPath $cardObj $questions
  }
  return $true
}

function Get-ResearchConclusionText($obj) {
  if (-not (Test-IsJsonObject $obj)) { return '' }
  if (-not (Test-HasJsonProperty $obj 'conclusion')) { return '' }
  return ([string]$obj.conclusion).Trim()
}

function Get-LatestReResearchReasonFromNotes($rootPath, $researchId) {
  $notesPath = Join-Path $rootPath ("research\" + $researchId + "\notes.json")
  if (-not (Test-Path $notesPath)) { return $null }
  $parsed = Read-Utf8Json $notesPath
  $notes = @()
  if ($parsed -is [System.Array]) {
    $notes = @($parsed)
  } elseif ($parsed -and (Test-HasJsonProperty $parsed 'notes')) {
    $notes = @(Get-AsArray $parsed.notes)
  }
  $reason = $null
  foreach ($entry in $notes) {
    $text = ''
    if (Test-IsJsonObject $entry) {
      if (Test-HasJsonProperty $entry 'text') { $text = [string]$entry.text }
    } else {
      $text = [string]$entry
    }
    if ($text -like 'needs re-research:*') { $reason = $text.Trim() }
  }
  return $reason
}

function Save-ResearchConclusion($rootPath, $researchId, $incoming) {
  $cardPath = Join-Path $rootPath ("research\" + $researchId + "\card.json")
  if (-not (Test-Path $cardPath)) {
    return @{ ok = $false; error = 'missing_research'; message = 'card.json missing for existing research' }
  }
  $conclusionText = Get-ResearchConclusionText $incoming
  if (-not $conclusionText) {
    return @{ ok = $false; error = 'invalid_payload'; message = 'researchConclusion.conclusion is required' }
  }

  $card = Read-Utf8Json $cardPath
  $today = Get-Date -Format 'yyyy-MM-dd'
  $asOf = $today
  if (Test-IsJsonObject $incoming -and (Test-HasJsonProperty $incoming 'asOf') -and $incoming.asOf) {
    $asOfText = ([string]$incoming.asOf).Trim()
    if ($asOfText) { $asOf = $asOfText }
  }
  $status = 'uncertain'
  if (Test-IsJsonObject $incoming -and (Test-HasJsonProperty $incoming 'status') -and $incoming.status) {
    $statusText = ([string]$incoming.status).Trim()
    if ($statusText) { $status = $statusText }
  }

  $historyList = New-Object System.Collections.Generic.List[object]
  if (Test-HasJsonProperty $card 'researchConclusionHistory') {
    foreach ($item in @(Get-AsArray $card.researchConclusionHistory)) {
      if ($null -ne $item) { [void]$historyList.Add($item) }
    }
  }

  $currentText = Get-ResearchConclusionText $card.researchConclusion
  if ($currentText -and $historyList.Count -eq 0) {
    $old = $card.researchConclusion
    $oldAsOf = $today
    if (Test-IsJsonObject $old -and $old.asOf) { $oldAsOf = [string]$old.asOf }
    $oldStatus = 'uncertain'
    if (Test-IsJsonObject $old -and $old.status) { $oldStatus = [string]$old.status }
    [void]$historyList.Add([PSCustomObject]@{
      asOf = $oldAsOf
      status = $oldStatus
      conclusion = $currentText
      type = 'initial'
      reason = $null
    })
  }

  $type = if ($historyList.Count -eq 0) { 'initial' } else { 're-research' }
  $incomingReason = $null
  if (Test-IsJsonObject $incoming -and (Test-HasJsonProperty $incoming 'reason') -and $incoming.reason) {
    $incomingReason = ([string]$incoming.reason).Trim()
    if (-not $incomingReason) { $incomingReason = $null }
  }
  $reason = $null
  if ($type -eq 're-research') {
    $reason = $incomingReason
    if (-not $reason) { $reason = Get-LatestReResearchReasonFromNotes $rootPath $researchId }
  }

  $entry = [PSCustomObject]@{
    asOf = $asOf
    status = $status
    conclusion = $conclusionText
    type = $type
    reason = $reason
  }

  $dup = $false
  if ($historyList.Count -gt 0) {
    $last = $historyList[$historyList.Count - 1]
    if ((Get-ResearchConclusionText $last) -eq $conclusionText -and [string]$last.asOf -eq [string]$asOf) {
      $dup = $true
    }
  }
  if (-not $dup) { [void]$historyList.Add($entry) }

  $current = [PSCustomObject]@{
    conclusion = $conclusionText
    status = $status
    asOf = $asOf
  }
  $card | Add-Member -NotePropertyName researchConclusion -NotePropertyValue $current -Force
  $card | Add-Member -NotePropertyName researchConclusionHistory -NotePropertyValue @($historyList.ToArray()) -Force
  $card.updated = $today
  $questions = @()
  if (Test-HasJsonProperty $card 'questions') {
    $questions = @(Get-AsArray $card.questions)
  }
  Write-ResearchCardJson $cardPath $card $questions
  return @{
    ok = $true
    asOf = $asOf
    historyCount = $historyList.Count
  }
}

function Invoke-MonitoringTriggerRequest($rootPath, $response, $body) {
  $trigger = $body.monitoringTrigger
  if (-not (Test-IsJsonObject $trigger)) {
    Send-Json $response @{ error = 'invalid_payload'; message = 'monitoringTrigger must be an object' } 400
    return
  }

  $text = Get-RequiredTriggerString $trigger 'text'
  $researchId = Get-RequiredTriggerString $trigger 'researchId'
  if ($null -eq $text -or $null -eq $researchId) {
    Send-Json $response @{ error = 'invalid_payload'; message = 'monitoringTrigger text and researchId are required' } 400
    return
  }
  if ($researchId -match '[\\/]' -or $researchId -eq '.' -or $researchId -eq '..') {
    Send-Json $response @{ error = 'invalid_payload'; message = 'monitoringTrigger researchId is invalid' } 400
    return
  }

  try {
    $queueResult = Ensure-QueueItem $rootPath $researchId 'Monitoring'
    $noteText = 'needs re-research: ' + $text
    Add-ResearchNoteAndQuestion $rootPath $researchId $noteText $text | Out-Null
    Send-Json $response @{
      updated = $true
      id = $researchId
      added = [bool]$queueResult.added
    }
  } catch {
    Send-Json $response @{ error = 'persistence_failure'; message = $_.Exception.Message } 500
  }
}

while ($listener.IsListening) {
  $context = $listener.GetContext()
  $request = $context.Request
  $response = $context.Response
  $localPath = $request.Url.LocalPath
  $method = $request.HttpMethod

  try {
    if ($localPath -eq '/api/version' -and $method -eq 'GET') {
      $versionPath = Join-Path $root 'data\version.json'
      $info = if (Test-Path $versionPath) {
        Read-Utf8Json $versionPath
      } else {
        [PSCustomObject]@{ version = '2.0.0'; sprint = 'Phase 3'; build = 'unknown' }
      }
      $response.Headers['Cache-Control'] = 'no-store, no-cache, must-revalidate'
      Send-Json $response @{
        version = $info.version
        sprint = $info.sprint
        build = (Get-GitBuildDate $root $info.build)
        commit = (Get-GitCommit $root)
      }
    }
    elseif ($localPath -eq '/api/theses' -and $method -eq 'GET') {
      Send-Json $response ([PSCustomObject]@{ items = @(Get-ThesisList $root) })
    }
    elseif (($localPath -eq '/api/evidence' -or $localPath -eq '/api/evidence/latest') -and $method -eq 'GET') {
      $evidenceItems = @(Get-LatestEvidenceItems $root)
      $recheck = Get-LatestRecheck $root
      $response.StatusCode = 200
      $response.ContentType = 'application/json; charset=utf-8'
      $recheckText = '{"runId":' + (Get-JsonNullOrString $recheck.runId) + ',"items":' + (ConvertTo-JsonArrayText @($recheck.items)) + '}'
      $payload = '{"writesBrief":false,"layer":"evidence","items":' + (ConvertTo-JsonArrayText $evidenceItems) + ',"recheck":' + $recheckText + '}'
      $bytes = [System.Text.Encoding]::UTF8.GetBytes($payload)
      $response.OutputStream.Write($bytes, 0, $bytes.Length)
    }
    elseif ($localPath -eq '/api/theses' -and $method -eq 'POST') {
      $body = Read-Body $request
      $thesisId = if ($body -and $body.thesisId) { ([string]$body.thesisId).Trim() } else { '' }
      $title = if ($body -and $body.title) { ([string]$body.title).Trim() } else { '' }
      $thesisText = if ($body -and $body.thesis) { ([string]$body.thesis).Trim() } else { '' }
      $researchId = if ($body -and $body.researchId) { ([string]$body.researchId).Trim() } else { '' }
      if (-not (Test-ValidThesisId $thesisId)) {
        Send-Json $response @{ error = 'invalid_payload'; message = 'thesisId is invalid' } 400
      } elseif (-not $title -or -not $thesisText) {
        Send-Json $response @{ error = 'invalid_payload'; message = 'title and thesis are required' } 400
      } elseif ($researchId -and ($researchId -match '[\\/]' -or $researchId -eq '.' -or $researchId -eq '..')) {
        Send-Json $response @{ error = 'invalid_payload'; message = 'researchId is invalid' } 400
      } elseif ($researchId -and -not (Test-Path -LiteralPath (Join-Path $root ("research\" + $researchId + "\card.json")) -PathType Leaf)) {
        Send-Json $response @{ error = 'invalid_payload'; message = 'researchId does not match an existing Research Card' } 400
      } elseif (Test-Path -LiteralPath (Get-ThesisFilePath $root $thesisId) -PathType Leaf) {
        Send-Json $response @{ error = 'invalid_payload'; message = 'thesisId already exists' } 400
      } else {
        if (-not $researchId) { $researchId = $null }
        # Client-supplied status is ignored. Create is always under_review.
        $record = New-ThesisRecord $thesisId $title $thesisText $researchId
        Write-ThesisFile $root $record
        if ($researchId) {
          Set-CardThesisId $root $researchId $thesisId | Out-Null
        }
        $written = Read-ThesisFile $root $thesisId
        Send-Json $response @{
          created = $true
          thesisId = $thesisId
          status = [string]$written.status
          researchId = $researchId
        }
      }
    }
    elseif ($localPath -eq '/api/queue' -and $method -eq 'POST') {
      $body = Read-Body $request
      $id = if ($body -and $body.id) { $body.id } else { $null }
      $addedFrom = if ($body -and $body.addedFrom) { $body.addedFrom } else { $null }
      $result = Ensure-QueueItem $root $id $addedFrom
      Send-Json $response @{ added = $result.added; items = $result.items }
    }
    elseif ($localPath -eq '/api/candidate-gate' -and $method -eq 'GET') {
      $view = Build-CandidateGateView $root
      Send-Json $response $view
    }
    elseif ($localPath -eq '/api/candidate-gate' -and $method -eq 'POST') {
      $body = Read-Body $request
      $result = Invoke-CandidateGateAction $root $body
      if (-not $result.ok) {
        Send-Json $response @{
          error = $result.error
          message = $result.message
        } $result.statusCode
      } else {
        $payload = [ordered]@{
          ok = $true
          status = $result.status
          eventRef = $result.eventRef
          candidates = $result.view.candidates
        }
        if ($result.cardId) { $payload.cardId = $result.cardId }
        if ($null -ne $result.queue) {
          $payload.queueAdded = [bool]$result.queue.added
          $payload.queueItems = $result.queue.items
        }
        if ($result.candidateLinks) { $payload.candidateLinks = $result.candidateLinks }
        if ($result.questions) { $payload.questions = $result.questions }
        Send-Json $response ([PSCustomObject]$payload)
      }
    }
    elseif ($localPath -eq '/api/portfolio' -and $method -eq 'GET') {
      $store = Read-Portfolio $root
      Send-Json $response @{
        schemaVersion = $store.schemaVersion
        updated = $store.updated
        items = @(Get-AsArray $store.items)
        path = 'data/portfolio.json'
      }
    }
    elseif ($localPath -eq '/api/portfolio' -and $method -eq 'POST') {
      $body = Read-Body $request
      $result = Invoke-PortfolioAction $root $body
      if (-not $result.ok) {
        Send-Json $response @{
          error = $result.error
          message = $result.message
        } $result.statusCode
      } else {
        $payload = [ordered]@{
          ok = $true
          items = $result.items
        }
        if ($result.item) { $payload.item = $result.item }
        Send-Json $response ([PSCustomObject]$payload)
      }
    }
    elseif ($localPath -eq '/api/portfolio/health' -and $method -eq 'GET') {
      $res = Invoke-PortfolioReviewRunner $root @('--mode', 'health')
      Send-Json $response $res.payload $(if ($res.exitCode -eq 0) { 200 } else { 500 })
    }
    elseif ($localPath -eq '/api/portfolio/review' -and $method -eq 'POST') {
      $body = Read-Body $request
      $runnerArgs = @('--mode', 'review')
      if ($body -and $body.offlineMock -eq $true) { $runnerArgs += '--offline-mock' }
      $res = Invoke-PortfolioReviewRunner $root $runnerArgs
      $status = if ($res.exitCode -eq 0) { 200 } elseif ($res.exitCode -eq 10) { 400 } else { 500 }
      Send-Json $response $res.payload $status
    }
    elseif ($localPath -eq '/api/investor-watch' -and $method -eq 'GET') {
      $store = Read-InvestorWatch $root
      Send-Json $response @{
        schemaVersion = $store.schemaVersion
        items = @(Get-AsArray $store.items)
        path = 'data/investor-watch.json'
      }
    }
    elseif ($localPath -eq '/api/investor-watch' -and $method -eq 'POST') {
      $body = Read-Body $request
      $result = Invoke-InvestorWatchAction $root $body
      if (-not $result.ok) {
        Send-Json $response @{
          error = $result.error
          message = $result.message
        } $result.statusCode
      } else {
        $payload = [ordered]@{
          ok = $true
          items = $result.items
        }
        if ($result.item) { $payload.item = $result.item }
        Send-Json $response ([PSCustomObject]$payload)
      }
    }
    elseif ($localPath -eq '/api/investment-check' -and $method -eq 'GET') {
      $store = Read-InvestmentCheck $root
      Send-Json $response @{
        schemaVersion = $store.schemaVersion
        items = @(Get-AsArray $store.items)
        path = 'data/investment-checks.json'
      }
    }
    elseif ($localPath -eq '/api/investment-check' -and $method -eq 'POST') {
      $body = Read-Body $request
      $result = Invoke-InvestmentCheckAction $root $body
      if (-not $result.ok) {
        Send-Json $response @{
          error = $result.error
          message = $result.message
        } $result.statusCode
      } else {
        $payload = [ordered]@{
          ok = $true
          items = $result.items
        }
        if ($result.item) { $payload.item = $result.item }
        if ($null -ne $result.reused) { $payload.reused = [bool]$result.reused }
        if ($result.message) { $payload.message = [string]$result.message }
        if ($null -ne $result.queueAdded) { $payload.queueAdded = [bool]$result.queueAdded }
        if ($null -ne $result.queueItems) { $payload.queueItems = $result.queueItems }
        if ($result.assessment) { $payload.assessment = $result.assessment }
        Send-Json $response ([PSCustomObject]$payload)
      }
    }
    elseif ($localPath -eq '/api/meaning-gate-state' -and $method -eq 'GET') {
      $store = Read-MeaningGateState $root
      Send-Json $response @{
        schemaVersion = $store.schemaVersion
        seen = $store.seen
        path = 'data/meaning-gate-state.json'
      }
    }
    elseif ($localPath -eq '/api/meaning-gate-state' -and $method -eq 'POST') {
      $body = Read-Body $request
      $result = Invoke-MeaningGateStateAction $root $body
      if (-not $result.ok) {
        Send-Json $response @{
          error = $result.error
          message = $result.message
        } $result.statusCode
      } else {
        Send-Json $response @{
          ok = $true
          seen = $result.seen
        }
      }
    }
    elseif ($localPath -eq '/api/cases' -and $method -eq 'POST') {
      $body = Read-Body $request
      if ($body -and (Test-HasJsonProperty $body 'monitoringTrigger')) {
        Invoke-MonitoringTriggerRequest $root $response $body
      } else {
      $casesPath = Join-Path $root 'data\investment-cases.json'
      $store = Read-InvestmentCases $casesPath
      $today = Get-Date -Format 'yyyy-MM-dd'

      if ($body -and $body.case) {
        $caseObj = $body.case
        $id = [string]$caseObj.id
        if ([string]::IsNullOrWhiteSpace($id) -or $id -match '[\\/]' -or $id -eq '.' -or $id -eq '..') {
          Send-Json $response @{ error = 'invalid_id'; message = 'Invalid case id' } 400
        } elseif (-not $caseObj.company -or [string]::IsNullOrWhiteSpace([string]$caseObj.company.name) -or [string]::IsNullOrWhiteSpace([string]$caseObj.company.ticker)) {
          Send-Json $response @{ error = 'invalid_payload'; message = 'Company name and ticker are required' } 400
        } else {
          $existing = @($store.cases | Where-Object { $_.id -eq $id })
          if ($existing.Count -gt 0) {
            Send-Json $response @{ created = $false; existing = $true; id = $id }
          } else {
            $thesisIdResult = Resolve-CaseThesisId $root $caseObj
            if (-not $thesisIdResult.ok) {
              Send-Json $response @{ error = 'invalid_payload'; message = $thesisIdResult.message } 400
            } else {
              $caseObj | Add-Member -NotePropertyName thesisId -NotePropertyValue $thesisIdResult.value -Force
              $caseObj | Add-Member -NotePropertyName decision -NotePropertyValue $null -Force
              $caseObj | Add-Member -NotePropertyName decisionHistory -NotePropertyValue @() -Force
              if (-not (Test-IsJsonObject $caseObj.positionPlaybook)) {
                $caseObj | Add-Member -NotePropertyName positionPlaybook -NotePropertyValue $null -Force
              }
              $caseObj.monitoring = $null
              if (-not $caseObj.valuation) {
                $caseObj | Add-Member -NotePropertyName valuation -NotePropertyValue ([PSCustomObject]@{
                  bear = $null; base = $null; bull = $null
                  marginOfSafety = $null; buyUnder = $null
                  currentPrice = $null; currentDiscount = $null
                }) -Force
              }
              $caseObj.valuation.currentPrice = $null
              $caseObj.valuation.currentDiscount = $null
              $caseObj.valuation.buyUnder = Get-BuyUnder $caseObj.valuation.base $caseObj.valuation.marginOfSafety
              $store.cases = @(Get-AsArray $store.cases) + @($caseObj)
              $store.updated = $today
              if (-not $store.schemaVersion) { $store | Add-Member -NotePropertyName schemaVersion -NotePropertyValue '1.0' -Force }
              Write-InvestmentCasesFile $casesPath $store
              Send-Json $response @{ created = $true; existing = $false; id = $id }
            }
          }
        }
      } elseif ($body -and $body.id -and ($body.PSObject.Properties.Name -contains 'companyType')) {
        $id = [string]$body.id
        $target = @($store.cases | Where-Object { $_.id -eq $id } | Select-Object -First 1)
        if ($target.Count -eq 0) {
          Send-Json $response @{ error = 'not_found'; message = 'Investment Case not found' } 404
        } else {
          $caseObj = $target[0]
          $type = if ($null -eq $body.companyType) { '' } else { ([string]$body.companyType).Trim() }
          if ([string]::IsNullOrWhiteSpace($type)) {
            $caseObj.valuationProfile = New-EmptyValuationProfile
            Set-CaseMethodFairValues $caseObj $today
            if ($caseObj.origin) { $caseObj.origin.updatedAt = $today }
            $store.updated = $today
            Write-InvestmentCasesFile $casesPath $store
            Send-Json $response @{
              updated = $true
              id = $id
              valuationProfile = $caseObj.valuationProfile
            }
          } else {
            $rec = Get-ValuationRecommendation $type
            if (-not $rec) {
              Send-Json $response @{ error = 'invalid_payload'; message = 'Unsupported companyType' } 400
            } else {
              $profile = Ensure-ValuationProfile $caseObj
              $profile.companyType = $type
              $profile.primaryMethod = $rec.primaryMethod
              $profile.secondaryMethod = $rec.secondaryMethod
              $profile.crossCheckMethod = $rec.crossCheckMethod
              $profile.userConfirmed = $false
              Set-CaseMethodFairValues $caseObj $today
              if ($caseObj.origin) { $caseObj.origin.updatedAt = $today }
              $store.updated = $today
              Write-InvestmentCasesFile $casesPath $store
              Send-Json $response @{
                updated = $true
                id = $id
                valuationProfile = $caseObj.valuationProfile
              }
            }
          }
        }
      } elseif ($body -and $body.id -and $body.confirmValuationProfile) {
        $id = [string]$body.id
        $target = @($store.cases | Where-Object { $_.id -eq $id } | Select-Object -First 1)
        if ($target.Count -eq 0) {
          Send-Json $response @{ error = 'not_found'; message = 'Investment Case not found' } 404
        } else {
          $caseObj = $target[0]
          $profile = Ensure-ValuationProfile $caseObj
          if (-not $profile.companyType -or -not $profile.primaryMethod) {
            Send-Json $response @{ error = 'invalid_payload'; message = 'companyType is not set' } 400
          } else {
            $profile.userConfirmed = $true
            Set-CaseMethodFairValues $caseObj $today
            if ($caseObj.origin) { $caseObj.origin.updatedAt = $today }
            $store.updated = $today
            Write-InvestmentCasesFile $casesPath $store
            Send-Json $response @{
              updated = $true
              id = $id
              userConfirmed = $true
            }
          }
        }
      } elseif ($body -and $body.id -and $body.methodInput) {
        $id = [string]$body.id
        $target = @($store.cases | Where-Object { $_.id -eq $id } | Select-Object -First 1)
        $methodName = if ($body.methodInput.method) { [string]$body.methodInput.method } else { '' }
        $fieldName = if ($body.methodInput.field) { [string]$body.methodInput.field } else { '' }
        $rawValue = $body.methodInput.value
        $isBlank = $null -eq $rawValue -or $rawValue -eq ''
        $parsedValue = $null
        $parseFailed = $false
        if (-not $isBlank) {
          try { $parsedValue = [double]$rawValue } catch { $parseFailed = $true }
          if ($null -eq $parsedValue) { $parseFailed = $true }
        }
        if ($target.Count -eq 0) {
          Send-Json $response @{ error = 'not_found'; message = 'Investment Case not found' } 404
        } elseif (-not (Get-MethodInputFields).Contains($methodName) -or @((Get-MethodInputFields)[$methodName]) -notcontains $fieldName) {
          Send-Json $response @{ error = 'invalid_payload'; message = 'Unsupported method or field' } 400
        } elseif ($parseFailed) {
          Send-Json $response @{ error = 'invalid_payload'; message = 'methodInput value must be a number or empty' } 400
        } else {
          $caseObj = $target[0]
          if (-not $caseObj.valuation) {
            $caseObj | Add-Member -NotePropertyName valuation -NotePropertyValue ([PSCustomObject]@{
              bear = $null; base = $null; bull = $null
              marginOfSafety = $null; buyUnder = $null
              currentPrice = $null; currentDiscount = $null
              methodInputs = $null
            }) -Force
          }
          $caseObj.valuation = Ensure-MethodInputs $caseObj.valuation
          if (-not $caseObj.valuation.methodInputs) {
            $caseObj.valuation | Add-Member -NotePropertyName methodInputs -NotePropertyValue ([PSCustomObject]@{}) -Force
          }
          $methodObj = Get-MethodInputObject $caseObj.valuation.methodInputs $methodName
          if (-not $methodObj) {
            $methodObj = [PSCustomObject]@{}
            $caseObj.valuation.methodInputs | Add-Member -NotePropertyName $methodName -NotePropertyValue $methodObj -Force
          }
          $leaf = if ($isBlank) {
            [PSCustomObject]@{
              value = $null
              sourceType = $null
              researchId = $null
              period = $null
              asOf = $null
            }
          } else {
            [PSCustomObject]@{
              value = $parsedValue
              sourceType = 'user'
              researchId = $null
              period = $null
              asOf = $today
            }
          }
          if ($methodObj.PSObject.Properties[$fieldName]) {
            $methodObj.$fieldName = $leaf
          } else {
            $methodObj | Add-Member -NotePropertyName $fieldName -NotePropertyValue $leaf -Force
          }
          Set-CaseMethodFairValues $caseObj $today
          if ($caseObj.origin) { $caseObj.origin.updatedAt = $today }
          $store.updated = $today
          Write-InvestmentCasesFile $casesPath $store
          Send-Json $response @{
            updated = $true
            id = $id
            method = $methodName
            field = $fieldName
            value = $parsedValue
          }
        }
      } elseif ($body -and $body.id -and ($body.PSObject.Properties.Name -contains 'marginOfSafety')) {
        $id = [string]$body.id
        $target = @($store.cases | Where-Object { $_.id -eq $id } | Select-Object -First 1)
        if ($target.Count -eq 0) {
          Send-Json $response @{ error = 'not_found'; message = 'Investment Case not found' } 404
        } else {
          $rawMos = $body.marginOfSafety
          $mos = $null
          try { $mos = [double]$rawMos } catch { $mos = $null }
          if ($null -eq $mos -or $mos -lt 0) {
            Send-Json $response @{ error = 'invalid_payload'; message = 'Invalid marginOfSafety' } 400
          } else {
            if ($mos -gt 1 -and $mos -le 100) { $mos = $mos / 100 }
            if ($mos -gt 1) {
              Send-Json $response @{ error = 'invalid_payload'; message = 'marginOfSafety must be between 0 and 1' } 400
            } else {
              $caseObj = $target[0]
              if (-not $caseObj.valuation) {
                $caseObj | Add-Member -NotePropertyName valuation -NotePropertyValue ([PSCustomObject]@{
                  bear = $null; base = $null; bull = $null
                  marginOfSafety = $null; buyUnder = $null
                  currentPrice = $null; currentDiscount = $null
                }) -Force
              }
              $caseObj.valuation.marginOfSafety = $mos
              Set-CaseLevelValuation $caseObj
              $caseObj.valuation.currentPrice = $null
              $caseObj.valuation.currentDiscount = $null
              if ($caseObj.origin) { $caseObj.origin.updatedAt = $today }
              $store.updated = $today
              Write-InvestmentCasesFile $casesPath $store
              Send-Json $response @{
                updated = $true
                id = $id
                marginOfSafety = $mos
                buyUnder = $caseObj.valuation.buyUnder
              }
            }
          }
        }
      } elseif ($body -and $body.id -and (Test-HasJsonProperty $body 'thesisId') -and -not (Test-HasJsonProperty $body 'case') -and -not (Test-HasJsonProperty $body 'decision') -and -not (Test-HasJsonProperty $body 'positionPlaybook') -and -not (Test-HasJsonProperty $body 'thesisEvidence') -and -not (Test-HasJsonProperty $body 'marginOfSafety') -and -not (Test-HasJsonProperty $body 'methodInput') -and -not (Test-HasJsonProperty $body 'companyType') -and -not (Test-HasJsonProperty $body 'confirmValuationProfile') -and -not (Test-HasJsonProperty $body 'monitoringTrigger')) {
        $id = [string]$body.id
        $target = @($store.cases | Where-Object { $_.id -eq $id } | Select-Object -First 1)
        if ($target.Count -eq 0) {
          Send-Json $response @{ error = 'not_found'; message = 'Investment Case not found' } 404
        } else {
          $caseObj = $target[0]
          $probe = [PSCustomObject]@{ thesisId = $body.thesisId }
          $thesisIdResult = Resolve-CaseThesisId $root $probe
          if (-not $thesisIdResult.ok) {
            Send-Json $response @{ error = 'invalid_payload'; message = $thesisIdResult.message } 400
          } elseif ($null -eq $thesisIdResult.value) {
            Send-Json $response @{ error = 'invalid_payload'; message = 'thesisId is required to link a Thesis' } 400
          } else {
            $caseObj | Add-Member -NotePropertyName thesisId -NotePropertyValue $thesisIdResult.value -Force
            if ($caseObj.origin) { $caseObj.origin.updatedAt = $today }
            $store.updated = $today
            Write-InvestmentCasesFile $casesPath $store
            Send-Json $response @{
              updated = $true
              id = $id
              thesisId = $thesisIdResult.value
            }
          }
        }
      } elseif ($body -and $body.id -and $body.thesisEvidence) {
        $id = [string]$body.id
        $target = @($store.cases | Where-Object { $_.id -eq $id } | Select-Object -First 1)
        $ev = $body.thesisEvidence
        $side = if ($ev.side) { ([string]$ev.side).Trim() } else { '' }
        $text = if ($null -eq $ev.text) { '' } else { ([string]$ev.text).Trim() }
        $researchId = if ($null -eq $ev.researchId) { '' } else { ([string]$ev.researchId).Trim() }
        if ($target.Count -eq 0) {
          Send-Json $response @{ error = 'not_found'; message = 'Investment Case not found' } 404
        } elseif ($side -ne 'supporting' -and $side -ne 'counter') {
          Send-Json $response @{ error = 'invalid_payload'; message = 'thesisEvidence.side must be supporting or counter' } 400
        } elseif ([string]::IsNullOrWhiteSpace($text) -or [string]::IsNullOrWhiteSpace($researchId)) {
          Send-Json $response @{ error = 'invalid_payload'; message = 'thesisEvidence text and researchId are required' } 400
        } else {
          $caseObj = $target[0]
          $linked = @(Get-AsArray $caseObj.researchIds)
          if ($linked -notcontains $researchId) {
            Send-Json $response @{ error = 'invalid_payload'; message = 'Research Card is not linked to this Investment Case' } 400
          } elseif (-not $caseObj.thesis) {
            Send-Json $response @{ error = 'invalid_payload'; message = 'Investment Case thesis is missing' } 400
          } else {
            $thesis = $caseObj.thesis
            $supporting = @(Get-AsArray $thesis.supportingEvidence)
            $counter = @(Get-AsArray $thesis.counterEvidence)
            $isDup = (Test-EvidenceDuplicate $supporting $text $researchId) -or (Test-EvidenceDuplicate $counter $text $researchId)
            if ($isDup) {
              Send-Json $response @{ updated = $false; duplicate = $true; id = $id }
            } else {
              $entry = [PSCustomObject]@{ text = $text; researchId = $researchId }
              if ($side -eq 'supporting') {
                $thesis.supportingEvidence = @($supporting + $entry)
              } else {
                $thesis.counterEvidence = @($counter + $entry)
              }
              if ($caseObj.origin) { $caseObj.origin.updatedAt = $today }
              $store.updated = $today
              Write-InvestmentCasesFile $casesPath $store
              Send-Json $response @{
                updated = $true
                duplicate = $false
                id = $id
                side = $side
              }
            }
          }
        }
      } elseif ($body -and $body.id -and ($body.PSObject.Properties.Name -contains 'decision')) {
        $id = [string]$body.id
        $target = @($store.cases | Where-Object { $_.id -eq $id } | Select-Object -First 1)
        $incoming = $body.decision
        $stance = if ((Test-IsJsonObject $incoming) -and $incoming.stance) { [string]$incoming.stance } else { '' }
        $decisionText = ''
        if ((Test-IsJsonObject $incoming) -and (Test-HasJsonProperty $incoming 'decision') -and $incoming.decision -and -not (Test-IsJsonObject $incoming.decision)) {
          $decisionText = ([string]$incoming.decision).Trim()
        }
        $reason = if ((Test-IsJsonObject $incoming) -and $null -ne $incoming.reason) { ([string]$incoming.reason).Trim() } else { '' }
        $validStance = (Get-AllowedDecisionStances) -contains $stance
        if ($target.Count -eq 0) {
          Send-Json $response @{ error = 'not_found'; message = 'Investment Case not found' } 404
        } elseif (-not $validStance -and -not $decisionText) {
          Send-Json $response @{ error = 'invalid_payload'; message = $(if ($stance) { 'decision.stance is invalid' } else { 'decision is invalid' }) } 400
        } elseif ([string]::IsNullOrWhiteSpace($reason)) {
          Send-Json $response @{ error = 'invalid_payload'; message = 'decision.reason is required' } 400
        } else {
          $caseObj = $target[0]
          if ($incoming.reason -ne $reason) { $incoming.reason = $reason }
          if (-not $incoming.asOf) { $incoming | Add-Member -NotePropertyName asOf -NotePropertyValue $today -Force }
          $normalized = Get-PersistedDecision $incoming
          if ($null -eq $normalized) {
            Send-Json $response @{ error = 'invalid_payload'; message = 'decision is invalid' } 400
          } else {
            $old = Get-PersistedDecision $caseObj.decision
            if ($old) {
              $history = @(Get-AsArray $caseObj.decisionHistory)
              $caseObj | Add-Member -NotePropertyName decisionHistory -NotePropertyValue (@($history + $old)) -Force
            } elseif (-not $caseObj.PSObject.Properties['decisionHistory']) {
              $caseObj | Add-Member -NotePropertyName decisionHistory -NotePropertyValue @() -Force
            }
            $caseObj | Add-Member -NotePropertyName decision -NotePropertyValue $normalized -Force
            if ($caseObj.origin) { $caseObj.origin.updatedAt = $today }
            $store.updated = $today
            Write-InvestmentCasesFile $casesPath $store
            Send-Json $response @{
              updated = $true
              id = $id
              stance = $normalized.stance
            }
          }
        }
      } elseif ($body -and $body.id -and ($body.PSObject.Properties.Name -contains 'positionPlaybook')) {
        $id = [string]$body.id
        $target = @($store.cases | Where-Object { $_.id -eq $id } | Select-Object -First 1)
        $incoming = $body.positionPlaybook
        if ($target.Count -eq 0) {
          Send-Json $response @{ error = 'not_found'; message = 'Investment Case not found' } 404
        } elseif (-not (Test-IsJsonObject $incoming)) {
          Send-Json $response @{ error = 'invalid_payload'; message = 'positionPlaybook must be an object' } 400
        } else {
          $caseObj = $target[0]
          $merged = Merge-PositionPlaybookFromEditor $caseObj.positionPlaybook $incoming
          $caseObj | Add-Member -NotePropertyName positionPlaybook -NotePropertyValue $merged -Force
          if ($caseObj.origin) { $caseObj.origin.updatedAt = $today }
          $store.updated = $today
          Write-InvestmentCasesFile $casesPath $store
          Send-Json $response @{
            updated = $true
            id = $id
          }
        }
      } else {
        Send-Json $response @{ error = 'invalid_payload'; message = 'case, companyType, confirmValuationProfile, methodInput, marginOfSafety, thesisEvidence, thesisId, decision, positionPlaybook, or monitoringTrigger is required' } 400
      }
      }
    }
    elseif ($localPath -eq '/api/market-research/drafts' -and $method -eq 'GET') {
      $res = Invoke-MarketResearchRunner $root @('--mode', 'list-drafts')
      if ($res.exitCode -eq 0) {
        Send-Json $response $res.payload 200
      } else {
        Send-Json $response $res.payload 500
      }
    }
    elseif ($localPath -eq '/api/market-research/outline' -and $method -eq 'POST') {
      $body = Read-Body $request
      $topic = if ($body -and $body.topic) { ([string]$body.topic).Trim() } else { '' }
      $cardId = if ($body -and $body.cardId) { ([string]$body.cardId).Trim() } else { '' }
      $thesisId = if ($body -and $body.thesisId) { ([string]$body.thesisId).Trim() } else { '' }
      $skillsCsv = if ($body -and $body.skills) { (@($body.skills) -join ',') } else { '' }
      if (-not $topic -and -not $cardId) {
        Send-Json $response @{ ok = $false; error = 'invalid_payload'; message = '請輸入研究主題或選擇既有研究卡' } 400
      } else {
        $runnerArgs = @('--mode', 'outline')
        if ($topic) { $runnerArgs += @('--topic', $topic) }
        if ($cardId) { $runnerArgs += @('--card-id', $cardId) }
        if ($thesisId) { $runnerArgs += @('--thesis-id', $thesisId) }
        if ($skillsCsv) { $runnerArgs += @('--skills', $skillsCsv) }
        if ($body -and $body.offlineMock -eq $true) { $runnerArgs += '--offline-mock' }
        $res = Invoke-MarketResearchRunner $root $runnerArgs
        $status = if ($res.exitCode -eq 0) { 200 } elseif ($res.exitCode -eq 10) { 400 } else { 500 }
        Send-Json $response $res.payload $status
      }
    }
    elseif ($localPath -eq '/api/market-research/run' -and $method -eq 'POST') {
      $body = Read-Body $request
      if (-not $body -or -not (Test-IsJsonObject $body.outline)) {
        Send-Json $response @{ ok = $false; error = 'invalid_payload'; message = '必須先提供經人類核准的 outline 物件' } 400
      } else {
        $tmpDir = Join-Path $root 'tmp'
        if (-not (Test-Path -LiteralPath $tmpDir)) { New-Item -ItemType Directory -Path $tmpDir -Force | Out-Null }
        $tmpOutline = Join-Path $tmpDir ('mr-outline-' + [Guid]::NewGuid().ToString('N') + '.json')
        try {
          Write-Utf8Text $tmpOutline ($body.outline | ConvertTo-Json -Depth 10)
          $runnerArgs = @('--mode', 'run', '--outline-file', $tmpOutline)
          if ($body.offlineMock -eq $true) { $runnerArgs += '--offline-mock' }
          $res = Invoke-MarketResearchRunner $root $runnerArgs
          $status = if ($res.exitCode -eq 0) { 200 } elseif ($res.exitCode -eq 10) { 400 } else { 500 }
          Send-Json $response $res.payload $status
        } finally {
          if (Test-Path -LiteralPath $tmpOutline) { Remove-Item -LiteralPath $tmpOutline -Force -ErrorAction SilentlyContinue }
        }
      }
    }
    elseif ($localPath -eq '/api/market-research/approve' -and $method -eq 'POST') {
      $body = Read-Body $request
      $draftId = if ($body -and $body.draftId) { ([string]$body.draftId).Trim() } else { '' }
      if (-not $draftId) {
        Send-Json $response @{ ok = $false; error = 'invalid_payload'; message = 'draftId is required' } 400
      } else {
        $runnerArgs = @('--mode', 'approve', '--draft-id', $draftId)
        if ($body.applyThesis -eq $true) { $runnerArgs += '--apply-thesis' }
        if ($body.addQueue -eq $false) { $runnerArgs += '--no-queue' }
        $res = Invoke-MarketResearchRunner $root $runnerArgs
        if ($res.exitCode -eq 0) {
          Update-KnowledgeIndex -RootPath $root | Out-Null
          Send-Json $response $res.payload 200
        } else {
          Send-Json $response $res.payload 400
        }
      }
    }
    elseif ($localPath -eq '/api/model-builder/drafts' -and $method -eq 'GET') {
      $res = Invoke-ModelBuilderRunner $root @('--mode', 'list-drafts')
      Send-Json $response $res.payload $(if ($res.exitCode -eq 0) { 200 } else { 500 })
    }
    elseif ($localPath -eq '/api/model-builder/audit-cases' -and $method -eq 'GET') {
      $res = Invoke-ModelBuilderRunner $root @('--mode', 'audit-cases')
      Send-Json $response $res.payload $(if ($res.exitCode -eq 0) { 200 } else { 500 })
    }
    elseif ($localPath -eq '/api/model-builder/outline' -and $method -eq 'POST') {
      $body = Read-Body $request
      $company = if ($body -and $body.company) { ([string]$body.company).Trim() } else { '' }
      $ticker = if ($body -and $body.ticker) { ([string]$body.ticker).Trim() } else { '' }
      if (-not $company -and -not $ticker) {
        Send-Json $response @{ ok = $false; error = 'invalid_payload'; message = '請輸入公司名稱或股票代號' } 400
      } else {
        $runnerArgs = @('--mode', 'outline')
        if ($company) { $runnerArgs += @('--company', $company) }
        if ($ticker) { $runnerArgs += @('--ticker', $ticker) }
        if ($body.cardId) { $runnerArgs += @('--card-id', ([string]$body.cardId).Trim()) }
        if ($body.thesisId) { $runnerArgs += @('--thesis-id', ([string]$body.thesisId).Trim()) }
        if ($body.primaryMethod) { $runnerArgs += @('--primary-method', ([string]$body.primaryMethod).Trim()) }
        if ($body.secondaryMethod) { $runnerArgs += @('--secondary-method', ([string]$body.secondaryMethod).Trim()) }
        if ($body.crossMethod) { $runnerArgs += @('--cross-method', ([string]$body.crossMethod).Trim()) }
        if ($null -ne $body.marginOfSafety) { $runnerArgs += @('--mos', ([string]$body.marginOfSafety)) }
        if ($body.currency) { $runnerArgs += @('--currency', ([string]$body.currency).Trim()) }
        if ($body.exchange) { $runnerArgs += @('--exchange', ([string]$body.exchange).Trim()) }
        $res = Invoke-ModelBuilderRunner $root $runnerArgs
        Send-Json $response $res.payload $(if ($res.exitCode -eq 0) { 200 } else { 400 })
      }
    }
    elseif ($localPath -eq '/api/model-builder/run' -and $method -eq 'POST') {
      $body = Read-Body $request
      if (-not $body -or -not (Test-IsJsonObject $body.outline)) {
        Send-Json $response @{ ok = $false; error = 'invalid_payload'; message = '必須先提供經人類核准的建模 outline' } 400
      } else {
        $tmpDir = Join-Path $root 'tmp'
        if (-not (Test-Path -LiteralPath $tmpDir)) { New-Item -ItemType Directory -Path $tmpDir -Force | Out-Null }
        $tmpOutline = Join-Path $tmpDir ('mb-outline-' + [Guid]::NewGuid().ToString('N') + '.json')
        try {
          Write-Utf8Text $tmpOutline ($body.outline | ConvertTo-Json -Depth 10)
          $runnerArgs = @('--mode', 'run', '--outline-file', $tmpOutline)
          if ($body.offlineMock -eq $true) { $runnerArgs += '--offline-mock' }
          $res = Invoke-ModelBuilderRunner $root $runnerArgs
          $status = if ($res.exitCode -eq 0) { 200 } elseif ($res.exitCode -eq 10) { 400 } else { 500 }
          Send-Json $response $res.payload $status
        } finally {
          if (Test-Path -LiteralPath $tmpOutline) { Remove-Item -LiteralPath $tmpOutline -Force -ErrorAction SilentlyContinue }
        }
      }
    }
    elseif ($localPath -eq '/api/model-builder/export-xlsx' -and $method -eq 'POST') {
      $body = Read-Body $request
      $draftId = if ($body -and $body.draftId) { ([string]$body.draftId).Trim() } else { '' }
      if (-not $draftId) {
        Send-Json $response @{ ok = $false; error = 'invalid_payload'; message = 'draftId is required' } 400
      } else {
        $res = Invoke-ModelBuilderRunner $root @('--mode', 'export-xlsx', '--draft-id', $draftId)
        Send-Json $response $res.payload $(if ($res.exitCode -eq 0) { 200 } else { 400 })
      }
    }
    elseif ($localPath -eq '/api/model-builder/download-xlsx' -and $method -eq 'GET') {
      $draftId = [string]$request.QueryString['draftId']
      if (-not $draftId -or $draftId -notmatch '^[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}$' -or $draftId.Contains('..')) {
        Send-Json $response @{ ok = $false; error = 'invalid_draft_id'; message = 'Invalid draftId' } 400
      } else {
        $ddir = Join-Path $root ("research\_model_drafts\" + $draftId)
        $xlsx = if (Test-Path -LiteralPath $ddir) { Get-ChildItem -LiteralPath $ddir -Filter '*.xlsx' | Select-Object -First 1 } else { $null }
        if (-not $xlsx) {
          Send-Json $response @{ ok = $false; error = 'not_found'; message = '尚未匯出 .xlsx 試算表，請先點擊匯出' } 404
        } else {
          $bytes = [System.IO.File]::ReadAllBytes($xlsx.FullName)
          $response.StatusCode = 200
          $response.ContentType = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
          $response.Headers.Add('Content-Disposition', 'attachment; filename="' + $xlsx.Name + '"')
          $response.OutputStream.Write($bytes, 0, $bytes.Length)
        }
      }
    }
    elseif ($localPath -eq '/api/model-builder/approve' -and $method -eq 'POST') {
      $body = Read-Body $request
      $draftId = if ($body -and $body.draftId) { ([string]$body.draftId).Trim() } else { '' }
      if (-not $draftId) {
        Send-Json $response @{ ok = $false; error = 'invalid_payload'; message = 'draftId is required' } 400
      } else {
        $runnerArgs = @('--mode', 'approve', '--draft-id', $draftId)
        if ($body.applyThesis -eq $true) { $runnerArgs += '--apply-thesis' }
        $res = Invoke-ModelBuilderRunner $root $runnerArgs
        Send-Json $response $res.payload $(if ($res.exitCode -eq 0) { 200 } else { 400 })
      }
    }
    elseif ($localPath -eq '/api/queue-screen/run' -and $method -eq 'POST') {
      $body = Read-Body $request
      $topicText = if ($body -and $body.topic) { ([string]$body.topic).Trim() } else { '' }
      if (-not $topicText) {
        Send-Json $response @{ ok = $false; error = 'missing_topic'; message = 'topic is required' } 400
      } else {
        $res = Invoke-QueueScreenRunner $root @('--topic', $topicText)
        $status = if ($res.exitCode -eq 0) { 200 } elseif ($res.exitCode -eq 10) { 400 } else { 500 }
        Send-Json $response $res.payload $status
      }
    }
    elseif ($localPath -eq '/api/today-verify/check' -and $method -eq 'POST') {
      $body = Read-Body $request
      $id = if ($body -and $body.id) { ([string]$body.id).Trim() } else { '' }
      if (-not $id) {
        Send-Json $response @{ ok = $false; error = 'invalid_payload'; message = 'id is required' } 400
      } else {
        $res = Invoke-TodayVerifyRunner $root @('check', '--id', $id)
        $status = if ($res.exitCode -eq 0) { 200 } elseif ($res.exitCode -eq 10) { 400 } else { 500 }
        Send-Json $response $res.payload $status
      }
    }
    elseif ($localPath -eq '/api/today-verify/watch' -and $method -eq 'POST') {
      $body = Read-Body $request
      $id = if ($body -and $body.id) { ([string]$body.id).Trim() } else { '' }
      if (-not $id) {
        Send-Json $response @{ ok = $false; error = 'invalid_payload'; message = 'id is required' } 400
      } else {
        $res = Invoke-TodayVerifyRunner $root @('watch', '--id', $id)
        $status = if ($res.exitCode -eq 0) { 200 } elseif ($res.exitCode -eq 10) { 400 } else { 500 }
        Send-Json $response $res.payload $status
      }
    }
    elseif ($localPath -eq '/api/earnings-review/drafts' -and $method -eq 'GET') {
      $res = Invoke-EarningsReviewRunner $root @('--mode', 'list-drafts')
      Send-Json $response $res.payload $(if ($res.exitCode -eq 0) { 200 } else { 500 })
    }
    elseif ($localPath -eq '/api/earnings-review/outline' -and $method -eq 'POST') {
      $body = Read-Body $request
      $caseId = if ($body -and $body.caseId) { ([string]$body.caseId).Trim() } else { '' }
      $period = if ($body -and $body.period) { ([string]$body.period).Trim() } else { '' }
      if (-not $caseId -or -not $period) {
        Send-Json $response @{ ok = $false; error = 'invalid_payload'; message = '請選擇既有 Investment Case 並輸入財報季度（例如 2026Q4）' } 400
      } else {
        $res = Invoke-EarningsReviewRunner $root @('--mode', 'outline', '--case-id', $caseId, '--period', $period)
        Send-Json $response $res.payload $(if ($res.exitCode -eq 0) { 200 } else { 400 })
      }
    }
    elseif ($localPath -eq '/api/earnings-review/run' -and $method -eq 'POST') {
      $body = Read-Body $request
      if (-not $body -or -not (Test-IsJsonObject $body.outline)) {
        Send-Json $response @{ ok = $false; error = 'invalid_payload'; message = '必須先提供經人類核准的覆盤 outline' } 400
      } else {
        $tmpDir = Join-Path $root 'tmp'
        if (-not (Test-Path -LiteralPath $tmpDir)) { New-Item -ItemType Directory -Path $tmpDir -Force | Out-Null }
        $tmpOutline = Join-Path $tmpDir ('er-outline-' + [Guid]::NewGuid().ToString('N') + '.json')
        $tmpTranscript = $null
        try {
          Write-Utf8Text $tmpOutline ($body.outline | ConvertTo-Json -Depth 10)
          $runnerArgs = @('--mode', 'run', '--outline-file', $tmpOutline)
          if ($body.transcriptText -and -not [string]::IsNullOrWhiteSpace([string]$body.transcriptText)) {
            $tmpTranscript = Join-Path $tmpDir ('er-transcript-' + [Guid]::NewGuid().ToString('N') + '.txt')
            Write-Utf8Text $tmpTranscript ([string]$body.transcriptText)
            $runnerArgs += @('--transcript-file', $tmpTranscript)
          }
          if ($body.offlineMock -eq $true) { $runnerArgs += '--offline-mock' }
          $res = Invoke-EarningsReviewRunner $root $runnerArgs
          $status = if ($res.exitCode -eq 0) { 200 } elseif ($res.exitCode -eq 10) { 400 } else { 500 }
          Send-Json $response $res.payload $status
        } finally {
          if (Test-Path -LiteralPath $tmpOutline) { Remove-Item -LiteralPath $tmpOutline -Force -ErrorAction SilentlyContinue }
          if ($tmpTranscript -and (Test-Path -LiteralPath $tmpTranscript)) { Remove-Item -LiteralPath $tmpTranscript -Force -ErrorAction SilentlyContinue }
        }
      }
    }
    elseif ($localPath -eq '/api/earnings-review/approve' -and $method -eq 'POST') {
      $body = Read-Body $request
      $draftId = if ($body -and $body.draftId) { ([string]$body.draftId).Trim() } else { '' }
      if (-not $draftId) {
        Send-Json $response @{ ok = $false; error = 'invalid_payload'; message = 'draftId is required' } 400
      } else {
        $runnerArgs = @('--mode', 'approve', '--draft-id', $draftId)
        if ($body.applyCase -eq $true) { $runnerArgs += '--apply-case' }
        $res = Invoke-EarningsReviewRunner $root $runnerArgs
        Send-Json $response $res.payload $(if ($res.exitCode -eq 0) { 200 } else { 400 })
      }
    }
    elseif ($localPath -eq '/api/earnings-review/preview' -and $method -eq 'POST') {
      $body = Read-Body $request
      $caseId = if ($body -and $body.caseId) { ([string]$body.caseId).Trim() } else { '' }
      $period = if ($body -and $body.period) { ([string]$body.period).Trim() } else { '' }
      if (-not $caseId -or -not $period) {
        Send-Json $response @{ ok = $false; error = 'invalid_payload'; message = '請選擇既有 Investment Case 並輸入財報季度（例如 2026Q4）' } 400
      } else {
        $runnerArgs = @('--mode', 'preview', '--case-id', $caseId, '--period', $period)
        if ($body.offlineMock -eq $true) { $runnerArgs += '--offline-mock' }
        $res = Invoke-EarningsReviewRunner $root $runnerArgs
        $status = if ($res.exitCode -eq 0) { 200 } elseif ($res.exitCode -eq 10) { 400 } else { 500 }
        Send-Json $response $res.payload $status
      }
    }
    elseif ($localPath -eq '/api/decision-memo/run' -and $method -eq 'POST') {
      $body = Read-Body $request
      $caseId = if ($body -and $body.caseId) { ([string]$body.caseId).Trim() } else { '' }
      if (-not $caseId) {
        Send-Json $response @{ ok = $false; error = 'invalid_payload'; message = '請指定要總檢的 Investment Case ID' } 400
      } else {
        $runnerArgs = @('--case-id', $caseId)
        if ($body.offlineMock -eq $true) { $runnerArgs += '--offline-mock' }
        $res = Invoke-DecisionMemoRunner $root $runnerArgs
        $status = if ($res.exitCode -eq 0) { 200 } elseif ($res.exitCode -eq 10) { 400 } else { 500 }
        Send-Json $response $res.payload $status
      }
    }
    elseif ($localPath -match '^/api/research/(.+)$' -and $method -eq 'POST') {
      $id = [Uri]::UnescapeDataString($Matches[1])
      if ([string]::IsNullOrWhiteSpace($id) -or $id -match '[\\/]' -or $id -eq '.' -or $id -eq '..') {
        Send-Json $response @{ error = 'missing_research'; message = 'Invalid research id' } 400
      } else {
        $dir = Join-Path $root ("research\" + $id)
        $body = Read-Body $request

        if (-not (Test-Path $dir)) {
          New-Item -ItemType Directory -Path $dir -Force | Out-Null
          $card = if ($body.card) { $body.card } else {
            [PSCustomObject]@{
              id = $id; title = $id; summary = ''; investmentThesis = ''
              questions = @(); reason = 'Unknown'; tags = @(); related = @()
              status = 'researching'; updated = (Get-Date -Format 'yyyy-MM-dd')
            }
          }
          $card | ConvertTo-Json -Depth 10 | Set-Content (Join-Path $dir 'card.json') -Encoding UTF8
          '[]' | Set-Content (Join-Path $dir 'notes.json') -Encoding UTF8
          '[]' | Set-Content (Join-Path $dir 'timeline.json') -Encoding UTF8
          '[]' | Set-Content (Join-Path $dir 'sources.json') -Encoding UTF8
          Update-KnowledgeIndex -RootPath $root | Out-Null
          Send-Json $response @{ created = $true; updated = $false; id = $id }
        } else {
          $noteText = $null
          if ($body -and $body.PSObject.Properties.Name -contains 'appendNote' -and $body.appendNote) {
            $noteText = [string]$body.appendNote
          } elseif ($body -and $body.note) {
            if ($body.note -is [string]) { $noteText = [string]$body.note }
            elseif ($body.note.PSObject.Properties.Name -contains 'text') { $noteText = [string]$body.note.text }
          }
          $noteText = if ($null -eq $noteText) { '' } else { $noteText.Trim() }
          $questionText = ''
          if ($body -and $body.PSObject.Properties.Name -contains 'question' -and $body.question) {
            $questionText = ([string]$body.question).Trim()
          }
          $hasThesisId = $body -and (Test-HasJsonProperty $body 'thesisId')
          $incomingThesisId = $null
          if ($hasThesisId) {
            $incomingThesisId = if ($null -eq $body.thesisId) { '' } else { ([string]$body.thesisId).Trim() }
          }
          $hasConclusion = $body -and (Test-HasJsonProperty $body 'researchConclusion')

          if ($hasConclusion -and ($hasThesisId -or $noteText)) {
            Send-Json $response @{ error = 'invalid_payload'; message = 'send researchConclusion or appendNote/thesisId, not both' } 400
          } elseif ($hasConclusion) {
            try {
              $saved = Save-ResearchConclusion $root $id $body.researchConclusion
              if (-not $saved.ok) {
                Send-Json $response @{ error = $saved.error; message = $saved.message } 400
              } else {
                Send-Json $response @{
                  created = $false
                  updated = $true
                  id = $id
                  asOf = $saved.asOf
                  historyCount = $saved.historyCount
                }
              }
            } catch {
              Send-Json $response @{ error = 'persistence_failure'; message = $_.Exception.Message } 500
            }
          } elseif ($hasThesisId -and $noteText) {
            Send-Json $response @{ error = 'invalid_payload'; message = 'send thesisId or appendNote, not both' } 400
          } elseif ($hasThesisId) {
            if (-not (Test-ValidThesisId $incomingThesisId)) {
              Send-Json $response @{ error = 'invalid_payload'; message = 'thesisId is invalid' } 400
            } elseif (-not (Read-ThesisFile $root $incomingThesisId)) {
              Send-Json $response @{ error = 'invalid_payload'; message = 'thesisId does not match an existing Thesis' } 400
            } else {
              Set-CardThesisId $root $id $incomingThesisId | Out-Null
              Add-ThesisLinkedResearch $root $incomingThesisId $id | Out-Null
              $writtenCard = Read-Utf8Json (Join-Path $dir 'card.json')
              $writtenThesis = Read-ThesisFile $root $incomingThesisId
              Send-Json $response @{
                created = $false
                updated = $true
                id = $id
                thesisId = (Get-CardThesisId $writtenCard)
                thesisStatus = [string]$writtenThesis.status
              }
            }
          } elseif (-not $noteText) {
            Send-Json $response @{ error = 'invalid_payload'; message = 'appendNote/note text is required for update' } 400
          } else {
            try {
              Add-ResearchNoteAndQuestion $root $id $noteText $questionText
              Send-Json $response @{ created = $false; updated = $true; id = $id }
            } catch {
              Send-Json $response @{ error = 'persistence_failure'; message = $_.Exception.Message } 500
            }
          }
        }
      }
    }
    else {
      if ($localPath -eq '/') { $localPath = '/index.html' }
      $filePath = Join-Path $root ($localPath.TrimStart('/').Replace('/', '\'))
      if (Test-Path $filePath -PathType Leaf) {
        $bytes = [System.IO.File]::ReadAllBytes($filePath)
        $ext = [System.IO.Path]::GetExtension($filePath).ToLower()
        $contentType = switch ($ext) {
          '.html' { 'text/html; charset=utf-8' }
          '.css'  { 'text/css' }
          '.js'   { 'application/javascript' }
          '.json' { 'application/json' }
          default { 'application/octet-stream' }
        }
        $response.ContentType = $contentType
        if ($ext -eq '.html' -or $ext -eq '.js') {
          $response.Headers.Add('Cache-Control', 'no-cache')
        }
        $response.OutputStream.Write($bytes, 0, $bytes.Length)
      } else {
        $response.StatusCode = 404
        $msg = [System.Text.Encoding]::UTF8.GetBytes('Not Found')
        $response.OutputStream.Write($msg, 0, $msg.Length)
      }
    }
  } catch {
    $response.StatusCode = 500
    $msg = [System.Text.Encoding]::UTF8.GetBytes($_.Exception.Message)
    $response.OutputStream.Write($msg, 0, $msg.Length)
  }

  $response.Close()
}
