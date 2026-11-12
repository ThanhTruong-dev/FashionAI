using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace FashionAI.Infrastructure.CatalogMigrations
{
    /// <inheritdoc />
    public partial class AddCommunityCatalogAndStoreSettings : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "TagsJson",
                schema: "dbo",
                table: "FashionProductDetails",
                type: "nvarchar(max)",
                nullable: false,
                defaultValue: "[]");

            migrationBuilder.CreateTable(
                name: "CatalogLooks",
                schema: "dbo",
                columns: table => new
                {
                    Id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    Title = table.Column<string>(type: "nvarchar(150)", maxLength: 150, nullable: false),
                    Caption = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: false),
                    ImageUrl = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    AuthorId = table.Column<string>(type: "nvarchar(150)", maxLength: 150, nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_CatalogLooks", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "CatalogStoreSettings",
                schema: "dbo",
                columns: table => new
                {
                    Id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    StoreName = table.Column<string>(type: "nvarchar(150)", maxLength: 150, nullable: false),
                    LowStockThreshold = table.Column<int>(type: "int", nullable: false),
                    RecommendationLimit = table.Column<int>(type: "int", nullable: false),
                    Revision = table.Column<int>(type: "int", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_CatalogStoreSettings", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "CatalogLookPins",
                schema: "dbo",
                columns: table => new
                {
                    Id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    LookId = table.Column<int>(type: "int", nullable: false),
                    ProductId = table.Column<int>(type: "int", nullable: false),
                    X = table.Column<decimal>(type: "decimal(9,6)", precision: 9, scale: 6, nullable: false),
                    Y = table.Column<decimal>(type: "decimal(9,6)", precision: 9, scale: 6, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_CatalogLookPins", x => x.Id);
                    table.CheckConstraint("CK_CatalogLookPins_Position", "[X] >= 0 AND [X] <= 1 AND [Y] >= 0 AND [Y] <= 1");
                    table.ForeignKey(
                        name: "FK_CatalogLookPins_CatalogLooks_LookId",
                        column: x => x.LookId,
                        principalSchema: "dbo",
                        principalTable: "CatalogLooks",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_CatalogLookPins_Products_ProductId",
                        column: x => x.ProductId,
                        principalSchema: "dbo",
                        principalTable: "Products",
                        principalColumn: "ProductId",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.InsertData(
                schema: "dbo",
                table: "CatalogStoreSettings",
                columns: new[] { "Id", "LowStockThreshold", "RecommendationLimit", "Revision", "StoreName" },
                values: new object[] { 1, 5, 6, 0, "Linen Studio" });

            migrationBuilder.CreateIndex(
                name: "IX_CatalogLookPins_LookId_ProductId",
                schema: "dbo",
                table: "CatalogLookPins",
                columns: new[] { "LookId", "ProductId" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_CatalogLookPins_ProductId",
                schema: "dbo",
                table: "CatalogLookPins",
                column: "ProductId");

            migrationBuilder.CreateIndex(
                name: "IX_CatalogLooks_CreatedAt",
                schema: "dbo",
                table: "CatalogLooks",
                column: "CreatedAt");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "CatalogLookPins",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "CatalogStoreSettings",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "CatalogLooks",
                schema: "dbo");

            migrationBuilder.DropColumn(
                name: "TagsJson",
                schema: "dbo",
                table: "FashionProductDetails");
        }
    }
}
