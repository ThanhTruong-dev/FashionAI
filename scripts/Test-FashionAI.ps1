[CmdletBinding()]
param([int]$WaitSeconds = 120, [PSCredential]$Credential)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
& (Join-Path $PSScriptRoot 'Restore-FashionAIAssets.ps1') -VerifyOnly
$deadline = (Get-Date).AddSeconds($WaitSeconds)
$checks = @(
    @{ Name = 'Frontend'; Url = 'http://localhost:13000'; Kind = 'html' },
    @{ Name = 'Backend liveness'; Url = 'http://localhost:15000/api/v1/health'; Kind = 'backend' },
    @{ Name = 'AI liveness'; Url = 'http://localhost:18000/health'; Kind = 'ai' },
    @{ Name = 'H&M catalog/images'; Url = 'http://localhost:18000/v1/hm-images-audit'; Kind = 'catalog' }
)
foreach ($check in $checks) {
    do {
        try {
            $response = Invoke-WebRequest -UseBasicParsing -Uri $check.Url -TimeoutSec 10
            if ($response.StatusCode -ne 200) { throw 'HTTP status is not 200.' }
            switch ($check.Kind) {
                'html' { if ($response.Content -notmatch '<html') { throw 'Frontend did not return HTML.' } }
                'backend' { if ($response.Content.Trim() -ne 'Healthy') { throw 'Backend is unhealthy.' } }
                'ai' { if (($response.Content | ConvertFrom-Json).status -ne 'ok') { throw 'AI is unhealthy.' } }
                'catalog' {
                    $audit = $response.Content | ConvertFrom-Json
                    if ($audit.total_csv_products -ne 105100 -or $audit.local_images_available -ne 100) { throw 'Catalog/image count mismatch.' }
                }
            }
            Write-Host "PASS: $($check.Name)"
            break
        } catch {
            if ((Get-Date) -ge $deadline) { throw "FAIL: $($check.Name): $($_.Exception.Message)" }
            Start-Sleep -Seconds 3
        }
    } while ($true)
}
$manifest = Get-Content (Join-Path $PSScriptRoot 'runtime-assets.manifest.json') -Raw | ConvertFrom-Json
$sample = $manifest.files | Where-Object { $_.relative_path -like '*/images/*.jpg' } | Select-Object -First 1
$filename = Split-Path -Leaf $sample.relative_path
$image = Invoke-WebRequest -UseBasicParsing -Uri "http://localhost:18000/v1/hm-images/$filename" -TimeoutSec 10
$hash = [Security.Cryptography.SHA256]::Create()
try { $actual = [BitConverter]::ToString($hash.ComputeHash($image.RawContentStream.ToArray())).Replace('-', '') }
finally { $hash.Dispose() }
if ($actual -ne $sample.sha256) { throw 'Served H&M image SHA-256 mismatch.' }
Write-Host 'PASS: HTTP image SHA-256 matches the packaged file.'
$composeArgs = @('compose', '--env-file', (Join-Path $root '.env.onboarding'), '-p', 'fashionai-onboarding', '-f', (Join-Path $root 'docker-compose.onboarding.yml'))
& docker @composeArgs exec -T redis redis-cli ping
if ($LASTEXITCODE -ne 0) { throw 'Redis check failed.' }
& docker @composeArgs run --rm --no-deps database-init
if ($LASTEXITCODE -ne 0) { throw 'Database schema verification failed.' }
if ($Credential) {
    $body = @{ email = $Credential.UserName; password = $Credential.GetNetworkCredential().Password } | ConvertTo-Json
    $login = Invoke-RestMethod -Method Post -Uri 'http://localhost:15000/api/v1/auth/login' -ContentType 'application/json' -Body $body
    if (-not $login.success -or -not $login.data.accessToken) { throw 'Login failed.' }
    $headers = @{ Authorization = 'Bearer ' + $login.data.accessToken }
    foreach ($group in @('StyleTag', 'Occasion', 'ProductCategory')) {
        $result = Invoke-RestMethod -Headers $headers -Uri "http://localhost:15000/api/v1/master-data/$group"
        if (-not $result.success -or $result.data.Count -eq 0) { throw "Master data check failed: $group" }
    }
    $result = Invoke-RestMethod -Method Post -Headers $headers -Uri 'http://localhost:15000/api/v1/recommendations/' -ContentType 'application/json' -Body '{"bodyShape":"rectangle","source":"all","limit":3}'
    if (-not $result.success) { throw 'Backend -> AI recommendation check failed.' }
    Write-Host 'PASS: login, authenticated SQL master data and Backend -> AI recommendation.'
}
Write-Host 'PASS: infrastructure smoke checks. Complete the authenticated UI checklist in docs/CAI_DAT_VI.md.'
