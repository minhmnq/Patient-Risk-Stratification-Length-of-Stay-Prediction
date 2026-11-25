param([switch]$SkipDelivery)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$projectPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $projectPython)) {
    throw 'Missing .venv. Follow the installation instructions in README.md first.'
}
Push-Location -LiteralPath $projectRoot
try {
    if (-not $SkipDelivery) {
        & $projectPython -X utf8 -c 'import nbformat, nbclient, ipykernel'
        if ($LASTEXITCODE -ne 0) { throw 'Install requirements-notebooks-lock.txt before building delivery, or use -SkipDelivery.' }
    }
    & $projectPython -m patient_risk.cli download
    if ($LASTEXITCODE -ne 0) { throw 'Dataset download/verification failed.' }
    & $projectPython -m pytest -q
    if ($LASTEXITCODE -ne 0) { throw 'Methodology tests failed.' }
    & $projectPython -u -m patient_risk.cli all
    if ($LASTEXITCODE -ne 0) { throw 'Experiment failed. See reports/runs/<run_id>/status.json; rerun to resume.' }
    $completedRun = (Get-Content -LiteralPath (Join-Path $projectRoot 'reports\LATEST.txt') -Raw).Trim()
    if ($SkipDelivery) {
        & $projectPython -X utf8 -u scripts/build_delivery.py --run-id $completedRun --tables-only
        if ($LASTEXITCODE -ne 0) { throw 'Cohort audit or development comparisons failed.' }
    } else {
        & $projectPython -X utf8 -u scripts/build_delivery.py --run-id $completedRun --execute-notebooks
        if ($LASTEXITCODE -ne 0) { throw 'Delivery failed. The completed experiment is retained; rerun the delivery command.' }
    }
} finally {
    Pop-Location
}
