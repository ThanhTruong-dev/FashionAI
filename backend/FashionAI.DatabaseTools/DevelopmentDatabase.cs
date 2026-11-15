using System.Data;
using FashionAI.Infrastructure.Data;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.DatabaseTools;

internal static class DevelopmentDatabase
{
    private static readonly string[] LegacyTables = ["Campaigns", "ClickLogs", "FashionProfiles", "PostTags", "Posts", "Products", "Users"];
    private const string LegacyMigration = "20261022153205_InitialSqlServerMigration";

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
        await using var command = db.Database.GetDbConnection().CreateCommand();
        command.CommandText = "SELECT SCHEMA_NAME(schema_id), name FROM sys.tables WHERE is_ms_shipped = 0 ORDER BY name";
        await using var reader = await command.ExecuteReaderAsync();
        while (await reader.ReadAsync()) tables.Add((reader.GetString(0), reader.GetString(1)));
        return tables;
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
        // No existing database: EF may create only the explicitly verified catalog.
        if (!await db.Database.CanConnectAsync()) return;
        var tables = await GetTablesAsync(db);
        var business = tables.Where(x => x.Name != "__EFMigrationsHistory").ToArray();
        if (tables.Any(x => x.Schema != "dbo"))
            throw new InvalidOperationException("Unexpected schema; no tables were deleted.");

        var expected = db.Model.GetEntityTypes().Select(x => x.GetTableName()!).Order().ToArray();
        var actual = business.Select(x => x.Name).Order().ToArray();
        var applied = (await db.Database.GetAppliedMigrationsAsync()).ToArray();
        if (actual.SequenceEqual(expected))
        {
            var knownMigrations = db.Database.GetMigrations().ToArray();
            if (applied.Length > knownMigrations.Length ||
                !knownMigrations.Take(applied.Length).SequenceEqual(applied, StringComparer.Ordinal))
                throw new InvalidOperationException($"The {expected.Length}-table database has unexpected migration history; no changes made.");
            if (applied.Length == knownMigrations.Length)
            {
                Console.WriteLine("Current schema and migration history already match; no reset performed.");
                return;
            }

            Console.WriteLine($"Current schema exists with {knownMigrations.Length - applied.Length} pending migration(s); applying them in order without resetting tables.");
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

    internal static string Quote(string name) => "[" + name.Replace("]", "]]", StringComparison.Ordinal) + "]";
}
