param([string[]]$Config = @('configs/pretrained_pilot.json', 'configs/pretrained_full.json'))
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
$experimentPython = Join-Path $projectRoot '.venv-pretrained\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $experimentPython)) { throw 'Run scripts/setup_pretrained.ps1 first.' }
$arguments = @('-X', 'utf8', '-u', 'scripts/pretrained_queue.py')
foreach ($item in $Config) { $arguments += @('--config', $item) }
& $python @arguments
exit $LASTEXITCODE
