# Investor Twin — One-shot AI Morning Brief (Rev A8) runner.
# Uses local GEMINI_API_KEY (from environment or C:\InvestorTwin\.env.local).
param(
  [string]$RootPath,
  [string]$PythonPath,
  [string]$Model
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = 'utf-8'

if (-not $RootPath) {
  $RootPath = Split-Path -Parent $PSScriptRoot
}
$RootPath = [System.IO.Path]::GetFullPath($RootPath)
$AiScript = Join-Path $PSScriptRoot 'generate-morning-brief-ai.py'

if (-not $PythonPath) {
  $candidates = @(
    $env:INVESTORTWIN_PYTHON,
    'C:\Users\Vince\AppData\Local\Python\pythoncore-3.14-64\python.exe',
    'C:\Users\Vince\AppData\Local\Python\bin\python.exe'
  ) | Where-Object { $_ -and (Test-Path -LiteralPath $_) }
  $PythonPath = $candidates | Select-Object -First 1
}
if (-not $PythonPath) {
  $cmd = Get-Command python -ErrorAction SilentlyContinue
  if ($cmd) { $PythonPath = $cmd.Source }
}
if (-not $PythonPath) {
  throw '找不到 Python 執行檔，請以 -PythonPath 指定路徑。'
}

$argsList = @($AiScript, '--root', $RootPath)
if ($Model) {
  $argsList += @('--model', $Model)
}

& $PythonPath @argsList
exit $LASTEXITCODE
