using System.Data;
using FashionAI.Infrastructure.Data;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.DatabaseTools;

internal static class DevelopmentDatabase
{
    private static readonly string[] LegacyTables = ["Campaigns", "ClickLogs", "FashionProfiles", "PostTags", "Posts", "Products", "Users"];
    private const string LegacyMigration = "20261022153205_InitialSqlServerMigration";
    private static readonly string[] CanonicalBaselineMigrations =
    [
        "20261031150350_InitialFashionAi37Tables",
        "20261104162747_AddCampaignAdvertisingFields",
        "20261105085240_AddAdminModerationReason",
        "20261105145149_AddAccountAndCommunityEnhancements",
        "20261105175233_AddMasterDataCatalogsPreservingExistingIds",
        "20261106170758_CompleteCommunityAndProductFeedback"
    ];
    private static readonly string[] CanonicalUpgradeMigrations =
    [
        "20261104070808_AddProductCategories",
        "20261112124030_AddMerchantOnboardingAndSupport",
        "20261112171434_AddGoogleLogin",
        "20261114080019_AddFacebookLogin",
        "20261115093228_UnifyCatalogWithAppDbContext",
        "20261115103420_SyncCatalogModelChanges",
        "20261117163400_AddSePayPayments",
        "20261119075359_AddProductTrendAnalysis",
        "20261119101146_AddCampaignBoostTierAndSpentBudget"
    ];
    private static readonly string[] CanonicalNewTables =
    [
        "ExternalLogins", "MerchantAgreements", "MerchantSupportTickets", "MerchantSupportMessages", "MerchantSupportReads",
        "catalog_looks", "catalog_look_pins", "catalog_store_settings",
        "payment_orders", "sepay_transactions", "product_trend_analyses"
    ];

