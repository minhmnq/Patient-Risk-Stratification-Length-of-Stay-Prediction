$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$originalPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
$experimentPython = Join-Path $projectRoot '.venv-pretrained\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $originalPython)) { throw 'Install the locked study environment from README first.' }
if (-not (Test-Path -LiteralPath $experimentPython)) {
    & $originalPython -m venv .venv-pretrained
    if ($LASTEXITCODE -ne 0) { throw 'Could not create pretrained environment.' }
}
# Reuse frozen study dependencies without installing into the study environment.
$overlay = @((Join-Path $projectRoot '.venv\Lib\site-packages'), (Join-Path $projectRoot 'src'))
Set-Content -LiteralPath (Join-Path $projectRoot '.venv-pretrained\Lib\site-packages\patient_risk_runtime.pth') -Value $overlay -Encoding utf8
$env:PIP_CACHE_DIR = Join-Path $projectRoot 'artifacts\pip-cache'
& $experimentPython -m pip install 'torch==2.15.0+cpu' --index-url https://download.pytorch.org/whl/cpu --progress-bar off
if ($LASTEXITCODE -ne 0) { throw 'PyTorch installation failed.' }
& $experimentPython -m pip install -r requirements-pretrained-lock.txt --progress-bar off
if ($LASTEXITCODE -ne 0) { throw 'Model package installation failed.' }
& $experimentPython -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency check failed.' }
& $originalPython -X utf8 -u scripts/download_pretrained.py --model tabicl
if ($LASTEXITCODE -ne 0) { throw 'TabICL checkpoint download failed.' }
& $originalPython -X utf8 -u scripts/download_pretrained.py --model tabpfn_v2_classifier
if ($LASTEXITCODE -ne 0) { throw 'TabPFN classifier checkpoint download failed.' }
& $originalPython -X utf8 -u scripts/download_pretrained.py --model tabpfn_v2_regressor
if ($LASTEXITCODE -ne 0) { throw 'TabPFN regressor checkpoint download failed.' }
Write-Host 'Pretrained environment ready. Run scripts/run_pretrained.ps1.'
