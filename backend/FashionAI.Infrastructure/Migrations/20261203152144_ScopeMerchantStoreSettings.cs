using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace FashionAI.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class ScopeMerchantStoreSettings : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<int>(
                name: "merchant_id",
                schema: "dbo",
                table: "catalog_store_settings",
                type: "int",
                nullable: true);

            migrationBuilder.UpdateData(
                schema: "dbo",
                table: "catalog_store_settings",
                keyColumn: "id",
                keyValue: 1,
                column: "merchant_id",
                value: null);

            migrationBuilder.CreateIndex(
                name: "IX_catalog_store_settings_merchant_id",
                schema: "dbo",
                table: "catalog_store_settings",
                column: "merchant_id",
                unique: true,
                filter: "[merchant_id] IS NOT NULL");

            migrationBuilder.AddForeignKey(
                name: "FK_catalog_store_settings_merchants_merchant_id",
                schema: "dbo",
                table: "catalog_store_settings",
                column: "merchant_id",
                principalSchema: "dbo",
                principalTable: "merchants",
                principalColumn: "id");

            migrationBuilder.Sql("""
                INSERT dbo.catalog_store_settings (merchant_id, store_name, low_stock_threshold, recommendation_limit, revision)
                SELECT m.id, LEFT(m.shop_name, 150), defaults.low_stock_threshold, defaults.recommendation_limit, 0
                FROM dbo.merchants m CROSS JOIN dbo.catalog_store_settings defaults
                WHERE defaults.id = 1 AND m.status IN ('verified', 'active');

                -- Older releases granted the Merchant role at application time.
                DELETE ur FROM dbo.user_roles ur JOIN dbo.roles r ON r.id = ur.role_id
                WHERE r.code = 'Merchant'
                  AND EXISTS (SELECT 1 FROM dbo.merchants m WHERE m.owner_user_id = ur.user_id)
                  AND NOT EXISTS (SELECT 1 FROM dbo.merchants m WHERE m.owner_user_id = ur.user_id AND m.status IN ('verified','active'));
                """);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_catalog_store_settings_merchants_merchant_id",
                schema: "dbo",
                table: "catalog_store_settings");

            migrationBuilder.DropIndex(
                name: "IX_catalog_store_settings_merchant_id",
                schema: "dbo",
                table: "catalog_store_settings");

            migrationBuilder.DropColumn(
                name: "merchant_id",
                schema: "dbo",
                table: "catalog_store_settings");
        }
    }
}
