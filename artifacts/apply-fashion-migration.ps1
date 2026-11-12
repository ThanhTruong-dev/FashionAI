$ErrorActionPreference = 'Stop'
$repository = Split-Path -Parent $PSScriptRoot
$env:DOTNET_ENVIRONMENT = 'Development'
$env:ConnectionStrings__DefaultConnection = 'Server=localhost;Database=EcommerceSellerStudio;Integrated Security=True;Encrypt=True;TrustServerCertificate=True'
$connection = [System.Data.SqlClient.SqlConnection]::new($env:ConnectionStrings__DefaultConnection)
function Read-Rows([string]$query) {
    $command = $connection.CreateCommand()
    $command.CommandText = $query
    $reader = $command.ExecuteReader()
    $rows = [System.Collections.Generic.List[object]]::new()
    try {
        while ($reader.Read()) {
            $row = [ordered]@{}
            for ($column = 0; $column -lt $reader.FieldCount; $column++) {
                $row[$reader.GetName($column)] = if ($reader.IsDBNull($column)) { $null } else { $reader.GetValue($column) }
            }
            $rows.Add($row)
        }
    } finally { $reader.Dispose(); $command.Dispose() }
    return ,$rows.ToArray()
}
try {
    $connection.Open()
    # Reading every expected column also verifies the legacy schema before adoption.
    $productColumns = 'ProductId,ProductName,Slug,Description,Price,Stock,CategoryId,ImageUrl,IsActive,CreatedAt'
    $categoryColumns = 'CategoryId,CategoryName,Slug,Description,ParentCategoryId,IsActive,CreatedAt'
    $products = Read-Rows "SELECT $productColumns FROM dbo.Products ORDER BY ProductId"
    $categories = Read-Rows "SELECT $categoryColumns FROM dbo.Categories ORDER BY CategoryId"
    $before = @{ products = $products; categories = $categories } | ConvertTo-Json -Depth 8 -Compress
    $backupPath = Join-Path $PSScriptRoot ('legacy-catalog-before-' + [DateTime]::UtcNow.ToString('yyyyMMddHHmmss') + '.json')
    [System.IO.File]::WriteAllText($backupPath, $before, [System.Text.UTF8Encoding]::new($false))
    Push-Location (Join-Path $repository 'backend')
    try {
        & dotnet tool run dotnet-ef database update --context CatalogDbContext --project FashionAI.Infrastructure --startup-project FashionAI.API --configuration CatalogMigration --no-build
        if ($LASTEXITCODE -ne 0) { throw 'Catalog migration failed.' }
    } finally { Pop-Location }
    if ($products.Count) {
        $ids = ($products | ForEach-Object { [int]$_.ProductId }) -join ','
        $afterProducts = Read-Rows "SELECT $productColumns FROM dbo.Products WHERE ProductId IN ($ids) ORDER BY ProductId"
        if (($products | ConvertTo-Json -Depth 6 -Compress) -cne ($afterProducts | ConvertTo-Json -Depth 6 -Compress)) { throw 'Existing product rows changed.' }
    }
    if ($categories.Count) {
        $ids = ($categories | ForEach-Object { [int]$_.CategoryId }) -join ','
        $afterCategories = Read-Rows "SELECT $categoryColumns FROM dbo.Categories WHERE CategoryId IN ($ids) ORDER BY CategoryId"
        if (($categories | ConvertTo-Json -Depth 6 -Compress) -cne ($afterCategories | ConvertTo-Json -Depth 6 -Compress)) { throw 'Existing categories changed.' }
    }
    $fashion = Read-Rows 'SELECT COUNT(*) AS ProductCount FROM dbo.FashionProductDetails'
    Write-Output "PASS: catalog migration applied; $($products.Count) original products and $($categories.Count) original categories preserved exactly; $($fashion[0].ProductCount) fashion products persisted."
} finally { $connection.Dispose() }
