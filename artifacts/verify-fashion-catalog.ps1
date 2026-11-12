$ErrorActionPreference = 'Stop'
$repository = Split-Path -Parent $PSScriptRoot
$env:ASPNETCORE_ENVIRONMENT = 'Development'
$env:ASPNETCORE_URLS = 'http://localhost:5055'
$env:ConnectionStrings__DefaultConnection = 'Server=localhost;Database=EcommerceSellerStudio;Integrated Security=True;Encrypt=True;TrustServerCertificate=True'
$env:CatalogLogin__Email = 'verification@fashionai.local'
$env:CatalogLogin__Password = [Guid]::NewGuid().ToString('N')
$apiRoot = 'http://localhost:5055/api/v1'
$outputDirectory = Join-Path $repository 'backend/FashionAI.API/bin/CatalogMigration/net10.0'
$apiProcess = $null
$createdId = $null
$headers = @{}
$image = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/l9sAAAAASUVORK5CYII='
function Start-TestApi {
    $script:apiProcess = Start-Process dotnet -ArgumentList (Join-Path $outputDirectory 'FashionAI.API.dll') -WorkingDirectory $outputDirectory -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $PSScriptRoot 'fashion-api.stdout.log') -RedirectStandardError (Join-Path $PSScriptRoot 'fashion-api.stderr.log')
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        try { Invoke-RestMethod "$apiRoot/health" | Out-Null; return } catch { Start-Sleep -Milliseconds 400 }
    }
    throw 'API startup timed out.'
}
function Login-TestApi {
    $body = @{ email = $env:CatalogLogin__Email; password = $env:CatalogLogin__Password } | ConvertTo-Json
    $session = Invoke-RestMethod -Method Post -Uri "$apiRoot/auth/catalog-login" -ContentType 'application/json' -Body $body
    $script:headers = @{ Authorization = "Bearer $($session.data.accessToken)" }
}
function ExpectStatus($method, $url, $body, $expected, $requestHeaders = $headers) {
    try {
        Invoke-RestMethod -Method $method -Uri $url -Headers $requestHeaders -ContentType 'application/json; charset=utf-8' -Body $body | Out-Null
        throw "Expected status $expected"
    } catch [System.Net.WebException] {
        if ([int]$_.Exception.Response.StatusCode -ne $expected) { throw }
    }
}
function AssertProduct($loaded, $draft) {
    foreach ($field in @('name','sku','description','price','stock','categoryId','imageUrl','style','marketplace','storeUrl','imageUsageConfirmed','color','status')) {
        if ($loaded.$field -cne $draft[$field]) { throw "Field $field was not preserved." }
    }
}
try {
    Start-TestApi
    $before = (Invoke-RestMethod "$apiRoot/products").data
    if ($before.Count -ne 6 -or @($before | Where-Object { $_.sku -notlike 'LIN-*' }).Count) { throw 'Expected the six original fashion products only.' }
    $preflight = Invoke-WebRequest -UseBasicParsing -Method Options -Uri "$apiRoot/auth/catalog-login" -Headers @{ Origin = 'http://localhost:3000'; 'Access-Control-Request-Method' = 'POST'; 'Access-Control-Request-Headers' = 'content-type' }
    if ($preflight.Headers['Access-Control-Allow-Origin'] -ne 'http://localhost:3000') { throw 'CORS failed.' }
    $categories = (Invoke-RestMethod "$apiRoot/categories?fashion=true&pageSize=100").data.items
    if ($categories.Count -ne 7) { throw 'Expected seven fashion categories.' }
    $category = $categories | Where-Object isActive | Select-Object -First 1
    Login-TestApi
    $unique = [Guid]::NewGuid().ToString('N')
    $draft = @{ name = 'Fashion smoke product'; sku = 'TEST-' + $unique; slug = 'fashion-test-' + $unique; price = 125000; stock = 4; categoryId = $category.id; description = 'Temporary test description'; status = 'Đang bán'; style = 'Minimalist'; marketplace = 'Shopee'; storeUrl = 'https://shopee.vn/fashion-smoke'; imageUrl = $image; imageUsageConfirmed = $true; color = '#112233' }
    $body = $draft | ConvertTo-Json
    ExpectStatus 'POST' "$apiRoot/products" $body 401 @{}
    $created = Invoke-RestMethod -Method Post -Uri "$apiRoot/products" -Headers $headers -ContentType 'application/json; charset=utf-8' -Body $body
    $createdId = $created.data.id
    if (!$createdId) { throw 'Create did not return an ID.' }
    AssertProduct $created.data $draft
    $duplicate = $draft.Clone(); $duplicate.slug = 'other-' + $unique
    ExpectStatus 'POST' "$apiRoot/products" ($duplicate | ConvertTo-Json) 409
    $draft.price = 145000; $draft.stock = 7; $draft.name = 'Fashion smoke updated'; $draft.style = 'Classic'; $draft.marketplace = 'Lazada'; $draft.storeUrl = 'https://www.lazada.vn/products/fashion-smoke'; $draft.description = 'Updated description'; $draft.status = 'Tạm ẩn'; $draft.color = '#aabbcc'; $draft.sku = 'EDIT-' + $unique
    $updated = Invoke-RestMethod -Method Put -Uri "$apiRoot/products/$createdId" -Headers $headers -ContentType 'application/json; charset=utf-8' -Body ($draft | ConvertTo-Json)
    AssertProduct $updated.data $draft
    $loaded = (Invoke-RestMethod "$apiRoot/products/$createdId").data
    AssertProduct $loaded $draft
    $persisted = & sqlcmd -S localhost -d EcommerceSellerStudio -E -C -h -1 -W -Q "SET NOCOUNT ON; SELECT COUNT(*) FROM Products p JOIN FashionProductDetails f ON p.ProductId=f.ProductId WHERE p.ProductId=$createdId AND p.Price=145000 AND p.Stock=7 AND f.Sku='EDIT-$unique' AND f.Style='Classic' AND f.Marketplace='Lazada' AND f.ImageDataUrl LIKE 'data:image/png;base64,%' AND f.ImageUsageConfirmed=1;"
    if ($LASTEXITCODE -ne 0 -or ($persisted -join '').Trim() -ne '1') { throw 'Direct SQL persistence check failed.' }
    $invalid = $draft.Clone(); $invalid.categoryId = 2147483647
    ExpectStatus 'PUT' "$apiRoot/products/$createdId" ($invalid | ConvertTo-Json) 400
    $invalid = $draft.Clone(); $invalid.imageUrl = 'data:image/png;base64,YWJj'
    ExpectStatus 'PUT' "$apiRoot/products/$createdId" ($invalid | ConvertTo-Json) 400
    $invalid = $draft.Clone(); $invalid.imageUsageConfirmed = $false
    ExpectStatus 'PUT' "$apiRoot/products/$createdId" ($invalid | ConvertTo-Json) 400
    # Check persistence after an API process restart, not just a React refresh.
    Stop-Process -Id $apiProcess.Id
    $apiProcess.WaitForExit()
    Start-TestApi
    Login-TestApi
    AssertProduct (Invoke-RestMethod "$apiRoot/products/$createdId").data $draft
    Invoke-RestMethod -Method Delete -Uri "$apiRoot/products/$createdId" -Headers $headers | Out-Null
    $createdId = $null
    if ((Invoke-RestMethod "$apiRoot/products").data.Count -ne $before.Count) { throw 'Cleanup count mismatch.' }
    Write-Output 'PASS: six original fashion products, seven categories, public viewing, authenticated writes, SKU conflict, all form fields and uploaded image persisted, direct SQL check, API restart, invalid image/category/rights rejected, delete and cleanup.'
} finally {
    try { if ($createdId) { Invoke-RestMethod -Method Delete -Uri "$apiRoot/products/$createdId" -Headers $headers | Out-Null } }
    finally { if ($apiProcess -and !$apiProcess.HasExited) { Stop-Process -Id $apiProcess.Id }; $env:CatalogLogin__Password = $null }
}
