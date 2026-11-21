using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace FashionAI.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class UnifyCatalogWithAppDbContext : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<bool>(
                name: "image_usage_confirmed",
                schema: "dbo",
                table: "products",
                type: "bit",
                nullable: false,
                defaultValue: false);

            migrationBuilder.AddColumn<string>(
                name: "marketplace",
                schema: "dbo",
                table: "products",
                type: "nvarchar(50)",
                maxLength: 50,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "sku",
                schema: "dbo",
                table: "products",
                type: "nvarchar(100)",
                maxLength: 100,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "slug",
                schema: "dbo",
                table: "products",
                type: "nvarchar(200)",
                maxLength: 200,
                nullable: true);

            migrationBuilder.AddColumn<int>(
                name: "stock",
                schema: "dbo",
                table: "products",
                type: "int",
                nullable: false,
                defaultValue: 0);

            migrationBuilder.AlterColumn<string>(
                name: "image_url",
                schema: "dbo",
                table: "product_images",
                type: "nvarchar(max)",
                nullable: false,
                oldClrType: typeof(string),
                oldType: "nvarchar(2048)",
                oldMaxLength: 2048);

            migrationBuilder.AlterColumn<string>(
                name: "code",
                schema: "dbo",
                table: "product_categories",
                type: "nvarchar(150)",
                maxLength: 150,
                nullable: false,
                oldClrType: typeof(string),
                oldType: "nvarchar(100)",
                oldMaxLength: 100);

            migrationBuilder.CreateTable(
                name: "catalog_looks",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    title = table.Column<string>(type: "nvarchar(150)", maxLength: 150, nullable: false),
                    caption = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: false),
                    image_url = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    author_id = table.Column<string>(type: "nvarchar(150)", maxLength: 150, nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "SYSUTCDATETIME()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_catalog_looks", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "catalog_store_settings",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    store_name = table.Column<string>(type: "nvarchar(150)", maxLength: 150, nullable: false),
                    low_stock_threshold = table.Column<int>(type: "int", nullable: false),
                    recommendation_limit = table.Column<int>(type: "int", nullable: false),
                    revision = table.Column<int>(type: "int", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_catalog_store_settings", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "catalog_look_pins",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    look_id = table.Column<int>(type: "int", nullable: false),
                    product_id = table.Column<int>(type: "int", nullable: false),
                    x = table.Column<decimal>(type: "decimal(9,6)", precision: 9, scale: 6, nullable: false),
                    y = table.Column<decimal>(type: "decimal(9,6)", precision: 9, scale: 6, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_catalog_look_pins", x => x.id);
                    table.CheckConstraint("CK_catalog_look_pins_position", "[x] >= 0 AND [x] <= 1 AND [y] >= 0 AND [y] <= 1");
                    table.ForeignKey(
                        name: "FK_catalog_look_pins_catalog_looks_look_id",
                        column: x => x.look_id,
                        principalSchema: "dbo",
                        principalTable: "catalog_looks",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_catalog_look_pins_products_product_id",
                        column: x => x.product_id,
                        principalSchema: "dbo",
                        principalTable: "products",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.InsertData(
                schema: "dbo",
                table: "catalog_store_settings",
                columns: new[] { "id", "low_stock_threshold", "recommendation_limit", "revision", "store_name" },
                values: new object[] { 1, 5, 6, 0, "Linen Studio" });

            migrationBuilder.CreateIndex(
                name: "IX_products_sku",
                schema: "dbo",
                table: "products",
                column: "sku",
                unique: true,
                filter: "[sku] IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "IX_products_slug",
                schema: "dbo",
                table: "products",
                column: "slug",
                unique: true,
                filter: "[slug] IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "IX_catalog_look_pins_look_id_product_id",
                schema: "dbo",
                table: "catalog_look_pins",
                columns: new[] { "look_id", "product_id" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_catalog_look_pins_product_id",
                schema: "dbo",
                table: "catalog_look_pins",
                column: "product_id");

            migrationBuilder.CreateIndex(
                name: "IX_catalog_looks_created_at",
                schema: "dbo",
                table: "catalog_looks",
                column: "created_at");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "catalog_look_pins",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "catalog_store_settings",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "catalog_looks",
                schema: "dbo");

            migrationBuilder.DropIndex(
                name: "IX_products_sku",
                schema: "dbo",
                table: "products");

            migrationBuilder.DropIndex(
                name: "IX_products_slug",
                schema: "dbo",
                table: "products");

            migrationBuilder.DropColumn(
                name: "image_usage_confirmed",
                schema: "dbo",
                table: "products");

            migrationBuilder.DropColumn(
                name: "marketplace",
                schema: "dbo",
                table: "products");

            migrationBuilder.DropColumn(
                name: "sku",
                schema: "dbo",
                table: "products");

            migrationBuilder.DropColumn(
                name: "slug",
                schema: "dbo",
                table: "products");

            migrationBuilder.DropColumn(
                name: "stock",
                schema: "dbo",
                table: "products");

            migrationBuilder.AlterColumn<string>(
                name: "image_url",
                schema: "dbo",
                table: "product_images",
                type: "nvarchar(2048)",
                maxLength: 2048,
                nullable: false,
                oldClrType: typeof(string),
                oldType: "nvarchar(max)");

            migrationBuilder.AlterColumn<string>(
                name: "code",
                schema: "dbo",
                table: "product_categories",
                type: "nvarchar(100)",
                maxLength: 100,
                nullable: false,
                oldClrType: typeof(string),
                oldType: "nvarchar(150)",
                oldMaxLength: 150);

        }
    }
}
