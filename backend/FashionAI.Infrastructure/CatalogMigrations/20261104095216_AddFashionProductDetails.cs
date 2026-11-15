using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace FashionAI.Infrastructure.CatalogMigrations
{
    /// <inheritdoc />
    public partial class AddFashionProductDetails : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "FashionProductDetails",
                schema: "dbo",
                columns: table => new
                {
                    ProductId = table.Column<int>(type: "int", nullable: false),
                    Sku = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    Style = table.Column<string>(type: "nvarchar(120)", maxLength: 120, nullable: false),
                    Marketplace = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    StoreUrl = table.Column<string>(type: "nvarchar(2048)", maxLength: 2048, nullable: false),
                    ImageUsageConfirmed = table.Column<bool>(type: "bit", nullable: false),
                    Color = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: false),
                    ImageDataUrl = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_FashionProductDetails", x => x.ProductId);
                    table.ForeignKey(
                        name: "FK_FashionProductDetails_Products_ProductId",
                        column: x => x.ProductId,
                        principalSchema: "dbo",
                        principalTable: "Products",
                        principalColumn: "ProductId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_FashionProductDetails_Sku",
                schema: "dbo",
                table: "FashionProductDetails",
                column: "Sku",
                unique: true);
            // Persist the original six fashion examples once; preserve all existing products.
            migrationBuilder.Sql("""
                IF NOT EXISTS (SELECT 1 FROM [dbo].[Categories] WHERE [Slug] = N'fashion-category-1')
                INSERT INTO [dbo].[Categories] ([CategoryName], [Slug], [IsActive], [CreatedAt]) VALUES (N'Áo sơ mi', N'fashion-category-1', 1, SYSUTCDATETIME());
                
                IF NOT EXISTS (SELECT 1 FROM [dbo].[Categories] WHERE [Slug] = N'fashion-category-2')
                INSERT INTO [dbo].[Categories] ([CategoryName], [Slug], [IsActive], [CreatedAt]) VALUES (N'Áo thun', N'fashion-category-2', 1, SYSUTCDATETIME());
                
                IF NOT EXISTS (SELECT 1 FROM [dbo].[Categories] WHERE [Slug] = N'fashion-category-3')
                INSERT INTO [dbo].[Categories] ([CategoryName], [Slug], [IsActive], [CreatedAt]) VALUES (N'Áo khoác', N'fashion-category-3', 1, SYSUTCDATETIME());
                
                IF NOT EXISTS (SELECT 1 FROM [dbo].[Categories] WHERE [Slug] = N'fashion-category-4')
                INSERT INTO [dbo].[Categories] ([CategoryName], [Slug], [IsActive], [CreatedAt]) VALUES (N'Quần dài', N'fashion-category-4', 1, SYSUTCDATETIME());
                
                IF NOT EXISTS (SELECT 1 FROM [dbo].[Categories] WHERE [Slug] = N'fashion-category-5')
                INSERT INTO [dbo].[Categories] ([CategoryName], [Slug], [IsActive], [CreatedAt]) VALUES (N'Đầm', N'fashion-category-5', 1, SYSUTCDATETIME());
                
                IF NOT EXISTS (SELECT 1 FROM [dbo].[Categories] WHERE [Slug] = N'fashion-category-6')
                INSERT INTO [dbo].[Categories] ([CategoryName], [Slug], [IsActive], [CreatedAt]) VALUES (N'Giày dép', N'fashion-category-6', 1, SYSUTCDATETIME());
                
                IF NOT EXISTS (SELECT 1 FROM [dbo].[Categories] WHERE [Slug] = N'fashion-category-7')
                INSERT INTO [dbo].[Categories] ([CategoryName], [Slug], [IsActive], [CreatedAt]) VALUES (N'Phụ kiện', N'fashion-category-7', 1, SYSUTCDATETIME());
                
                IF NOT EXISTS (SELECT 1 FROM [dbo].[FashionProductDetails] WHERE [Sku] = N'LIN-SM-001')
                BEGIN
                    INSERT INTO [dbo].[Products] ([ProductName], [Slug], [Description], [Price], [Stock], [CategoryId], [ImageUrl], [IsActive], [CreatedAt])
                    VALUES (N'Sơ mi Cotton Essential', N'fashion-demo-shirt-cotton-essential', N'Sơ mi cotton thoáng mát, phom dáng tối giản cho ngày thường.', 329000, 0,
                        (SELECT [CategoryId] FROM [dbo].[Categories] WHERE [Slug] = N'fashion-category-1'), N'https://images.unsplash.com/photo-1598033129183-c4f50c736f10?w=400&auto=format&fit=crop&q=80', 1, SYSUTCDATETIME());
                    INSERT INTO [dbo].[FashionProductDetails] ([ProductId], [Sku], [Style], [Marketplace], [StoreUrl], [ImageUsageConfirmed], [Color])
                    VALUES (CONVERT(int, SCOPE_IDENTITY()), N'LIN-SM-001', N'Minimalist', N'Shopee', N'https://shopee.vn/linen-studio/somi-cotton-essential', 1, N'#f2eee8');
                END;
                
                IF NOT EXISTS (SELECT 1 FROM [dbo].[FashionProductDetails] WHERE [Sku] = N'LIN-QT-002')
                BEGIN
                    INSERT INTO [dbo].[Products] ([ProductName], [Slug], [Description], [Price], [Stock], [CategoryId], [ImageUrl], [IsActive], [CreatedAt])
                    VALUES (N'Quần Tailored Straight', N'fashion-demo-trousers-tailored', N'Quần ống đứng dễ phối, phù hợp phong cách công sở hiện đại.', 449000, 0,
                        (SELECT [CategoryId] FROM [dbo].[Categories] WHERE [Slug] = N'fashion-category-4'), N'https://images.unsplash.com/photo-1506629905607-d9a8f6f5c5a1?w=400&auto=format&fit=crop&q=80', 1, SYSUTCDATETIME());
                    INSERT INTO [dbo].[FashionProductDetails] ([ProductId], [Sku], [Style], [Marketplace], [StoreUrl], [ImageUsageConfirmed], [Color])
                    VALUES (CONVERT(int, SCOPE_IDENTITY()), N'LIN-QT-002', N'Minimalist', N'Lazada', N'https://www.lazada.vn/products/linen-studio-tailored-straight', 1, N'#4b4948');
                END;
                
                IF NOT EXISTS (SELECT 1 FROM [dbo].[FashionProductDetails] WHERE [Sku] = N'LIN-BL-003')
                BEGIN
                    INSERT INTO [dbo].[Products] ([ProductName], [Slug], [Description], [Price], [Stock], [CategoryId], [ImageUrl], [IsActive], [CreatedAt])
                    VALUES (N'Blazer Linen Sand', N'fashion-demo-blazer-sand', N'Blazer linen màu cát nhẹ nhàng, phù hợp đi làm và dạo phố.', 499000, 0,
                        (SELECT [CategoryId] FROM [dbo].[Categories] WHERE [Slug] = N'fashion-category-3'), N'https://images.unsplash.com/photo-1591047139829-d91aecb6caea?w=400&auto=format&fit=crop&q=80', 1, SYSUTCDATETIME());
                    INSERT INTO [dbo].[FashionProductDetails] ([ProductId], [Sku], [Style], [Marketplace], [StoreUrl], [ImageUsageConfirmed], [Color])
                    VALUES (CONVERT(int, SCOPE_IDENTITY()), N'LIN-BL-003', N'Smart casual', N'Shopee', N'https://shopee.vn/linen-studio/blazer-linen-sand', 1, N'#c9b39a');
                END;
                
                IF NOT EXISTS (SELECT 1 FROM [dbo].[FashionProductDetails] WHERE [Sku] = N'LIN-GY-004')
                BEGIN
                    INSERT INTO [dbo].[Products] ([ProductName], [Slug], [Description], [Price], [Stock], [CategoryId], [ImageUrl], [IsActive], [CreatedAt])
                    VALUES (N'Loafer Classic', N'fashion-demo-loafer-classic', N'Giày loafer cổ điển với thiết kế thanh lịch, dễ phối đồ.', 499000, 0,
                        (SELECT [CategoryId] FROM [dbo].[Categories] WHERE [Slug] = N'fashion-category-6'), N'https://images.unsplash.com/photo-1531310197839-ccf54634509e?w=400&auto=format&fit=crop&q=80', 1, SYSUTCDATETIME());
                    INSERT INTO [dbo].[FashionProductDetails] ([ProductId], [Sku], [Style], [Marketplace], [StoreUrl], [ImageUsageConfirmed], [Color])
                    VALUES (CONVERT(int, SCOPE_IDENTITY()), N'LIN-GY-004', N'Classic', N'Shopee', N'https://shopee.vn/linen-studio/loafer-classic', 1, N'#5b514c');
                END;
                
                IF NOT EXISTS (SELECT 1 FROM [dbo].[FashionProductDetails] WHERE [Sku] = N'LIN-AO-005')
                BEGIN
                    INSERT INTO [dbo].[Products] ([ProductName], [Slug], [Description], [Price], [Stock], [CategoryId], [ImageUrl], [IsActive], [CreatedAt])
                    VALUES (N'Áo thun Basic Tee', N'fashion-demo-basic-tee', N'Áo thun cotton cơ bản, mềm mại và thoải mái khi vận động.', 199000, 0,
                        (SELECT [CategoryId] FROM [dbo].[Categories] WHERE [Slug] = N'fashion-category-2'), N'https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?w=400&auto=format&fit=crop&q=80', 0, SYSUTCDATETIME());
                    INSERT INTO [dbo].[FashionProductDetails] ([ProductId], [Sku], [Style], [Marketplace], [StoreUrl], [ImageUsageConfirmed], [Color])
                    VALUES (CONVERT(int, SCOPE_IDENTITY()), N'LIN-AO-005', N'Casual', N'Lazada', N'https://www.lazada.vn/products/linen-studio-basic-tee', 1, N'#e8e5df');
                END;
                
                IF NOT EXISTS (SELECT 1 FROM [dbo].[FashionProductDetails] WHERE [Sku] = N'LIN-DA-006')
                BEGIN
                    INSERT INTO [dbo].[Products] ([ProductName], [Slug], [Description], [Price], [Stock], [CategoryId], [ImageUrl], [IsActive], [CreatedAt])
                    VALUES (N'Đầm Linen Midi', N'fashion-demo-linen-midi-dress', N'Đầm linen midi nhẹ thoáng cho những ngày nắng.', 599000, 0,
                        (SELECT [CategoryId] FROM [dbo].[Categories] WHERE [Slug] = N'fashion-category-5'), N'https://images.unsplash.com/photo-1595777457583-95e059d581b8?w=400&auto=format&fit=crop&q=80', 1, SYSUTCDATETIME());
                    INSERT INTO [dbo].[FashionProductDetails] ([ProductId], [Sku], [Style], [Marketplace], [StoreUrl], [ImageUsageConfirmed], [Color])
                    VALUES (CONVERT(int, SCOPE_IDENTITY()), N'LIN-DA-006', N'Minimalist', N'Shopee', N'https://shopee.vn/linen-studio/dam-linen-midi', 1, N'#c9b39a');
                END;
                """);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "FashionProductDetails",
                schema: "dbo");
        }
    }
}
