using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace FashionAI.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class AddCampaignBoostTierAndSpentBudget : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(name: "boost_tier", schema: "dbo", table: "campaigns", type: "nvarchar(32)", maxLength: 32, nullable: false, defaultValue: "Standard");
            migrationBuilder.AddColumn<decimal>(name: "spent_budget", schema: "dbo", table: "campaigns", type: "decimal(18,2)", precision: 18, scale: 2, nullable: false, defaultValue: 0m);
            migrationBuilder.AddCheckConstraint(name: "CK_campaigns_boost_tier", schema: "dbo", table: "campaigns", sql: "[boost_tier] IN ('Standard', 'Pro', 'Premium')");
            migrationBuilder.AddCheckConstraint(name: "CK_campaigns_spent_budget", schema: "dbo", table: "campaigns", sql: "[spent_budget] >= 0");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropCheckConstraint(name: "CK_campaigns_boost_tier", schema: "dbo", table: "campaigns");
            migrationBuilder.DropCheckConstraint(name: "CK_campaigns_spent_budget", schema: "dbo", table: "campaigns");
            migrationBuilder.DropColumn(name: "boost_tier", schema: "dbo", table: "campaigns");
            migrationBuilder.DropColumn(name: "spent_budget", schema: "dbo", table: "campaigns");
        }
    }
}
