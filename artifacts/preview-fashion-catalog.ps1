$ErrorActionPreference = 'Stop'
$repository = Split-Path -Parent $PSScriptRoot
$env:ASPNETCORE_ENVIRONMENT = 'Development'
$env:ASPNETCORE_URLS = 'http://localhost:5055'
$env:Frontend__Origin = 'http://localhost:3010'
$env:ConnectionStrings__DefaultConnection = 'Server=localhost;Database=EcommerceSellerStudio;Integrated Security=True;Encrypt=True;TrustServerCertificate=True'
$env:VITE_API_BASE_URL = 'http://localhost:5055/api/v1'
$apiProcess = $null; $viteProcess = $null; $browserProcess = $null
try {
    $apiProcess = Start-Process dotnet -ArgumentList (Join-Path $repository 'backend/FashionAI.API/bin/CatalogMigration/net10.0/FashionAI.API.dll') -WorkingDirectory $repository -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $PSScriptRoot 'preview-api.log') -RedirectStandardError (Join-Path $PSScriptRoot 'preview-api.error.log')
    $viteProcess = Start-Process 'C:/Program Files/nodejs/node.exe' -ArgumentList @((Join-Path $repository 'frontend/node_modules/vite/bin/vite.js'), '--host', 'localhost', '--port', '3010') -WorkingDirectory (Join-Path $repository 'frontend') -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $PSScriptRoot 'preview-vite.log') -RedirectStandardError (Join-Path $PSScriptRoot 'preview-vite.error.log')
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        try {
            Invoke-WebRequest -UseBasicParsing 'http://localhost:3010/merchant/products' | Out-Null
            Invoke-RestMethod 'http://localhost:5055/api/v1/products' | Out-Null
            break
        } catch { Start-Sleep -Milliseconds 400 }
    }
    $browserProcess = Start-Process 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe' -ArgumentList @('--headless', '--disable-gpu', '--no-first-run', '--hide-scrollbars', '--window-size=1440,1200', '--virtual-time-budget=12000', ('--user-data-dir=' + (Join-Path $PSScriptRoot 'edge-fashion-preview')), ('--screenshot=' + (Join-Path $PSScriptRoot 'fashion-catalog-preview.png')), 'http://localhost:3010/merchant/products') -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $PSScriptRoot 'preview-edge.log') -RedirectStandardError (Join-Path $PSScriptRoot 'preview-edge.error.log')
    $browserProcess.WaitForExit(25000) | Out-Null
    if (!(Test-Path (Join-Path $PSScriptRoot 'fashion-catalog-preview.png'))) { throw 'Browser did not produce a screenshot.' }
    Write-Output 'Screenshot saved: artifacts/fashion-catalog-preview.png'
} finally {
    foreach ($process in @($browserProcess, $viteProcess, $apiProcess)) {
        if ($process -and !$process.HasExited) { Stop-Process -Id $process.Id }
    }
}
