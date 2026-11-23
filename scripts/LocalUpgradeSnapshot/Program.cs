using System.Text.Json;
using Microsoft.Data.SqlClient;

// Records hashes of existing columns, never row contents, for a local upgrade rehearsal.
var cs = new SqlConnectionStringBuilder(Environment.GetEnvironmentVariable("ConnectionStrings__DefaultConnection"));
if (Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT") != "Development" ||
    cs.DataSource != "127.0.0.1,1433" ||
    !(cs.InitialCatalog == "fashionai_db" || cs.InitialCatalog.StartsWith("fashionai_migration_", StringComparison.Ordinal)))
    throw new InvalidOperationException("Only the local application or migration rehearsal database is allowed.");
if (args.Length != 2 || args[0] is not ("snapshot" or "verify"))
    throw new ArgumentException("Usage: snapshot|verify <json-file>");
await using var connection = new SqlConnection(cs.ConnectionString);
await connection.OpenAsync();
var tables = new List<TableSnapshot>();
if (args[0] == "snapshot")
{
    await using var command = connection.CreateCommand();
    command.CommandText = "SELECT name FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo') AND name<>'__EFMigrationsHistory' ORDER BY name";
    await using (var reader = await command.ExecuteReaderAsync())
        while (await reader.ReadAsync()) tables.Add(new(reader.GetString(0), [], [], 0, ""));
    for (var i = 0; i < tables.Count; i++)
    {
        var table = tables[i];
        var columns = new List<string>();
        command.CommandText = "SELECT name FROM sys.columns WHERE object_id=OBJECT_ID(@table) ORDER BY column_id";
        command.Parameters.AddWithValue("@table", $"dbo.{table.Name}");
        await using (var reader = await command.ExecuteReaderAsync())
            while (await reader.ReadAsync()) columns.Add(reader.GetString(0));
        var keys = new List<string>();
        command.CommandText = "SELECT c.name FROM sys.indexes i JOIN sys.index_columns ic ON i.object_id=ic.object_id AND i.index_id=ic.index_id JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id WHERE i.is_primary_key=1 AND i.object_id=OBJECT_ID(@table) ORDER BY ic.key_ordinal";
        await using (var reader = await command.ExecuteReaderAsync())
            while (await reader.ReadAsync()) keys.Add(reader.GetString(0));
        command.Parameters.Clear();
        if (keys.Count == 0) throw new InvalidOperationException("Snapshot requires primary keys.");
        tables[i] = await ReadSnapshotAsync(table with { Columns = columns, Keys = keys });
    }
    await File.WriteAllTextAsync(args[1], JsonSerializer.Serialize(tables, new JsonSerializerOptions { WriteIndented = true }));
    Console.WriteLine($"PASS: recorded row counts and SHA-256 for {tables.Count} existing tables; no row contents exported.");
}
else
{
    tables = JsonSerializer.Deserialize<List<TableSnapshot>>(await File.ReadAllTextAsync(args[1]))!;
    foreach (var table in tables)
    {
        var current = await ReadSnapshotAsync(table);
        if (current.Count != table.Count || current.Hash != table.Hash)
            throw new InvalidOperationException($"Existing data changed in {table.Name}: expected {table.Count} rows; found {current.Count}.");
    }
    Console.WriteLine($"PASS: all {tables.Count} original tables retain identical row counts and hashes of every original column.");
}

async Task<TableSnapshot> ReadSnapshotAsync(TableSnapshot table)
{
    static string Quote(string identifier) => "[" + identifier.Replace("]", "]]", StringComparison.Ordinal) + "]";
    var name = "[dbo]." + Quote(table.Name);
    await using var command = connection.CreateCommand();
    command.CommandTimeout = 120;
    command.CommandText = $"SELECT COUNT_BIG(*), CONVERT(varchar(64), HASHBYTES('SHA2_256', COALESCE((SELECT {string.Join(',', table.Columns.Select(Quote))} FROM {name} ORDER BY {string.Join(',', table.Keys.Select(Quote))} FOR JSON PATH, INCLUDE_NULL_VALUES), '[]')), 2) FROM {name}";
    await using var reader = await command.ExecuteReaderAsync();
    await reader.ReadAsync();
    return table with { Count = reader.GetInt64(0), Hash = reader.GetString(1) };
}

internal sealed record TableSnapshot(string Name, List<string> Columns, List<string> Keys, long Count, string Hash);
