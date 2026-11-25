using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace FashionAI.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class RemoveUnusedFacebookSubject : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropIndex(
                name: "IX_users_facebook_subject",
                schema: "dbo",
                table: "users");

            migrationBuilder.DropColumn(
                name: "facebook_subject",
                schema: "dbo",
                table: "users");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "facebook_subject",
                schema: "dbo",
                table: "users",
                type: "nvarchar(255)",
                maxLength: 255,
                nullable: true);

            migrationBuilder.CreateIndex(
                name: "IX_users_facebook_subject",
                schema: "dbo",
                table: "users",
                column: "facebook_subject",
                unique: true,
                filter: "[facebook_subject] IS NOT NULL");
        }
    }
}
