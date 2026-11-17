BEGIN TRANSACTION;
ALTER TABLE [Products] ADD [CategoryId] int NOT NULL DEFAULT 0;

CREATE TABLE [Categories] (
    [Id] int NOT NULL IDENTITY,
    [Name] nvarchar(150) NOT NULL,
    [Slug] nvarchar(150) NOT NULL,
    [Description] nvarchar(max) NULL,
    [ParentCategoryId] int NULL,
    [IsActive] bit NOT NULL DEFAULT CAST(1 AS bit),
    [CreatedAt] datetime2 NOT NULL DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_Categories] PRIMARY KEY ([Id]),
    CONSTRAINT [FK_Categories_Categories_ParentCategoryId] FOREIGN KEY ([ParentCategoryId]) REFERENCES [Categories] ([Id]) ON DELETE NO ACTION
);

IF EXISTS (SELECT 1 FROM [Products])
BEGIN
    INSERT INTO [Categories] ([Name], [Slug], [IsActive])
    VALUES (N'Chưa phân loại', N'chua-phan-loai', 1);
    DECLARE @categoryId int = CONVERT(int, SCOPE_IDENTITY());
    UPDATE [Products] SET [CategoryId] = @categoryId;
END

CREATE INDEX [IX_Products_CategoryId] ON [Products] ([CategoryId]);

CREATE INDEX [IX_Categories_ParentCategoryId] ON [Categories] ([ParentCategoryId]);

CREATE UNIQUE INDEX [IX_Categories_Slug] ON [Categories] ([Slug]);

ALTER TABLE [Products] ADD CONSTRAINT [FK_Products_Categories_CategoryId] FOREIGN KEY ([CategoryId]) REFERENCES [Categories] ([Id]) ON DELETE NO ACTION;

INSERT INTO [__EFMigrationsHistory] ([MigrationId], [ProductVersion])
VALUES (N'20261104070808_AddProductCategories', N'10.0.12');

COMMIT;
GO

