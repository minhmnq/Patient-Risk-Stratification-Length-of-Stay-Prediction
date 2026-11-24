$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path -LiteralPath (Split-Path -Parent $PSScriptRoot)).Path
$sharingFile = Join-Path $projectRoot 'artifacts\public-sharing.json'
if (-not (Test-Path -LiteralPath $sharingFile)) { Write-Output 'No sharing session is recorded.'; exit 0 }
$state = Get-Content -LiteralPath $sharingFile -Raw | ConvertFrom-Json
$expectedExecutable = (Resolve-Path -LiteralPath (Join-Path $projectRoot 'artifacts\tools\cloudflared.exe')).Path
$tunnelProcess = Get-Process -Id ([int]$state.tunnel_pid) -ErrorAction SilentlyContinue
if ($tunnelProcess) {
    if (-not [string]::Equals($tunnelProcess.Path, $expectedExecutable, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw 'Recorded PID belongs to a different executable. No process was stopped.'
    }
    Stop-Process -Id $tunnelProcess.Id -ErrorAction Stop
}
$state.public_origin = $null
[System.IO.File]::WriteAllText($sharingFile, ($state | ConvertTo-Json), [System.Text.UTF8Encoding]::new($false))
Write-Output 'Public sharing stopped. The local application can still be used.'
