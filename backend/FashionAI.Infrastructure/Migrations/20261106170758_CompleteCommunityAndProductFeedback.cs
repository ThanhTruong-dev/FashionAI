using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace FashionAI.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class CompleteCommunityAndProductFeedback : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // Preserve existing data: report duplicates before attempting any schema change.
            // This migration has not been published; keep its shared ID instead of adding a duplicate.
            migrationBuilder.Sql("""
                IF EXISTS (
                    SELECT 1 FROM [dbo].[ai_feedback]
                    GROUP BY [user_id], [run_id], [item_id]
                    HAVING COUNT_BIG(*) > 1
                )
                    THROW 51001, 'Duplicate AI feedback exists for (user_id, run_id, item_id). Review these records before applying CompleteCommunityAndProductFeedback; no feedback was deleted.', 1;
                """);

            migrationBuilder.DropCheckConstraint(
                name: "CK_ai_recommendation_items_product_target",
                schema: "dbo",
                table: "ai_recommendation_items");

            migrationBuilder.DropIndex(
                name: "IX_ai_feedback_user_id",
                schema: "dbo",
                table: "ai_feedback");

            migrationBuilder.AddColumn<string>(
                name: "product_snapshot_json",
                schema: "dbo",
                table: "ai_recommendation_items",
                type: "nvarchar(max)",
                nullable: true);

            migrationBuilder.AddColumn<DateTime>(
                name: "created_at",
                schema: "dbo",
                table: "ai_feedback",
                type: "datetime2",
                nullable: false,
                defaultValueSql: "SYSUTCDATETIME()");

            migrationBuilder.AddColumn<DateTime>(
                name: "updated_at",
                schema: "dbo",
                table: "ai_feedback",
                type: "datetime2",
                nullable: false,
                defaultValueSql: "SYSUTCDATETIME()");

            migrationBuilder.CreateTable(
                name: "CommentLikes",
                schema: "dbo",
                columns: table => new
                {
                    comment_id = table.Column<int>(type: "int", nullable: false),
                    user_id = table.Column<int>(type: "int", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "SYSUTCDATETIME()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_CommentLikes", x => new { x.comment_id, x.user_id });
                    table.ForeignKey(
                        name: "FK_CommentLikes_comments_comment_id",
                        column: x => x.comment_id,
                        principalSchema: "dbo",
                        principalTable: "comments",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_CommentLikes_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.AddCheckConstraint(
                name: "CK_ai_recommendation_items_product_target",
                schema: "dbo",
                table: "ai_recommendation_items",
                sql: "([product_id] IS NOT NULL AND [external_product_id] IS NULL AND [external_product_code] IS NULL) OR ([product_id] IS NULL AND [external_product_id] IS NOT NULL) OR ([product_id] IS NULL AND [external_product_id] IS NULL AND [external_product_code] IS NOT NULL AND [product_snapshot_json] IS NOT NULL)");

            migrationBuilder.AddCheckConstraint(
                name: "CK_ai_recommendation_items_snapshot",
                schema: "dbo",
                table: "ai_recommendation_items",
                sql: "[product_snapshot_json] IS NULL OR ISJSON([product_snapshot_json]) = 1");

            migrationBuilder.CreateIndex(
                name: "IX_ai_feedback_user_id_run_id_item_id",
                schema: "dbo",
                table: "ai_feedback",
                columns: new[] { "user_id", "run_id", "item_id" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_CommentLikes_user_id",
                schema: "dbo",
                table: "CommentLikes",
                column: "user_id");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "CommentLikes",
                schema: "dbo");

            migrationBuilder.DropCheckConstraint(
                name: "CK_ai_recommendation_items_product_target",
                schema: "dbo",
                table: "ai_recommendation_items");

            migrationBuilder.DropCheckConstraint(
                name: "CK_ai_recommendation_items_snapshot",
                schema: "dbo",
                table: "ai_recommendation_items");

            migrationBuilder.DropIndex(
                name: "IX_ai_feedback_user_id_run_id_item_id",
                schema: "dbo",
                table: "ai_feedback");

            migrationBuilder.DropColumn(
                name: "product_snapshot_json",
                schema: "dbo",
                table: "ai_recommendation_items");

            migrationBuilder.DropColumn(
                name: "created_at",
                schema: "dbo",
                table: "ai_feedback");

            migrationBuilder.DropColumn(
                name: "updated_at",
                schema: "dbo",
                table: "ai_feedback");

            migrationBuilder.AddCheckConstraint(
                name: "CK_ai_recommendation_items_product_target",
                schema: "dbo",
                table: "ai_recommendation_items",
                sql: "([product_id] IS NOT NULL AND [external_product_id] IS NULL AND [external_product_code] IS NULL) OR ([product_id] IS NULL AND [external_product_id] IS NOT NULL)");

            migrationBuilder.CreateIndex(
                name: "IX_ai_feedback_user_id",
                schema: "dbo",
                table: "ai_feedback",
                column: "user_id");
        }
    }
}
