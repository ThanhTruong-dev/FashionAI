using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

#pragma warning disable CA1814 // Prefer jagged arrays over multidimensional

namespace FashionAI.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class AddMasterDataCatalogsPreservingExistingIds : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // This migration extends the inspected Account/Community baseline. Do not
            // use it to repair an unrelated database or to bootstrap the old forked lineage.
            migrationBuilder.Sql("""
                IF NOT EXISTS (SELECT 1 FROM [dbo].[__EFMigrationsHistory]
                    WHERE [MigrationId] = N'20261105145149_AddAccountAndCommunityEnhancements')
                    THROW 51200, 'Account/Community baseline is required before Master Data.', 1;
                IF NOT EXISTS (SELECT 1 FROM [dbo].[__EFMigrationsHistory]
                    WHERE [MigrationId] = N'20261105085240_AddAdminModerationReason')
                    THROW 51201, 'Reconcile the already-present Reason migration before Master Data.', 1;
                IF NOT EXISTS (SELECT 1 FROM sys.columns c JOIN sys.types t ON c.user_type_id = t.user_type_id
                    WHERE c.object_id = OBJECT_ID(N'dbo.admin_moderation_actions') AND c.name = N'reason'
                        AND t.name = N'nvarchar' AND c.max_length = 4000 AND c.is_nullable = 1)
                    THROW 51202, 'Reason column must already be nvarchar(2000) NULL.', 1;
                """);

            migrationBuilder.AddColumn<string>(
                name: "code",
                schema: "dbo",
                table: "styles",
                type: "nvarchar(100)",
                maxLength: 100,
                nullable: true);

            migrationBuilder.AddColumn<DateTime>(
                name: "created_at",
                schema: "dbo",
                table: "styles",
                type: "datetime2",
                nullable: false,
                defaultValueSql: "SYSUTCDATETIME()");

            migrationBuilder.AddColumn<int>(
                name: "display_order",
                schema: "dbo",
                table: "styles",
                type: "int",
                nullable: false,
                defaultValue: 0);

            migrationBuilder.AddColumn<DateTime>(
                name: "updated_at",
                schema: "dbo",
                table: "styles",
                type: "datetime2",
                nullable: false,
                defaultValueSql: "SYSUTCDATETIME()");

            migrationBuilder.AddColumn<string>(
                name: "code",
                schema: "dbo",
                table: "product_categories",
                type: "nvarchar(100)",
                maxLength: 100,
                nullable: true);

            migrationBuilder.AddColumn<DateTime>(
                name: "created_at",
                schema: "dbo",
                table: "product_categories",
                type: "datetime2",
                nullable: false,
                defaultValueSql: "SYSUTCDATETIME()");

            migrationBuilder.AddColumn<string>(
                name: "description",
                schema: "dbo",
                table: "product_categories",
                type: "nvarchar(2000)",
                maxLength: 2000,
                nullable: true);

            migrationBuilder.AddColumn<int>(
                name: "display_order",
                schema: "dbo",
                table: "product_categories",
                type: "int",
                nullable: false,
                defaultValue: 0);

            migrationBuilder.AddColumn<bool>(
                name: "is_active",
                schema: "dbo",
                table: "product_categories",
                type: "bit",
                nullable: false,
                defaultValue: true);

            migrationBuilder.AddColumn<DateTime>(
                name: "updated_at",
                schema: "dbo",
                table: "product_categories",
                type: "datetime2",
                nullable: false,
                defaultValueSql: "SYSUTCDATETIME()");

            migrationBuilder.CreateTable(
                name: "occasions",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    display_name = table.Column<string>(type: "nvarchar(150)", maxLength: 150, nullable: false),
                    code = table.Column<string>(type: "nvarchar(24)", maxLength: 24, nullable: false),
                    description = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: true),
                    display_order = table.Column<int>(type: "int", nullable: false, defaultValue: 0),
                    is_active = table.Column<bool>(type: "bit", nullable: false, defaultValue: true),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "SYSUTCDATETIME()"),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "SYSUTCDATETIME()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_occasions", x => x.id);
                });

            migrationBuilder.InsertData(
                schema: "dbo",
                table: "occasions",
                columns: new[] { "id", "code", "created_at", "description", "display_name", "display_order", "is_active", "updated_at" },
                values: new object[,]
                {
                    { 1, "work", new DateTime(2026, 1, 1, 0, 0, 0, 0, DateTimeKind.Utc), null, "Đi làm", 1, true, new DateTime(2026, 1, 1, 0, 0, 0, 0, DateTimeKind.Utc) },
                    { 2, "casual", new DateTime(2026, 1, 1, 0, 0, 0, 0, DateTimeKind.Utc), null, "Đi chơi", 2, true, new DateTime(2026, 1, 1, 0, 0, 0, 0, DateTimeKind.Utc) },
                    { 3, "event", new DateTime(2026, 1, 1, 0, 0, 0, 0, DateTimeKind.Utc), null, "Sự kiện", 3, true, new DateTime(2026, 1, 1, 0, 0, 0, 0, DateTimeKind.Utc) },
                    { 4, "travel", new DateTime(2026, 1, 1, 0, 0, 0, 0, DateTimeKind.Utc), null, "Du lịch", 4, true, new DateTime(2026, 1, 1, 0, 0, 0, 0, DateTimeKind.Utc) },
                    { 5, "formal", new DateTime(2026, 1, 1, 0, 0, 0, 0, DateTimeKind.Utc), null, "Trang trọng", 5, true, new DateTime(2026, 1, 1, 0, 0, 0, 0, DateTimeKind.Utc) }
                });

            // SQL Server must compile these statements after the new columns exist,
            // including when EF emits all operations into one idempotent SQL batch.
            DeferredSql(migrationBuilder, """
                DECLARE @styleRows bigint, @categoryRows bigint;
                SELECT @styleRows = COUNT_BIG(*) FROM [dbo].[styles] WITH (TABLOCKX, HOLDLOCK);
                SELECT @categoryRows = COUNT_BIG(*) FROM [dbo].[product_categories] WITH (TABLOCKX, HOLDLOCK);

                DECLARE @styles TABLE (id int PRIMARY KEY, name nvarchar(100), code nvarchar(100), sort int);
                INSERT INTO @styles VALUES
                    (1,N'Minimalist',N'minimalist',1), (2,N'Smart Casual',N'smart-casual',2),
                    (3,N'Streetwear',N'streetwear',3), (4,N'Vintage',N'vintage',4),
                    (5,N'Feminine',N'feminine',5), (6,N'Sporty',N'sporty',6), (7,N'Classic',N'classic',7);
                IF EXISTS (SELECT 1 FROM @styles expected LEFT JOIN [dbo].[styles] actual ON actual.id = expected.id
                    WHERE actual.id IS NULL OR actual.name <> expected.name)
                    THROW 51203, 'Style IDs 1-7 do not match the inspected baseline. Review before backfill.', 1;

                UPDATE actual
                    SET code = COALESCE(expected.code, CONCAT(N'style-', actual.id)),
                        display_order = COALESCE(expected.sort, 0)
                    FROM [dbo].[styles] actual LEFT JOIN @styles expected ON actual.id = expected.id;

                DECLARE @categories TABLE (name nvarchar(150), code nvarchar(100), sort int);
                INSERT INTO @categories VALUES
                    (N'Áo sơ mi',N'shirt',1), (N'Áo thun / Áo tank',N'top',2),
                    (N'Quần',N'trousers',3), (N'Áo khoác',N'outerwear',4),
                    (N'Giày',N'shoes',5), (N'Phụ kiện',N'accessories',6);
                -- Existing category identities, names and parent links are never changed.
                UPDATE actual
                    SET code = CASE WHEN LOWER(LTRIM(RTRIM(actual.name))) = N'tops' THEN N'top'
                                    ELSE COALESCE(expected.code, CONCAT(N'category-', actual.id)) END,
                        display_order = CASE WHEN LOWER(LTRIM(RTRIM(actual.name))) = N'tops' THEN 2
                                             ELSE COALESCE(expected.sort, 0) END
                    FROM [dbo].[product_categories] actual LEFT JOIN @categories expected ON actual.name = expected.name;
                IF EXISTS (SELECT code FROM [dbo].[styles] GROUP BY code HAVING COUNT_BIG(*) > 1)
                    OR EXISTS (SELECT code FROM [dbo].[product_categories] GROUP BY code HAVING COUNT_BIG(*) > 1)
                    THROW 51204, 'Backfill produced duplicate codes under the database collation. No rows may be merged.', 1;
                IF EXISTS (SELECT 1 FROM [dbo].[product_categories] WHERE id = 1002 AND (name <> N'Tops' OR code <> N'top'))
                    THROW 51205, 'Category 1002 must retain its original identity/name and the top code.', 1;
                IF EXISTS (SELECT 1 FROM @categories expected JOIN [dbo].[product_categories] actual ON actual.name = expected.name
                    WHERE actual.code <> expected.code)
                    THROW 51206, 'A default category name is already used by another code. Review instead of overwriting.', 1;
                INSERT INTO [dbo].[product_categories] (name,code,display_order,is_active)
                    SELECT expected.name,expected.code,expected.sort,1 FROM @categories expected
                    WHERE NOT EXISTS (SELECT 1 FROM [dbo].[product_categories] actual WHERE actual.code = expected.code);

                -- Preserve every valid legacy occasion token without rewriting product/AI data.
                DECLARE @tokens TABLE (code nvarchar(4000) COLLATE DATABASE_DEFAULT);
                INSERT INTO @tokens(code)
                    SELECT LOWER(LTRIM(RTRIM(value))) FROM [dbo].[products]
                        CROSS APPLY OPENJSON(occasions_json) WHERE type = 1
                    UNION
                    SELECT LOWER(LTRIM(RTRIM(value))) FROM [dbo].[fashion_profiles]
                        CROSS APPLY STRING_SPLIT(occasion, ',');
                IF EXISTS (SELECT 1 FROM @tokens WHERE LEN(code) > 24 OR code = N''
                    OR code COLLATE Latin1_General_100_BIN2 LIKE N'%[^a-z0-9-]%'
                    OR code LIKE N'-%' OR code LIKE N'%-' OR code LIKE N'%--%')
                    THROW 51207, 'A legacy occasion token needs explicit mapping; source values were not changed.', 1;
                INSERT INTO [dbo].[occasions] (display_name,code,display_order,is_active)
                    SELECT DISTINCT token.code,token.code,0,1 FROM @tokens token
                    WHERE NOT EXISTS (SELECT 1 FROM [dbo].[occasions] existing WHERE existing.code = token.code);

                IF EXISTS (SELECT 1 FROM [dbo].[styles] WHERE code IS NULL OR LTRIM(RTRIM(code)) = N'')
                    OR EXISTS (SELECT 1 FROM [dbo].[product_categories] WHERE code IS NULL OR LTRIM(RTRIM(code)) = N'')
                    OR EXISTS (SELECT code FROM [dbo].[occasions] GROUP BY code HAVING COUNT_BIG(*) > 1)
                    THROW 51208, 'Master Data codes must be present and unique before enforcing indexes.', 1;
                """);

            migrationBuilder.AlterColumn<string>(
                name: "code", schema: "dbo", table: "styles", type: "nvarchar(100)",
                maxLength: 100, nullable: false, oldClrType: typeof(string),
                oldType: "nvarchar(100)", oldMaxLength: 100, oldNullable: true);
            migrationBuilder.AlterColumn<string>(
                name: "code", schema: "dbo", table: "product_categories", type: "nvarchar(100)",
                maxLength: 100, nullable: false, oldClrType: typeof(string),
                oldType: "nvarchar(100)", oldMaxLength: 100, oldNullable: true);

            migrationBuilder.CreateIndex(
                name: "IX_styles_code",
                schema: "dbo",
                table: "styles",
                column: "code",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_product_categories_code",
                schema: "dbo",
                table: "product_categories",
                column: "code",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_occasions_code",
                schema: "dbo",
                table: "occasions",
                column: "code",
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            // Dropping these columns/table would discard post-migration catalogue data.
            // Rollback requires a reviewed backup/restore or forward corrective plan.
            migrationBuilder.Sql("THROW 51209, 'Automatic Master Data downgrade is disabled to preserve data. Use the reviewed rollback plan.', 1;");
        }

        private static void DeferredSql(MigrationBuilder migrationBuilder, string sql) =>
            migrationBuilder.Sql("EXEC(N'" + sql.Replace("'", "''") + "');");
    }
}
