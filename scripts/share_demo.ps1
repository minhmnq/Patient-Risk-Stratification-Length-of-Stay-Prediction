param([ValidateRange(1, 65535)][int]$Port = 8766)

$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path -LiteralPath (Split-Path -Parent $PSScriptRoot)).Path
$artifactDirectory = Join-Path $projectRoot 'artifacts'
$pythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'
$tunnelPath = Join-Path $artifactDirectory 'tools\cloudflared.exe'
$sharingFile = Join-Path $artifactDirectory 'public-sharing.json'
$localUrl = "http://127.0.0.1:$Port"
$expectedToolHash = '555b46c85582461d189cac30d14ad05480d612613801be9f110b8ce08c5b2113'

if (-not (Test-Path -LiteralPath $pythonPath)) { throw 'Missing .venv.' }
if (-not (Test-Path -LiteralPath $tunnelPath)) { throw 'Missing official cloudflared binary in artifacts/tools/.' }
if ((Get-FileHash -LiteralPath $tunnelPath -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expectedToolHash) {
    throw 'cloudflared binary differs from the reviewed official 2026.11.2 checksum.'
}
if (Test-Path -LiteralPath $sharingFile) {
    $existing = Get-Content -LiteralPath $sharingFile -Raw | ConvertFrom-Json
    try {
        $response = Invoke-WebRequest -Uri "$($existing.public_origin)/api/health" -TimeoutSec 5 -UseBasicParsing
        if (($response.Content | ConvertFrom-Json).ready -eq $true) {
            Write-Output "PUBLIC_URL: $($existing.public_origin)"
            exit 0
        }
    } catch { }
}

$localReady = $false
try {
    $response = Invoke-WebRequest -Uri "$localUrl/api/health" -TimeoutSec 2 -UseBasicParsing
    $localReady = ($response.Content | ConvertFrom-Json).ready -eq $true
} catch { }
$serverProcess = $null
if (-not $localReady) {
    $serverProcess = Start-Process -FilePath $pythonPath -WindowStyle Hidden -PassThru `
        -ArgumentList @('-X', 'utf8', '-u', '-m', 'patient_risk.serving.app', '--port', $Port.ToString(), '--public-origin-file', ('"{0}"' -f $sharingFile)) `
        -WorkingDirectory $projectRoot `
        -RedirectStandardOutput (Join-Path $artifactDirectory "shared-demo-$Port.stdout.log") `
        -RedirectStandardError (Join-Path $artifactDirectory "shared-demo-$Port.stderr.log")
    for ($attempt = 0; $attempt -lt 25; $attempt++) {
        try {
            $response = Invoke-WebRequest -Uri "$localUrl/api/health" -TimeoutSec 2 -UseBasicParsing
            $localReady = ($response.Content | ConvertFrom-Json).ready -eq $true
            if ($localReady) { break }
        } catch { }
        $serverProcess.Refresh()
        if ($serverProcess.HasExited) { throw 'Shared app stopped during startup. Inspect artifacts/shared-demo logs.' }
        Start-Sleep -Milliseconds 500
    }
}
if (-not $localReady) { throw 'Shared app is not ready.' }

$tunnelOut = Join-Path $artifactDirectory 'public-tunnel.stdout.log'
$tunnelError = Join-Path $artifactDirectory 'public-tunnel.stderr.log'
$tunnelProcess = Start-Process -FilePath $tunnelPath -WindowStyle Hidden -PassThru `
    -ArgumentList @('tunnel', '--url', $localUrl, '--no-autoupdate', '--protocol', 'http2') `
    -WorkingDirectory $projectRoot -RedirectStandardOutput $tunnelOut -RedirectStandardError $tunnelError

for ($attempt = 0; $attempt -lt 45; $attempt++) {
    $logs = (Get-Content -LiteralPath $tunnelOut -Raw -ErrorAction SilentlyContinue) +
            (Get-Content -LiteralPath $tunnelError -Raw -ErrorAction SilentlyContinue)
    $match = [regex]::Match([string]$logs, 'https://[a-z0-9-]+\.trycloudflare\.com')
    if ($match.Success) {
        $state = [ordered]@{public_origin=$match.Value; local_port=$Port; tunnel_pid=$tunnelProcess.Id;
            server_pid=$(if ($serverProcess) {$serverProcess.Id} else {$null}); tool_version='2026.11.2';
            tool_sha256=$expectedToolHash; app_code_sha256=(Get-FileHash -LiteralPath (Join-Path $projectRoot 'src\patient_risk\serving\app.py') -Algorithm SHA256).Hash.ToLowerInvariant()}
        [System.IO.File]::WriteAllText($sharingFile, ($state | ConvertTo-Json), [System.Text.UTF8Encoding]::new($false))
        Write-Output "PUBLIC_URL: $($match.Value)"
        Write-Output 'Sharing state saved in artifacts/public-sharing.json. Keep this PC connected to the Internet.'
        exit 0
    }
    $tunnelProcess.Refresh()
    if ($tunnelProcess.HasExited) { throw 'Cloudflare tunnel stopped. Inspect artifacts/public-tunnel.stderr.log.' }
    Start-Sleep -Milliseconds 1000
}
throw 'No public tunnel URL was returned. Inspect artifacts/public-tunnel.stderr.log.'
