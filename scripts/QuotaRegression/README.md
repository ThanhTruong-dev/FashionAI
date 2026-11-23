This harness covers real SQL Server quota locking, session rotation, retained product history, and public garment URL validation. It uses the existing EF model and does not run migrations.

Run URL validation without SQL Server:

```powershell
dotnet run --project scripts/QuotaRegression/QuotaRegression.csproj -- --network-guards
```

Run SQL checks against a new database in the current user's SQL Server LocalDB:

```powershell
$env:DOTNET_ENVIRONMENT = 'Development'
$testDatabase = 'fashionai_fix_test_' + [guid]::NewGuid().ToString('N')
$env:ConnectionStrings__DefaultConnection = "Server=(localdb)\MSSQLLocalDB;Database=$testDatabase;Integrated Security=True;Encrypt=False;TrustServerCertificate=True"
dotnet run --project scripts/QuotaRegression/QuotaRegression.csproj -- --sql-only
```

The SQL harness rejects database names outside `fashionai_fix_test_*` and servers other than LocalDB, local SQL Express, or `127.0.0.1,1433`. It creates a missing test database with `EnsureCreatedAsync`, writes only synthetic fixtures, and retains the database for inspection. Never use an application database for this harness. Omit the last flag to run both groups.

The URL checks use private/reserved literals, `localhost`, and a fake AI HTTP handler. Positive public address checks cancel HTTP before any socket opens; no public website or personal photo is contacted. H&M catalog paths are fetched through the configured AI origin and uploaded as bytes. DNS pinning and redirect/proxy behavior additionally require source review: the loader must connect only to a previously validated `IPEndPoint`, disable automatic redirects, and disable ambient proxies.
