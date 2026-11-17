if (!args.Contains("--sql-only")) await FashionAI.QuotaRegression.PublicGarmentUrlChecks.RunAsync();
if (args.Contains("--network-guards")) return;
await FashionAI.QuotaRegression.AuditRegressionChecks.RunAsync();
