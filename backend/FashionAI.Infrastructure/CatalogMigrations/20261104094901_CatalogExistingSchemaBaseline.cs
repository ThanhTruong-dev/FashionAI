using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable
namespace FashionAI.Infrastructure.CatalogMigrations;

// Existing Products and Categories are adopted, never recreated or dropped.
// Apply only after verifying the existing EcommerceSellerStudio schema.
public partial class CatalogExistingSchemaBaseline : Migration
{
    protected override void Up(MigrationBuilder migrationBuilder) { }
    protected override void Down(MigrationBuilder migrationBuilder) { }
}