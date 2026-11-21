using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Storage;
using Microsoft.EntityFrameworkCore.Migrations;

namespace FashionAI.DatabaseTools;

internal static class SchemaVerification
{
    // Independent ERD inventory: do not derive expected table names from the model.
    internal static readonly string[] ExpectedTables = """
        users roles user_roles password_reset_tokens user_profiles fashion_profiles fashion_profile_styles
        user_sessions data_export_requests account_deletion_requests
        ExternalLogins MerchantAgreements
        MerchantSupportTickets MerchantSupportMessages MerchantSupportReads
        follows posts post_products post_saves post_likes comments CommentLikes post_images post_product_tags hashtags post_hashtags reports
        vip_plans vip_subscriptions ai_credit_transactions payment_orders sepay_transactions
        merchants product_categories products product_images campaigns campaign_products campaign_style_tags campaign_impressions campaign_clicks
        catalog_looks catalog_look_pins catalog_store_settings
        ai_analysis_requests ai_recommendation_runs ai_recommendation_items ai_feedback saved_outfits product_trend_analyses
        styles occasions admin_moderation_actions external_products ai_recommendation_events
        """.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);

    public static object VerifyModel(AppDbContext db)
    {
        var entities = db.Model.GetEntityTypes().ToArray();
        var names = entities.Select(e => e.GetTableName()!).Order().ToArray();
        if (entities.Length != ExpectedTables.Length || !names.SequenceEqual(ExpectedTables.Order()))
        {
            Console.WriteLine($"Actual entity count: {entities.Length}, Expected: {ExpectedTables.Length}");
            var missing = ExpectedTables.Except(names).ToList();
            var extra = names.Except(ExpectedTables).ToList();
            Console.WriteLine($"Missing tables: {string.Join(", ", missing)}");
            Console.WriteLine($"Extra tables: {string.Join(", ", extra)}");
        }
        Require(entities.Length == ExpectedTables.Length && names.SequenceEqual(ExpectedTables.Order()), "Model must contain exactly the specified business tables.");
        Require(entities.All(e => e.FindPrimaryKey() != null), "Every table needs a primary key.");
        Require(entities.All(e => !e.GetProperties().Any(p => p.IsShadowProperty())), "Unexpected shadow column/relationship detected.");
        Require(entities.SelectMany(e => e.GetForeignKeys()).All(f =>
            f.DeleteBehavior == ExpectedDeleteBehavior(f.GetConstraintName()!, f.DeclaringEntityType.GetTableName()!,
                f.PrincipalEntityType.GetTableName()!, string.Join(',', f.Properties.Select(p => p.Name)))),
            "Unexpected foreign-key delete behavior.");
        return new
        {
            BusinessTables = names.Length,
            ForeignKeys = entities.Sum(e => e.GetForeignKeys().Count()),
            Indexes = entities.Sum(e => e.GetIndexes().Count()),
            UniqueIndexes = entities.Sum(e => e.GetIndexes().Count(i => i.IsUnique)),
            Tables = names
        };
    }

    public static async Task VerifyDatabaseAsync(AppDbContext db)
    {
        var tables = await DevelopmentDatabase.GetTablesAsync(db);
        var business = tables.Where(t => t.Name != "__EFMigrationsHistory").ToArray();
        Require(business.Length == ExpectedTables.Length && business.All(t => t.Schema == "dbo") &&
            business.Select(t => t.Name).Order().SequenceEqual(ExpectedTables.Order()), "Actual database does not contain exactly the expected business tables.");
        Require(!(await db.Database.GetPendingMigrationsAsync()).Any(), "Pending migrations remain.");
        var relational = db.GetService<IDesignTimeModel>().Model.GetRelationalModel();
        var expectedColumns = new HashSet<string>();
        var expectedPrimaryKeys = new HashSet<string>();
        var expectedForeignKeys = new HashSet<string>();
        var expectedForeignKeyActions = new HashSet<string>();
        var expectedAlternateKeys = new HashSet<string>();
        var expectedIndexes = new HashSet<string>();
        var expectedChecks = new HashSet<string>();
        foreach (var table in relational.Tables)
        {
            foreach (var col in table.Columns)
                expectedColumns.Add($"{table.Name}|{col.Name}|{col.StoreType}|{col.IsNullable}");
            Require(table.PrimaryKey != null, $"Missing primary key: {table.Name}");
            expectedPrimaryKeys.Add($"{table.Name}|{string.Join(',', table.PrimaryKey!.Columns.Select(c => c.Name))}");
            foreach (var key in table.UniqueConstraints.Where(k => k != table.PrimaryKey))
                expectedAlternateKeys.Add($"{table.Name}|{string.Join(',', key.Columns.Select(c => c.Name))}");
            foreach (var fk in table.ForeignKeyConstraints)
            {
                expectedForeignKeys.Add($"{table.Name}|{string.Join(',', fk.Columns.Select(c => c.Name))}|{fk.PrincipalTable.Name}|{string.Join(',', fk.PrincipalColumns.Select(c => c.Name))}");
                var sqlDeleteAction = fk.OnDeleteAction switch
                {
                    ReferentialAction.Cascade => 1,
                    ReferentialAction.SetNull => 2,
                    ReferentialAction.SetDefault => 3,
                    _ => 0 // SQL Server represents both Restrict and NoAction as NO_ACTION.
                };
                expectedForeignKeyActions.Add($"{table.Name}|{fk.Name}|{sqlDeleteAction}");
            }
            foreach (var idx in table.Indexes)
                expectedIndexes.Add($"{table.Name}|{idx.Name}|{idx.IsUnique}|{string.Join(',', idx.Columns.Select(c => c.Name))}|{NormalizeFilter(idx.Filter)}");
            foreach (var check in table.CheckConstraints)
                expectedChecks.Add($"{table.Name}|{check.Name}");
        }

        var actualColumns = await ReadSetAsync(db, """
            SELECT t.name,c.name,
                ty.name + CASE WHEN ty.name IN ('nvarchar','varchar','varbinary','nchar','char')
                    THEN '(' + CASE WHEN c.max_length=-1 THEN 'max' ELSE CONVERT(varchar(10),c.max_length / CASE WHEN ty.name IN ('nvarchar','nchar') THEN 2 ELSE 1 END) END + ')'
                    WHEN ty.name IN ('decimal','numeric') THEN '('+CONVERT(varchar(10),c.precision)+','+CONVERT(varchar(10),c.scale)+')' ELSE '' END,
                CASE WHEN c.is_nullable=1 THEN 'True' ELSE 'False' END
            FROM sys.tables t JOIN sys.columns c ON c.object_id=t.object_id JOIN sys.types ty ON c.user_type_id=ty.user_type_id
            WHERE t.is_ms_shipped=0 AND t.name <> '__EFMigrationsHistory' AND t.object_id <> ISNULL(OBJECT_ID(N'dbo.sysdiagrams', N'U'), -1)
            """);
        Compare(expectedColumns, actualColumns, "columns/type/nullability");
        Compare(expectedPrimaryKeys, await ReadSetAsync(db, """
            SELECT t.name, STRING_AGG(CONVERT(nvarchar(max),c.name),',') WITHIN GROUP (ORDER BY ic.key_ordinal)
            FROM sys.tables t JOIN sys.indexes i ON i.object_id=t.object_id AND i.is_primary_key=1
            JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id
            JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
            WHERE t.is_ms_shipped=0 AND t.name <> '__EFMigrationsHistory' AND t.object_id <> ISNULL(OBJECT_ID(N'dbo.sysdiagrams', N'U'), -1) GROUP BY t.name
            """), "primary keys");
        Compare(expectedForeignKeys, await ReadSetAsync(db, """
            SELECT t.name,STRING_AGG(CONVERT(nvarchar(max),c.name),',') WITHIN GROUP (ORDER BY fc.constraint_column_id),
                p.name,STRING_AGG(CONVERT(nvarchar(max),pc.name),',') WITHIN GROUP (ORDER BY fc.constraint_column_id)
            FROM sys.foreign_keys f JOIN sys.tables t ON t.object_id=f.parent_object_id JOIN sys.tables p ON p.object_id=f.referenced_object_id
            JOIN sys.foreign_key_columns fc ON fc.constraint_object_id=f.object_id
            JOIN sys.columns c ON c.object_id=t.object_id AND c.column_id=fc.parent_column_id
            JOIN sys.columns pc ON pc.object_id=p.object_id AND pc.column_id=fc.referenced_column_id
            WHERE t.object_id <> ISNULL(OBJECT_ID(N'dbo.sysdiagrams', N'U'), -1)
            GROUP BY f.object_id,t.name,p.name
            """), "foreign keys");
        Compare(expectedForeignKeyActions, await ReadSetAsync(db, """
            SELECT t.name, f.name, f.delete_referential_action
            FROM sys.foreign_keys f JOIN sys.tables t ON t.object_id=f.parent_object_id
            WHERE t.object_id <> ISNULL(OBJECT_ID(N'dbo.sysdiagrams', N'U'), -1)
            """), "foreign-key delete actions");
        Compare(expectedAlternateKeys, await ReadSetAsync(db, """
            SELECT t.name,STRING_AGG(CONVERT(nvarchar(max),c.name),',') WITHIN GROUP (ORDER BY ic.key_ordinal)
            FROM sys.key_constraints k JOIN sys.tables t ON t.object_id=k.parent_object_id
            JOIN sys.index_columns ic ON ic.object_id=k.parent_object_id AND ic.index_id=k.unique_index_id
            JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
            WHERE k.type='UQ' AND t.object_id <> ISNULL(OBJECT_ID(N'dbo.sysdiagrams', N'U'), -1) GROUP BY k.object_id,t.name
            """), "alternate unique keys");
        Compare(expectedIndexes, await ReadSetAsync(db, """
            SELECT t.name,i.name,CASE WHEN i.is_unique=1 THEN 'True' ELSE 'False' END,
                STRING_AGG(CONVERT(nvarchar(max),c.name),',') WITHIN GROUP (ORDER BY ic.key_ordinal),
                LOWER(REPLACE(REPLACE(REPLACE(COALESCE(i.filter_definition,''),'(',''),')',''),' ',''))
            FROM sys.tables t JOIN sys.indexes i ON i.object_id=t.object_id
            JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id AND ic.key_ordinal > 0
            JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
            WHERE t.is_ms_shipped=0 AND t.name <> '__EFMigrationsHistory' AND t.object_id <> ISNULL(OBJECT_ID(N'dbo.sysdiagrams', N'U'), -1) AND i.is_primary_key=0 AND i.is_unique_constraint=0 AND i.name IS NOT NULL
            GROUP BY t.name,i.name,i.is_unique,i.filter_definition
            """), "indexes/unique indexes");
        Compare(expectedChecks, await ReadSetAsync(db, "SELECT t.name,c.name FROM sys.check_constraints c JOIN sys.tables t ON t.object_id=c.parent_object_id WHERE t.object_id <> ISNULL(OBJECT_ID(N'dbo.sysdiagrams', N'U'), -1)"), "check constraints");
        var disabled = await ReadSetAsync(db, "SELECT name FROM sys.foreign_keys WHERE (is_disabled=1 OR is_not_trusted=1) AND parent_object_id <> ISNULL(OBJECT_ID(N'dbo.sysdiagrams', N'U'), -1) UNION ALL SELECT name FROM sys.check_constraints WHERE (is_disabled=1 OR is_not_trusted=1) AND parent_object_id <> ISNULL(OBJECT_ID(N'dbo.sysdiagrams', N'U'), -1)");
        Require(disabled.Count == 0, "Disabled or untrusted constraints found.");
        Console.WriteLine($"PASS: {ExpectedTables.Length} tables, {expectedColumns.Count} columns, {expectedPrimaryKeys.Count} PKs, {expectedForeignKeys.Count} FKs, {expectedIndexes.Count} indexes, {expectedAlternateKeys.Count} alternate keys, {expectedChecks.Count} CHECK constraints match SQL Server.");
    }

    internal static async Task<HashSet<string>> ReadSetAsync(AppDbContext db, string sql)
    {
        await db.Database.OpenConnectionAsync();
        await using var command = db.Database.GetDbConnection().CreateCommand();
        command.CommandText = sql;
        var transaction = db.Database.CurrentTransaction;
        if (transaction != null) command.Transaction = transaction.GetDbTransaction();
        await using var reader = await command.ExecuteReaderAsync();
        var result = new HashSet<string>(StringComparer.Ordinal);
        while (await reader.ReadAsync())
            result.Add(string.Join('|', Enumerable.Range(0, reader.FieldCount).Select(i => Convert.ToString(reader.GetValue(i)))));
        return result;
    }

    private static void Compare(HashSet<string> expected, HashSet<string> actual, string subject)
    {
        Require(expected.SetEquals(actual), $"Schema mismatch ({subject}). Missing: {string.Join(';', expected.Except(actual))}. Extra: {string.Join(';', actual.Except(expected))}.");
    }

    private static string NormalizeFilter(string? filter) => (filter ?? "")
        .Replace("(", "").Replace(")", "").Replace(" ", "").ToLowerInvariant();

    private static DeleteBehavior ExpectedDeleteBehavior(string name, string table, string principal, string properties) =>
        (name, table, principal, properties) switch
        {
            ("FK_catalog_look_pins_catalog_looks_look_id", "catalog_look_pins", "catalog_looks", "LookId") => DeleteBehavior.Cascade,
            ("FK_catalog_look_pins_products_product_id", "catalog_look_pins", "products", "ProductId") => DeleteBehavior.Restrict,
            ("FK_product_trend_analyses_products_product_id", "product_trend_analyses", "products", "ProductId") => DeleteBehavior.Cascade,
            _ => DeleteBehavior.NoAction
        };

    internal static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }
}
