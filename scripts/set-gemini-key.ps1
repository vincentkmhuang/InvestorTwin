# Investor Twin — Save local GEMINI_API_KEY to C:\InvestorTwin\.env.local (gitignored)
param(
  [string]$ApiKey,
  [string]$Model = 'gemini-3.8-flash'
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$RootPath = Split-Path -Parent $PSScriptRoot
$EnvPath = Join-Path $RootPath '.env.local'

if (-not $ApiKey) {
  $ApiKey = Read-Host '請貼上你的 Gemini API Key（只會存於本機 .env.local，不會上傳）'
}
$ApiKey = [string]$ApiKey
$ApiKey = $ApiKey.Trim()
if (-not $ApiKey) {
  throw '未輸入 API Key，已取消。'
}

$Utf8NoBom = New-Object System.Text.UTF8Encoding $false
$content = @(
  '# Investor Twin local-only Gemini config (gitignored)'
  ('GEMINI_API_KEY=' + $ApiKey)
  ('GEMINI_MODEL=' + $Model)
) -join "`n"
[System.IO.File]::WriteAllText($EnvPath, $content + "`n", $Utf8NoBom)

Write-Host "已儲存至 $EnvPath（已設定 .gitignore 保護，不會上傳 Git）。" -ForegroundColor Green
Write-Host "接著你可以執行 .\scripts\run-morning-brief-ai.ps1 立即試跑一份今日 Rev A8 晨報。" -ForegroundColor Cyan
