using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace FashionAI.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class AddProductCategories : Migration
    {
        // The canonical initial migration already creates product_categories and
        // products.category_id. This backdated migration came from the older
        // Products/Categories schema and must not add a second required FK.
        private const string CanonicalGuard = """
            DECLARE @canonical bit = CASE
                WHEN OBJECT_ID(N'dbo.product_categories', N'U') IS NOT NULL
                  OR COL_LENGTH(N'dbo.products', N'category_id') IS NOT NULL THEN 1 ELSE 0 END;
            IF @canonical = 1
            BEGIN
                IF OBJECT_ID(N'dbo.product_categories', N'U') IS NULL
                   OR OBJECT_ID(N'dbo.products', N'U') IS NULL
                   OR NOT EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'dbo.products') AND name = N'category_id' AND TYPE_NAME(user_type_id) = N'int' AND is_nullable = 0)
                   OR NOT EXISTS (SELECT 1 FROM sys.foreign_keys f
                       JOIN sys.foreign_key_columns fc ON fc.constraint_object_id = f.object_id
                       JOIN sys.columns c ON c.object_id = fc.parent_object_id AND c.column_id = fc.parent_column_id
                       JOIN sys.columns rc ON rc.object_id = fc.referenced_object_id AND rc.column_id = fc.referenced_column_id
                       WHERE f.parent_object_id = OBJECT_ID(N'dbo.products')
                         AND f.referenced_object_id = OBJECT_ID(N'dbo.product_categories')
                         AND c.name = N'category_id' AND rc.name = N'id'
                         AND f.is_disabled = 0 AND f.is_not_trusted = 0
                         AND f.delete_referential_action = 0 AND f.update_referential_action = 0
                         AND (SELECT COUNT(*) FROM sys.foreign_key_columns all_columns WHERE all_columns.constraint_object_id = f.object_id) = 1)
                    THROW 51001, 'Canonical category schema is incomplete or its foreign key is not trusted. No legacy category changes were made.', 1;

                IF OBJECT_ID(N'dbo.Categories', N'U') IS NOT NULL
                   OR COL_LENGTH(N'dbo.products', N'CategoryId') IS NOT NULL
                    THROW 51002, 'Canonical and legacy category schemas coexist. Review them before migration; no category changes were made.', 1;
            END;
            """;

        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql(CanonicalGuard + """

                IF @canonical = 0
                BEGIN
                    EXEC(N'ALTER TABLE [Products] ADD [CategoryId] int NOT NULL DEFAULT 0;');
                    EXEC(N'CREATE TABLE [Categories] (
                        [Id] int NOT NULL IDENTITY,
                        [Name] nvarchar(150) NOT NULL,
                        [Slug] nvarchar(150) NOT NULL,
                        [Description] nvarchar(max) NULL,
                        [ParentCategoryId] int NULL,
                        [IsActive] bit NOT NULL DEFAULT CAST(1 AS bit),
                        [CreatedAt] datetime2 NOT NULL DEFAULT (SYSUTCDATETIME()),
                        CONSTRAINT [PK_Categories] PRIMARY KEY ([Id]),
                        CONSTRAINT [FK_Categories_Categories_ParentCategoryId] FOREIGN KEY ([ParentCategoryId]) REFERENCES [Categories] ([Id]) ON DELETE NO ACTION
                    );');
                    -- Compile this update after adding the legacy column/table.
                    EXEC(N'IF EXISTS (SELECT 1 FROM [Products])
                    BEGIN
                        INSERT INTO [Categories] ([Name], [Slug], [IsActive])
                        VALUES (N''Chưa phân loại'', N''chua-phan-loai'', 1);
                        DECLARE @categoryId int = CONVERT(int, SCOPE_IDENTITY());
                        UPDATE [Products] SET [CategoryId] = @categoryId;
                    END;');
                    EXEC(N'CREATE INDEX [IX_Products_CategoryId] ON [Products] ([CategoryId]);');
                    EXEC(N'CREATE INDEX [IX_Categories_ParentCategoryId] ON [Categories] ([ParentCategoryId]);');
                    EXEC(N'CREATE UNIQUE INDEX [IX_Categories_Slug] ON [Categories] ([Slug]);');
                    EXEC(N'ALTER TABLE [Products] ADD CONSTRAINT [FK_Products_Categories_CategoryId] FOREIGN KEY ([CategoryId]) REFERENCES [Categories] ([Id]) ON DELETE NO ACTION;');
                END;
                """);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql(CanonicalGuard + """

                IF @canonical = 0
                BEGIN
                    EXEC(N'ALTER TABLE [Products] DROP CONSTRAINT [FK_Products_Categories_CategoryId];');
                    EXEC(N'DROP TABLE [Categories];');
                    EXEC(N'DROP INDEX [IX_Products_CategoryId] ON [Products];');
                    -- SQL Server names this migration's default constraint automatically.
                    DECLARE @defaultName sysname;
                    SELECT @defaultName = dc.name FROM sys.default_constraints dc
                    JOIN sys.columns c ON c.object_id = dc.parent_object_id AND c.column_id = dc.parent_column_id
                    WHERE dc.parent_object_id = OBJECT_ID(N'Products') AND c.name = N'CategoryId';
                    IF @defaultName IS NOT NULL
                    BEGIN
                        DECLARE @dropDefault nvarchar(max) = N'ALTER TABLE [Products] DROP CONSTRAINT ' + QUOTENAME(@defaultName);
                        EXEC(@dropDefault);
                    END;
                    EXEC(N'ALTER TABLE [Products] DROP COLUMN [CategoryId];');
                END;
                """);
        }
    }
}
