param([string]$BaseRun = 'fd45891cfdd2')

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$projectPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
Push-Location -LiteralPath $projectRoot
try {
    & $projectPython -X utf8 -m pytest -q
    if ($LASTEXITCODE -ne 0) { throw 'Tests failed.' }
    & $projectPython -X utf8 -u -m patient_risk.experiments.los --base-run $BaseRun
    if ($LASTEXITCODE -ne 0) { throw 'Development-only LOS refinement failed.' }
    $extensionId = (Get-Content -LiteralPath 'reports/extensions/LOS_LATEST.txt' -Raw).Trim()
    & $projectPython -X utf8 scripts/create_demo_inputs.py
    if ($LASTEXITCODE -ne 0) { throw 'Demo input generation failed.' }
    & $projectPython -X utf8 -m patient_risk.serving.predict --base-run $BaseRun --task los --los-extension $extensionId --input examples/admission.csv --output reports/demo/los_extension.csv
    if ($LASTEXITCODE -ne 0) { throw 'LOS demo failed.' }
    & $projectPython -X utf8 -m patient_risk.serving.predict --base-run $BaseRun --task los --input examples/admission.csv --output reports/demo/los_initial.csv
    if ($LASTEXITCODE -ne 0) { throw 'Initial LOS demo failed.' }
    & $projectPython -X utf8 -m patient_risk.serving.predict --base-run $BaseRun --task readmission --input examples/discharge.csv --output reports/demo/readmission.csv
    if ($LASTEXITCODE -ne 0) { throw 'Readmission demo failed.' }
    & $projectPython -X utf8 -u scripts/build_delivery.py --run-id $BaseRun --los-extension $extensionId --execute-notebooks
    if ($LASTEXITCODE -ne 0) { throw 'Delivery build failed.' }
    & $projectPython -X utf8 scripts/verify_delivery.py --run-id $BaseRun
    if ($LASTEXITCODE -ne 0) { throw 'Delivery verification failed.' }
} finally {
    Pop-Location
}
