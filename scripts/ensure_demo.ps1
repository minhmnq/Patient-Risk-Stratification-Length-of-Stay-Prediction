param([ValidateRange(1, 65535)][int]$Port = 8765)

$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path -LiteralPath (Split-Path -Parent $PSScriptRoot)).Path
$projectPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
$demoUrl = "http://127.0.0.1:$Port"

function Get-DemoHealth {
    try {
        $response = Invoke-WebRequest -Uri "$demoUrl/api/health" -TimeoutSec 2 -UseBasicParsing
        $health = $response.Content | ConvertFrom-Json
        if ($health.ready -eq $true -and $health.base_run -eq 'fd45891cfdd2') { return $health }
    } catch {
        return $null
    }
    return $null
}

if (Get-DemoHealth) {
    Write-Output "READY: $demoUrl (already running)"
    exit 0
}
if (-not (Test-Path -LiteralPath $projectPython)) { throw 'Missing project .venv.' }
$logDirectory = Join-Path $projectRoot 'artifacts'
New-Item -ItemType Directory -Path $logDirectory -Force | Out-Null
$standardLog = Join-Path $logDirectory "demo-server-$Port.stdout.log"
$errorLog = Join-Path $logDirectory "demo-server-$Port.stderr.log"
$demoProcess = Start-Process -FilePath $projectPython `
    -ArgumentList @('-X', 'utf8', '-u', '-m', 'patient_risk.serving.app', '--port', $Port.ToString()) `
    -WorkingDirectory $projectRoot -WindowStyle Hidden `
    -RedirectStandardOutput $standardLog -RedirectStandardError $errorLog -PassThru

for ($attempt = 0; $attempt -lt 30; $attempt++) {
    if (Get-DemoHealth) {
        Set-Content -LiteralPath (Join-Path $logDirectory "demo-server-$Port.pid") -Value $demoProcess.Id
        Write-Output "READY: $demoUrl (background PID $($demoProcess.Id))"
        exit 0
    }
    $demoProcess.Refresh()
    if ($demoProcess.HasExited) {
        $details = Get-Content -LiteralPath $errorLog -Tail 15 -ErrorAction SilentlyContinue
        throw "Demo stopped during startup: $details"
    }
    Start-Sleep -Milliseconds 500
}
throw "Demo did not become ready. Check $errorLog"
