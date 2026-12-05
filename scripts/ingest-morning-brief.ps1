param(
  [Parameter(Mandatory = $true)]
  [string]$InputPath,
  [string]$RootPath,
  [switch]$RunTests
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = 'utf-8'

if (-not $RootPath) {
  $RootPath = Split-Path -Parent $PSScriptRoot
}
$InputPath = [System.IO.Path]::GetFullPath($InputPath)
$RootPath = [System.IO.Path]::GetFullPath($RootPath)

if (-not (Test-Path -LiteralPath $InputPath)) {
  throw "Input file not found: $InputPath"
}

$Utf8 = New-Object System.Text.UTF8Encoding $false
$py = Join-Path $env:TEMP ('InvestorTwin-ingest-brief-' + [guid]::NewGuid().ToString('N') + '.py')
[System.IO.File]::WriteAllText($py, @'
import datetime, json, os, re, shutil, sys

REQUIRED = [
    "date",
    "executiveSummary",
    "macroDecisionLens",
    "marketTemperature",
    "globalMarketAndNews",
    "taiwanMarketAndNews",
    "aiIndustryHighlights",
    "upcomingEvents",
    "today3Things",
    "opportunityRadar",
]
DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")

def fail(errors):
    sys.stderr.write("INGEST_FAIL\n" + "\n".join(errors) + "\n")
    raise SystemExit(2)

def load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception as exc:
        fail(["input JSON is not valid: " + str(exc)])

def valid_date(value):
    if not isinstance(value, str):
        return False
    matched = DATE_RE.match(value.strip())
    if not matched:
        return False
    year, month, day = map(int, matched.groups())
    try:
        datetime.date(year, month, day)
    except ValueError:
        return False
    return True

def card_exists(root, research_id):
    if not research_id:
        return False
    if any(part in research_id for part in ("\\", "/", "..")):
        return False
    return os.path.isfile(os.path.join(root, "research", research_id, "card.json"))

def link_id(item):
    if item is None:
        return None
    if isinstance(item, str):
        return item.strip() or None
    if not isinstance(item, dict):
        return None
    raw = item.get("researchId")
    if raw is None:
        raw = item.get("cardRef")
    text = str(raw).strip() if raw is not None else ""
    return text or None

def sanitize_item(root, item):
    if not isinstance(item, dict):
        return item
    out = {key: value for key, value in item.items() if key != "cardRef"}
    rid = link_id(item)
    out["researchId"] = rid if card_exists(root, rid) else None
    return out

def sanitize_group(root, raw):
    if not isinstance(raw, dict):
        fail(["news group must be an object with summary and items"])
    items = raw.get("items")
    if not isinstance(items, list):
        fail(["news group items must be an array"])
    return {
        "summary": None if raw.get("summary") is None else str(raw.get("summary")),
        "items": [sanitize_item(root, item) for item in items],
    }

def sanitize_radar(root, raw):
    if not isinstance(raw, list):
        fail(["opportunityRadar must be an array"])
    kept = []
    for item in raw:
        if isinstance(item, str):
            rid = item.strip()
            if card_exists(root, rid):
                kept.append(rid)
            continue
        if isinstance(item, dict):
            cleaned = sanitize_item(root, item)
            rid = cleaned.get("researchId")
            if rid:
                kept.append(rid)
    return kept

root, input_path = sys.argv[1], sys.argv[2]
raw = load_json(input_path)
if not isinstance(raw, dict):
    fail(["input must be a JSON object"])
if "brief" in raw and isinstance(raw.get("brief"), dict) and "date" not in raw:
    raw = raw["brief"]

errors = []
for key in REQUIRED:
    if key not in raw:
        errors.append("missing canonical field: " + key)
date = raw.get("date")
if not valid_date(date):
    errors.append("date must be YYYY-MM-DD from the input Brief")
if not (raw.get("executiveSummary") or raw.get("summary")):
    errors.append("executiveSummary/summary is required")
if not isinstance(raw.get("macroDecisionLens"), list):
    errors.append("macroDecisionLens must be an array")
if not isinstance(raw.get("marketTemperature"), dict):
    errors.append("marketTemperature must be an object")
if not isinstance(raw.get("aiIndustryHighlights"), list):
    errors.append("aiIndustryHighlights must be an array")
if not isinstance(raw.get("upcomingEvents"), list):
    errors.append("upcomingEvents must be an array")
if not isinstance(raw.get("today3Things"), list):
    errors.append("today3Things must be an array")
if errors:
    fail(errors)

canonical = {
    "date": str(date).strip(),
    "executiveSummary": str(raw.get("executiveSummary") or raw.get("summary")),
    "macroDecisionLens": raw.get("macroDecisionLens"),
    "marketTemperature": raw.get("marketTemperature"),
    "globalMarketAndNews": sanitize_group(root, raw.get("globalMarketAndNews")),
    "taiwanMarketAndNews": sanitize_group(root, raw.get("taiwanMarketAndNews")),
    "aiIndustryHighlights": [sanitize_item(root, item) for item in raw.get("aiIndustryHighlights")],
    "upcomingEvents": [sanitize_item(root, item) for item in raw.get("upcomingEvents")],
    "today3Things": [sanitize_item(root, item) for item in raw.get("today3Things")],
    "opportunityRadar": sanitize_radar(root, raw.get("opportunityRadar")),
    "opportunityRadarException": raw.get("opportunityRadarException") is True,
}

dest = os.path.join(root, "data", "morning-brief.json")
backup = os.path.join(root, "data", "morning-brief.backup.json")
os.makedirs(os.path.dirname(dest), exist_ok=True)
if os.path.isfile(dest):
    shutil.copy2(dest, backup)
with open(dest, "w", encoding="utf-8", newline="\n") as f:
    json.dump(canonical, f, ensure_ascii=False, indent=2)
    f.write("\n")
print("INGEST_OK")
print("date=" + canonical["date"])
print("dest=" + dest)
print("backup=" + (backup if os.path.isfile(backup) else ""))
'@, $Utf8)

try {
  $prev = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  $output = & python $py $RootPath $InputPath 2>&1
  $exitCode = $LASTEXITCODE
  $ErrorActionPreference = $prev
  $text = ($output | ForEach-Object { "$_" }) -join "`n"
  Write-Output $text
  if ($exitCode -ne 0) {
    exit $exitCode
  }
}
finally {
  Remove-Item -LiteralPath $py -Force -ErrorAction SilentlyContinue
}

if ($RunTests) {
  $tests = @(
    'tests\012-a-morning-brief.ps1',
    'tests\012-b-today-workbench.ps1',
    'tests\012-c-daily-brief.ps1'
  )
  foreach ($rel in $tests) {
    $path = Join-Path $RootPath $rel
    Write-Output ("RUNNING " + $rel)
    & powershell -NoProfile -ExecutionPolicy Bypass -File $path
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  }
}

exit 0
