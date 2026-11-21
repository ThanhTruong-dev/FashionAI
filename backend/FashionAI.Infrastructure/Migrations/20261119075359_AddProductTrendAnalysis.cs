using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace FashionAI.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class AddProductTrendAnalysis : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<bool>(
                name: "is_liked",
                schema: "dbo",
                table: "ai_feedback",
                type: "bit",
                nullable: true);

            migrationBuilder.CreateTable(
                name: "product_trend_analyses",
                schema: "dbo",
                columns: table => new
                {
                    product_id = table.Column<int>(type: "int", nullable: false),
                    sentiment_status = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false, defaultValue: "Neutral"),
                    positive_percentage = table.Column<decimal>(type: "decimal(5,2)", precision: 5, scale: 2, nullable: false),
                    negative_percentage = table.Column<decimal>(type: "decimal(5,2)", precision: 5, scale: 2, nullable: false),
                    hotness_score = table.Column<decimal>(type: "decimal(5,2)", precision: 5, scale: 2, nullable: false),
                    is_hot_product = table.Column<bool>(type: "bit", nullable: false),
                    sentiment_modifier = table.Column<decimal>(type: "decimal(5,2)", precision: 5, scale: 2, nullable: false, defaultValue: 0m),
                    action_recommendation = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: false),
                    analyzed_comment_count = table.Column<int>(type: "int", nullable: false),
                    last_analyzed_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "SYSUTCDATETIME()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_product_trend_analyses", x => x.product_id);
                    table.CheckConstraint("CK_product_trend_analyses_percentages", "[positive_percentage] BETWEEN 0 AND 100 AND [negative_percentage] BETWEEN 0 AND 100 AND [hotness_score] BETWEEN 0 AND 100");
                    table.ForeignKey(
                        name: "FK_product_trend_analyses_products_product_id",
                        column: x => x.product_id,
                        principalSchema: "dbo",
                        principalTable: "products",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_product_trend_analyses_sentiment_status_hotness_score",
                schema: "dbo",
                table: "product_trend_analyses",
                columns: new[] { "sentiment_status", "hotness_score" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "product_trend_analyses",
                schema: "dbo");

            migrationBuilder.DropColumn(
                name: "is_liked",
                schema: "dbo",
                table: "ai_feedback");
        }
    }
}
