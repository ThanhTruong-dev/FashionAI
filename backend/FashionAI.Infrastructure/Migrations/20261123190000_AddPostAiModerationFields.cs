using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace FashionAI.Infrastructure.Migrations;

public partial class AddPostAiModerationFields : Migration
{
    protected override void Up(MigrationBuilder migrationBuilder)
    {
        migrationBuilder.AddColumn<decimal>(
            name: "nsfw_score", schema: "dbo", table: "posts",
            type: "decimal(5,4)", precision: 5, scale: 4, nullable: false, defaultValue: 0m);
        migrationBuilder.AddColumn<decimal>(
            name: "toxic_score", schema: "dbo", table: "posts",
            type: "decimal(5,4)", precision: 5, scale: 4, nullable: false, defaultValue: 0m);
        migrationBuilder.AddColumn<string>(
            name: "ai_moderation_flags", schema: "dbo", table: "posts",
            type: "nvarchar(1000)", maxLength: 1000, nullable: true);
        migrationBuilder.AddCheckConstraint(name: "CK_posts_nsfw_score_range", schema: "dbo", table: "posts", sql: "[nsfw_score] >= 0 AND [nsfw_score] <= 1");
        migrationBuilder.AddCheckConstraint(name: "CK_posts_toxic_score_range", schema: "dbo", table: "posts", sql: "[toxic_score] >= 0 AND [toxic_score] <= 1");
    }

    protected override void Down(MigrationBuilder migrationBuilder)
    {
        migrationBuilder.DropCheckConstraint(name: "CK_posts_nsfw_score_range", schema: "dbo", table: "posts");
        migrationBuilder.DropCheckConstraint(name: "CK_posts_toxic_score_range", schema: "dbo", table: "posts");
        migrationBuilder.DropColumn(name: "nsfw_score", schema: "dbo", table: "posts");
        migrationBuilder.DropColumn(name: "toxic_score", schema: "dbo", table: "posts");
        migrationBuilder.DropColumn(name: "ai_moderation_flags", schema: "dbo", table: "posts");
    }

}
