BEGIN TRANSACTION;
ALTER TABLE [dbo].[FashionProductDetails] ADD [TagsJson] nvarchar(max) NOT NULL DEFAULT N'[]';

CREATE TABLE [dbo].[CatalogLooks] (
    [Id] int NOT NULL IDENTITY,
    [Title] nvarchar(150) NOT NULL,
    [Caption] nvarchar(2000) NOT NULL,
    [ImageUrl] nvarchar(max) NOT NULL,
    [AuthorId] nvarchar(150) NOT NULL,
    [CreatedAt] datetime2 NOT NULL,
    CONSTRAINT [PK_CatalogLooks] PRIMARY KEY ([Id])
);

CREATE TABLE [dbo].[CatalogStoreSettings] (
    [Id] int NOT NULL IDENTITY,
    [StoreName] nvarchar(150) NOT NULL,
    [LowStockThreshold] int NOT NULL,
    [RecommendationLimit] int NOT NULL,
    [Revision] int NOT NULL,
    CONSTRAINT [PK_CatalogStoreSettings] PRIMARY KEY ([Id])
);

CREATE TABLE [dbo].[CatalogLookPins] (
    [Id] int NOT NULL IDENTITY,
    [LookId] int NOT NULL,
    [ProductId] int NOT NULL,
    [X] decimal(9,6) NOT NULL,
    [Y] decimal(9,6) NOT NULL,
    CONSTRAINT [PK_CatalogLookPins] PRIMARY KEY ([Id]),
    CONSTRAINT [CK_CatalogLookPins_Position] CHECK ([X] >= 0 AND [X] <= 1 AND [Y] >= 0 AND [Y] <= 1),
    CONSTRAINT [FK_CatalogLookPins_CatalogLooks_LookId] FOREIGN KEY ([LookId]) REFERENCES [dbo].[CatalogLooks] ([Id]) ON DELETE CASCADE,
    CONSTRAINT [FK_CatalogLookPins_Products_ProductId] FOREIGN KEY ([ProductId]) REFERENCES [dbo].[Products] ([ProductId]) ON DELETE NO ACTION
);

IF EXISTS (SELECT * FROM [sys].[identity_columns] WHERE [name] IN (N'Id', N'LowStockThreshold', N'RecommendationLimit', N'Revision', N'StoreName') AND [object_id] = OBJECT_ID(N'[dbo].[CatalogStoreSettings]'))
    SET IDENTITY_INSERT [dbo].[CatalogStoreSettings] ON;
INSERT INTO [dbo].[CatalogStoreSettings] ([Id], [LowStockThreshold], [RecommendationLimit], [Revision], [StoreName])
VALUES (1, 5, 6, 0, N'Linen Studio');
IF EXISTS (SELECT * FROM [sys].[identity_columns] WHERE [name] IN (N'Id', N'LowStockThreshold', N'RecommendationLimit', N'Revision', N'StoreName') AND [object_id] = OBJECT_ID(N'[dbo].[CatalogStoreSettings]'))
    SET IDENTITY_INSERT [dbo].[CatalogStoreSettings] OFF;

CREATE UNIQUE INDEX [IX_CatalogLookPins_LookId_ProductId] ON [dbo].[CatalogLookPins] ([LookId], [ProductId]);

CREATE INDEX [IX_CatalogLookPins_ProductId] ON [dbo].[CatalogLookPins] ([ProductId]);

CREATE INDEX [IX_CatalogLooks_CreatedAt] ON [dbo].[CatalogLooks] ([CreatedAt]);

INSERT INTO [__CatalogMigrationsHistory] ([MigrationId], [ProductVersion])
VALUES (N'20261105003715_AddCommunityCatalogAndStoreSettings', N'10.0.12');

COMMIT;
GO

