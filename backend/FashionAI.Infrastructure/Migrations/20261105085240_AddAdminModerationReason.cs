using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace FashionAI.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class AddAdminModerationReason : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "reason",
                schema: "dbo",
                table: "admin_moderation_actions",
                type: "nvarchar(2000)",
                maxLength: 2000,
                nullable: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "reason",
                schema: "dbo",
                table: "admin_moderation_actions");
        }
    }
}
