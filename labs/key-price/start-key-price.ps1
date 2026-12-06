param(
  [int]$Port = 8777,
  [string]$BindHost = '0.0.0.0'
)

$ErrorActionPreference = 'Stop'
$labDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$serverPy = Join-Path $labDir 'server.py'

function Resolve-PythonExe {
  $candidates = @(
    (Join-Path $env:LOCALAPPDATA 'Python\pythoncore-3.14-64\python.exe'),
    (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe'),
    (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'),
    (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311\python.exe')
  )
  foreach ($c in $candidates) {
    if ($c -and (Test-Path -LiteralPath $c)) { return $c }
  }
  $cmd = Get-Command python -ErrorAction SilentlyContinue
  if ($cmd -and $cmd.Source -notlike '*WindowsApps*') { return $cmd.Source }
  throw '找不到本機 Python 執行檔，請確認 Python 已安裝。'
}

$pyExe = Resolve-PythonExe
Write-Host "Starting Key Price Lab (PL-03 Standalone)..." -ForegroundColor Cyan
Write-Host "  Local URL     : http://localhost:$Port/" -ForegroundColor Green
Write-Host "  Tailscale URL : http://<your-tailscale-host>:$Port/" -ForegroundColor Green
Write-Host "  Press Ctrl+C to stop." -ForegroundColor DarkGray

& $pyExe $serverPy --host $BindHost --port $Port
