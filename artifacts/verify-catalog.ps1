$ErrorActionPreference = 'Stop'
$env:ASPNETCORE_ENVIRONMENT = 'Development'
$env:ASPNETCORE_URLS = 'http://localhost:5055'
$env:ConnectionStrings__DefaultConnection = 'Server=localhost;Database=EcommerceSellerStudio;Integrated Security=True;Encrypt=True;TrustServerCertificate=True'
$env:CatalogLogin__Email = 'verification@fashionai.local'
$env:CatalogLogin__Password = [Guid]::NewGuid().ToString('N')
$apiRoot = 'http://localhost:5055/api/v1'
$outputDirectory = Join-Path $PSScriptRoot 'catalog-build'
$apiProcess = $null
$createdId = $null
$headers = @{}
function ExpectStatus($method, $url, $body, $expected) {
    try {
        Invoke-RestMethod -Method $method -Uri $url -Headers $headers -ContentType 'application/json' -Body $body | Out-Null
        throw "Expected status $expected"
    } catch [System.Net.WebException] {
        if ([int]$_.Exception.Response.StatusCode -ne $expected) { throw }
    }
}
try {
    $apiProcess = Start-Process dotnet -ArgumentList (Join-Path $outputDirectory 'FashionAI.API.dll') -WorkingDirectory $outputDirectory -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $PSScriptRoot 'api-smoke.stdout.log') -RedirectStandardError (Join-Path $PSScriptRoot 'api-smoke.stderr.log')
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        try { Invoke-RestMethod "$apiRoot/health" | Out-Null; break } catch { Start-Sleep -Milliseconds 400 }
    }
    ExpectStatus 'GET' "$apiRoot/products" $null 401
    $loginBody = @{ email = $env:CatalogLogin__Email; password = $env:CatalogLogin__Password } | ConvertTo-Json
    $session = Invoke-RestMethod -Method Post -Uri "$apiRoot/auth/catalog-login" -ContentType 'application/json' -Body $loginBody
    $headers = @{ Authorization = "Bearer $($session.data.accessToken)" }
    $categories = (Invoke-RestMethod "$apiRoot/categories?pageSize=100" -Headers $headers).data.items
    $category = $categories | Where-Object isActive | Select-Object -First 1
    if (!$category) { throw 'No active category available for smoke test.' }
    $before = (Invoke-RestMethod "$apiRoot/products" -Headers $headers).data.Count
    $draft = @{ name = 'Catalog persistence smoke test'; slug = 'smoke-' + [Guid]::NewGuid().ToString('N'); price = 125000; stock = 4; categoryId = $category.id; description = 'Temporary verification record'; isActive = $true }
    $body = $draft | ConvertTo-Json
    $created = Invoke-RestMethod -Method Post -Uri "$apiRoot/products" -Headers $headers -ContentType 'application/json' -Body $body
    $createdId = $created.data.id
    if (!$createdId) { throw 'Create did not return an ID.' }
    ExpectStatus 'POST' "$apiRoot/products" $body 409
    $draft.price = 145000; $draft.stock = 7; $draft.name = 'Catalog persistence updated'; $draft.isActive = $false
    Invoke-RestMethod -Method Put -Uri "$apiRoot/products/$createdId" -Headers $headers -ContentType 'application/json' -Body ($draft | ConvertTo-Json) | Out-Null
    $loaded = (Invoke-RestMethod "$apiRoot/products/$createdId" -Headers $headers).data
    if ($loaded.price -ne 145000 -or $loaded.stock -ne 7 -or $loaded.isActive -ne $false) { throw 'Reload did not preserve changes.' }
    $persisted = & sqlcmd -S localhost -d EcommerceSellerStudio -E -C -h -1 -W -Q "SET NOCOUNT ON; SELECT COUNT(*) FROM Products WHERE ProductId = $createdId AND Price = 145000 AND Stock = 7 AND IsActive = 0;"
    if ($LASTEXITCODE -ne 0 -or ($persisted -join '').Trim() -ne '1') { throw 'SQL persistence check failed.' }
    $draft.categoryId = 2147483647
    ExpectStatus 'PUT' "$apiRoot/products/$createdId" ($draft | ConvertTo-Json) 400
    Invoke-RestMethod -Method Delete -Uri "$apiRoot/products/$createdId" -Headers $headers | Out-Null
    $createdId = $null
    $after = (Invoke-RestMethod "$apiRoot/products" -Headers $headers).data.Count
    if ($after -ne $before) { throw 'Cleanup count mismatch.' }
    Write-Output "PASS: JWT protection, login, categories, create, duplicate slug, update, reload, direct SQL persistence, invalid category, delete; original product count preserved ($before)."
} finally {
    if ($createdId) { Invoke-RestMethod -Method Delete -Uri "$apiRoot/products/$createdId" -Headers $headers | Out-Null }
    if ($apiProcess -and !$apiProcess.HasExited) { Stop-Process -Id $apiProcess.Id }
    $env:CatalogLogin__Password = $null
}
