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
            migrationBuilder.Sql(@"
IF COL_LENGTH(N'dbo.admin_moderation_actions', N'reason') IS NULL
BEGIN
    ALTER TABLE [dbo].[admin_moderation_actions]
        ADD [reason] nvarchar(2000) NULL;
END");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql(@"
IF COL_LENGTH(N'dbo.admin_moderation_actions', N'reason') IS NOT NULL
BEGIN
    ALTER TABLE [dbo].[admin_moderation_actions]
        DROP COLUMN [reason];
END");
        }
    }
}
