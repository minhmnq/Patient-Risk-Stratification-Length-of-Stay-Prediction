param([int]$Port = 8765)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$projectPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $projectPython)) { throw 'Missing .venv. Install the project environment first.' }
Push-Location -LiteralPath $projectRoot
try {
    & $projectPython -X utf8 -u -m patient_risk.serving.app --port $Port
    if ($LASTEXITCODE -ne 0) { throw 'Demo server failed. Read the error above.' }
} finally {
    Pop-Location
}