    public static async Task VerifyServerAsync(string connectionString)
    {
        // Connect to the explicitly selected server. master is read only here.
        var cs = new SqlConnectionStringBuilder(connectionString) { InitialCatalog = "master" };
        await using var connection = new SqlConnection(cs.ConnectionString);
        await connection.OpenAsync();
        await using var command = connection.CreateCommand();
        command.CommandText = "SELECT CONVERT(nvarchar(128), SERVERPROPERTY('Edition')), CONVERT(nvarchar(128), SERVERPROPERTY('ServerName')), DB_ID(N'fashionai_db')";
        await using var reader = await command.ExecuteReaderAsync();
        await reader.ReadAsync();
        var edition = reader.GetString(0);
        if (!edition.Contains("Developer", StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException($"Refusing database operations: expected SQL Server Developer, received {edition}.");
        Console.WriteLine($"Verified server={reader.GetString(1)}, edition={edition}, database=fashionai_db, exists={!reader.IsDBNull(2)}");
    }

    internal static async Task<List<(string Schema, string Name)>> GetTablesAsync(AppDbContext db)
    {
        var tables = new List<(string, string)>();
        await db.Database.OpenConnectionAsync();
        await VerifyOptionalDiagramTableAsync(db);
        await using var command = db.Database.GetDbConnection().CreateCommand();
        command.CommandText = "SELECT SCHEMA_NAME(schema_id), name FROM sys.tables WHERE is_ms_shipped = 0 AND object_id <> ISNULL(OBJECT_ID(N'dbo.sysdiagrams', N'U'), -1) ORDER BY name";
        await using var reader = await command.ExecuteReaderAsync();
        while (await reader.ReadAsync()) tables.Add((reader.GetString(0), reader.GetString(1)));
        return tables;
    }

    private static async Task VerifyOptionalDiagramTableAsync(AppDbContext db)
    {
        await using var command = db.Database.GetDbConnection().CreateCommand();
        // SQL Server Management Studio creates this optional table outside EF.
        // Exclude it only after verifying the exact standard metadata signature;
        // never read, change or remove the saved diagram definitions.
        command.CommandText = """
            DECLARE @diagram int = OBJECT_ID(N'dbo.sysdiagrams', N'U');
            IF @diagram IS NOT NULL
            BEGIN
                IF (SELECT COUNT(*) FROM sys.columns WHERE object_id = @diagram) <> 5
                   OR EXISTS (
                       SELECT 1 FROM (VALUES
                         (N'name', N'nvarchar', 256, 0, 0),
                         (N'principal_id', N'int', 4, 0, 0),
                         (N'diagram_id', N'int', 4, 0, 1),
                         (N'version', N'int', 4, 1, 0),
                         (N'definition', N'varbinary', -1, 1, 0)
                       ) expected(name, type_name, max_length, is_nullable, is_identity)
                       WHERE NOT EXISTS (SELECT 1 FROM sys.columns c
                           WHERE c.object_id = @diagram AND c.name = expected.name
                             AND TYPE_NAME(c.system_type_id) = expected.type_name
                             AND c.max_length = expected.max_length AND c.is_nullable = expected.is_nullable
                             AND c.is_identity = expected.is_identity AND c.is_computed = 0))
                   OR (SELECT COUNT(*) FROM sys.indexes WHERE object_id = @diagram AND index_id > 0) <> 2
                   OR NOT EXISTS (SELECT 1 FROM sys.indexes i
                       WHERE i.object_id = @diagram AND i.is_primary_key = 1 AND i.is_disabled = 0
                         AND (SELECT COUNT(*) FROM sys.index_columns ic WHERE ic.object_id = @diagram AND ic.index_id = i.index_id) = 1
                         AND EXISTS (SELECT 1 FROM sys.index_columns ic JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
                             WHERE ic.object_id = @diagram AND ic.index_id = i.index_id AND ic.key_ordinal = 1 AND c.name = N'diagram_id'))
                   OR NOT EXISTS (SELECT 1 FROM sys.indexes i
                       WHERE i.object_id = @diagram AND i.is_unique_constraint = 1 AND i.is_disabled = 0
                         AND (SELECT COUNT(*) FROM sys.index_columns ic WHERE ic.object_id = @diagram AND ic.index_id = i.index_id AND ic.key_ordinal > 0) = 2
                         AND EXISTS (SELECT 1 FROM sys.index_columns ic JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
                             WHERE ic.object_id = @diagram AND ic.index_id = i.index_id AND ic.key_ordinal = 1 AND c.name = N'principal_id')
                         AND EXISTS (SELECT 1 FROM sys.index_columns ic JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
                             WHERE ic.object_id = @diagram AND ic.index_id = i.index_id AND ic.key_ordinal = 2 AND c.name = N'name'))
                   OR EXISTS (SELECT 1 FROM sys.foreign_keys WHERE parent_object_id = @diagram OR referenced_object_id = @diagram)
                   OR EXISTS (SELECT 1 FROM sys.check_constraints WHERE parent_object_id = @diagram)
                   OR EXISTS (SELECT 1 FROM sys.triggers WHERE parent_id = @diagram)
                    THROW 51003, 'dbo.sysdiagrams does not match the standard SQL Server diagram-table signature. No tables or diagram data were changed.', 1;
            END;
            """;
        await command.ExecuteNonQueryAsync();
    }

    public static async Task InspectAsync(AppDbContext db)
    {
        if (!await db.Database.CanConnectAsync())
        {
            Console.WriteLine("Target database does not exist or is not accessible; no table was changed.");
            return;
        }
        foreach (var table in await GetTablesAsync(db))
        {
            await using var command = db.Database.GetDbConnection().CreateCommand();
            command.CommandText = $"SELECT COUNT_BIG(*) FROM {Quote(table.Schema)}.{Quote(table.Name)}";
            Console.WriteLine($"{table.Schema}.{table.Name}: {await command.ExecuteScalarAsync()} rows");
        }
        Console.WriteLine("Applied migrations: " + string.Join(", ", await db.Database.GetAppliedMigrationsAsync()));
    }

    public static async Task PrepareForMigrationAsync(AppDbContext db)
    {
        if (db.Database.HasPendingModelChanges())
            throw new InvalidOperationException("Model differs from its migration snapshot; no changes made.");
        // No existing database: EF may create only the explicitly verified catalog.
        if (!await db.Database.CanConnectAsync()) return;
        var tables = await GetTablesAsync(db);
        var business = tables.Where(x => x.Name != "__EFMigrationsHistory").ToArray();
        if (tables.Any(x => x.Schema != "dbo"))
            throw new InvalidOperationException("Unexpected schema; no tables were deleted.");

        var expected = db.Model.GetEntityTypes().Select(x => x.GetTableName()!).Order().ToArray();
        var actual = business.Select(x => x.Name).Order().ToArray();
        var applied = (await db.Database.GetAppliedMigrationsAsync()).ToArray();
        var knownMigrations = db.Database.GetMigrations().ToArray();
        if (actual.SequenceEqual(expected))
        {
            // A backdated migration may be absent from a valid, newer history.
            // Unknown IDs and an absent canonical baseline still fail closed.
            if (applied.Except(knownMigrations, StringComparer.Ordinal).Any() ||
                CanonicalBaselineMigrations.Except(applied, StringComparer.Ordinal).Any())
                throw new InvalidOperationException($"The {expected.Length}-table database has unexpected migration history; no changes made.");
            if (applied.Length == knownMigrations.Length)
            {
                Console.WriteLine("Current schema and migration history already match; no reset performed.");
                return;
            }

            await CheckCampaignImageLengthsAsync(db, applied);
            Console.WriteLine($"Current schema exists with {knownMigrations.Length - applied.Length} pending migration(s); applying them in order without resetting tables.");
            return;
        }
        var baselineTables = expected.Except(CanonicalNewTables, StringComparer.Ordinal).Order().ToArray();
        if (actual.SequenceEqual(baselineTables))
        {
            if (baselineTables.Length != 44 || expected.Length != 55 ||
                !applied.SequenceEqual(CanonicalBaselineMigrations, StringComparer.Ordinal) ||
                !knownMigrations.Order().SequenceEqual(CanonicalBaselineMigrations.Concat(CanonicalUpgradeMigrations).Order(), StringComparer.Ordinal))
                throw new InvalidOperationException("Canonical upgrade requires exactly the verified 44-table schema, six baseline migrations and fifteen known migrations; no changes made.");

            await CheckCampaignImageLengthsAsync(db, applied);
            Console.WriteLine("Verified canonical 44-table/six-migration baseline; applying nine pending migrations without resetting tables.");
            return;
        }
        if (business.Length == 0)
        {
            if (applied.Length != 0)
                throw new InvalidOperationException("Empty schema has unexpected migration history; no changes made.");
            return;
        }
        if (!actual.SequenceEqual(LegacyTables.Order()) ||
            !(applied.Length == 0 || applied.SequenceEqual(new[] { LegacyMigration })))
            throw new InvalidOperationException("Schema/history does not match the seven legacy FashionAI tables; no tables were deleted.");

        // Hold exclusive locks from the row checks through DDL, preventing a concurrent insert.
        await using var transaction = (SqlTransaction)await ((SqlConnection)db.Database.GetDbConnection()).BeginTransactionAsync(IsolationLevel.Serializable);
        try
        {
            foreach (var table in LegacyTables)
            {
                await using var check = ((SqlConnection)db.Database.GetDbConnection()).CreateCommand();
                check.Transaction = transaction;
                check.CommandText = $"SELECT COUNT_BIG(*) FROM [dbo].{Quote(table)} WITH (TABLOCKX, HOLDLOCK)";
                if (Convert.ToInt64(await check.ExecuteScalarAsync()) != 0)
                    throw new InvalidOperationException($"Found data in {table}; reset aborted without deleting any table.");
            }

            await using var drop = ((SqlConnection)db.Database.GetDbConnection()).CreateCommand();
            drop.Transaction = transaction;
            // This order is specific to the inspected legacy migration, never DROP DATABASE.
            drop.CommandText = """
                DROP TABLE [dbo].[Campaigns];
                DROP TABLE [dbo].[ClickLogs];
                DROP TABLE [dbo].[FashionProfiles];
                DROP TABLE [dbo].[PostTags];
                DROP TABLE [dbo].[Posts];
                DROP TABLE [dbo].[Products];
                DROP TABLE [dbo].[Users];
                IF OBJECT_ID(N'[dbo].[__EFMigrationsHistory]', N'U') IS NOT NULL DROP TABLE [dbo].[__EFMigrationsHistory];
                """;
            await drop.ExecuteNonQueryAsync();
            await transaction.CommitAsync();
            Console.WriteLine("Removed exactly seven verified empty legacy FashionAI tables and their migration history.");
        }
        catch
        {
            await transaction.RollbackAsync();
            throw;
        }
    }

    private static async Task CheckCampaignImageLengthsAsync(AppDbContext db, string[] applied)
    {
        if (applied.Contains("20261115103420_SyncCatalogModelChanges", StringComparer.Ordinal)) return;
        await using var command = db.Database.GetDbConnection().CreateCommand();
        command.CommandText = "SELECT COUNT_BIG(*) FROM [dbo].[campaigns] WHERE DATALENGTH([image_url]) > 4096";
        if (Convert.ToInt64(await command.ExecuteScalarAsync()) != 0)
            throw new InvalidOperationException("Campaign image URLs exceed the target 2048-character limit; migration stopped before any changes. Preserve these values and review the schema with the migration owner.");
    }

    internal static string Quote(string name) => "[" + name.Replace("]", "]]", StringComparison.Ordinal) + "]";
}
