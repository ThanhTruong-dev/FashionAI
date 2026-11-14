[CmdletBinding()]
param([switch]$ValidateOnly)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
& (Join-Path $PSScriptRoot 'Restore-FashionAIAssets.ps1') -VerifyOnly

$envFile = Join-Path $root '.env.onboarding'
if (-not (Test-Path -LiteralPath $envFile)) {
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $bytes = New-Object byte[] 32
        $rng.GetBytes($bytes)
        $sql = 'Fa1!' + ([BitConverter]::ToString($bytes).Replace('-', ''))
        $rng.GetBytes($bytes)
        $jwt = [Convert]::ToBase64String($bytes)
        $content = "MSSQL_SA_PASSWORD=$sql`nJWT_SECRET=$jwt`n"
        # CreateNew avoids overwriting secrets if another setup process wins the race.
        $stream = [IO.File]::Open($envFile, [IO.FileMode]::CreateNew)
        try {
            $data = [Text.Encoding]::ASCII.GetBytes($content)
            $stream.Write($data, 0, $data.Length)
        } finally { $stream.Dispose() }
    } finally { $rng.Dispose() }
}

# Ignore unrelated shell overrides and the existing root .env, restoring them afterwards.
$previousSql = $env:MSSQL_SA_PASSWORD
$previousJwt = $env:JWT_SECRET
try {
    $env:MSSQL_SA_PASSWORD = $null
    $env:JWT_SECRET = $null
    foreach ($line in Get-Content -LiteralPath $envFile) {
        if ($line -match '^MSSQL_SA_PASSWORD=(.+)$') { $env:MSSQL_SA_PASSWORD = $Matches[1] }
        if ($line -match '^JWT_SECRET=(.+)$') { $env:JWT_SECRET = $Matches[1] }
    }
    if (-not $env:MSSQL_SA_PASSWORD -or -not $env:JWT_SECRET) { throw 'Invalid .env.onboarding; keep existing SQL password when repairing this file.' }
    $composeArgs = @('compose', '--env-file', $envFile, '-p', 'fashionai-onboarding', '-f', (Join-Path $root 'docker-compose.onboarding.yml'))
    & docker @composeArgs config --quiet
    if ($LASTEXITCODE -ne 0) { throw 'Compose validation failed.' }
    if ($ValidateOnly) { Write-Host 'PASS: assets and Compose configuration validated; no container started.'; return }
    & docker info --format '{{.ServerVersion}}'
    if ($LASTEXITCODE -ne 0) { throw 'Docker Desktop Linux engine is unavailable. Start Docker Desktop and retry.' }
    & docker @composeArgs up -d --build
    if ($LASTEXITCODE -ne 0) { throw 'Startup failed. Read docs/CAI_DAT_VI.md for diagnostics; do not delete database volumes.' }
    Write-Host 'Started separate onboarding stack. Frontend: http://localhost:13000'
    Write-Host 'Run: powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Test-FashionAI.ps1'
} finally {
    $env:MSSQL_SA_PASSWORD = $previousSql
    $env:JWT_SECRET = $previousJwt
}
