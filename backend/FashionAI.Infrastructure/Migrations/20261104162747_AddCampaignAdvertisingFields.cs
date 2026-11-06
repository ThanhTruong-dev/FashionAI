using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace FashionAI.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class AddCampaignAdvertisingFields : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "caption",
                schema: "dbo",
                table: "campaigns",
                type: "nvarchar(4000)",
                maxLength: 4000,
                nullable: false,
                defaultValue: "");

            migrationBuilder.AddColumn<DateTime>(
                name: "created_at",
                schema: "dbo",
                table: "campaigns",
                type: "datetime2",
                nullable: false,
                defaultValueSql: "SYSUTCDATETIME()");

            migrationBuilder.AddColumn<string>(
                name: "image_url",
                schema: "dbo",
                table: "campaigns",
                type: "nvarchar(2048)",
                maxLength: 2048,
                nullable: false,
                defaultValue: "");

            migrationBuilder.AddColumn<decimal>(
                name: "max_budget",
                schema: "dbo",
                table: "campaigns",
                type: "decimal(18,2)",
                precision: 18,
                scale: 2,
                nullable: false,
                defaultValue: 0m);

            migrationBuilder.AddColumn<string>(
                name: "placement_location",
                schema: "dbo",
                table: "campaigns",
                type: "nvarchar(100)",
                maxLength: 100,
                nullable: false,
                defaultValue: "");

            migrationBuilder.CreateTable(
                name: "campaign_style_tags",
                schema: "dbo",
                columns: table => new
                {
                    campaign_id = table.Column<int>(type: "int", nullable: false),
                    style_id = table.Column<int>(type: "int", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_campaign_style_tags", x => new { x.campaign_id, x.style_id });
                    table.ForeignKey(
                        name: "FK_campaign_style_tags_campaigns_campaign_id",
                        column: x => x.campaign_id,
                        principalSchema: "dbo",
                        principalTable: "campaigns",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_campaign_style_tags_styles_style_id",
                        column: x => x.style_id,
                        principalSchema: "dbo",
                        principalTable: "styles",
                        principalColumn: "id");
                });

            migrationBuilder.AddCheckConstraint(
                name: "CK_campaigns_budget",
                schema: "dbo",
                table: "campaigns",
                sql: "[max_budget] > 0");

            migrationBuilder.CreateIndex(
                name: "IX_campaign_style_tags_style_id",
                schema: "dbo",
                table: "campaign_style_tags",
                column: "style_id");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "campaign_style_tags",
                schema: "dbo");

            migrationBuilder.DropCheckConstraint(
                name: "CK_campaigns_budget",
                schema: "dbo",
                table: "campaigns");

            migrationBuilder.DropColumn(
                name: "caption",
                schema: "dbo",
                table: "campaigns");

            migrationBuilder.DropColumn(
                name: "created_at",
                schema: "dbo",
                table: "campaigns");

            migrationBuilder.DropColumn(
                name: "image_url",
                schema: "dbo",
                table: "campaigns");

            migrationBuilder.DropColumn(
                name: "max_budget",
                schema: "dbo",
                table: "campaigns");

            migrationBuilder.DropColumn(
                name: "placement_location",
                schema: "dbo",
                table: "campaigns");
        }
    }
}
