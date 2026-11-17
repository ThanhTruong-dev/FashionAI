using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace FashionAI.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class AddMerchantOnboardingAndSupport : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql("""
                IF NOT EXISTS (SELECT 1 FROM dbo.roles WHERE code = N'Admin')
                    INSERT INTO dbo.roles (code, name) VALUES (N'Admin', N'Admin');
                """);
            migrationBuilder.CreateTable(
                name: "ExternalLogins",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    user_id = table.Column<int>(type: "int", nullable: false),
                    provider = table.Column<string>(type: "nvarchar(30)", maxLength: 30, nullable: false),
                    subject = table.Column<string>(type: "nvarchar(255)", maxLength: 255, nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ExternalLogins", x => x.id);
                    table.ForeignKey(
                        name: "FK_ExternalLogins_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "MerchantAgreements",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    merchant_id = table.Column<int>(type: "int", nullable: false),
                    user_id = table.Column<int>(type: "int", nullable: false),
                    version = table.Column<string>(type: "nvarchar(40)", maxLength: 40, nullable: false),
                    legal_name = table.Column<string>(type: "nvarchar(150)", maxLength: 150, nullable: false),
                    contact_phone = table.Column<string>(type: "nvarchar(30)", maxLength: 30, nullable: false),
                    contract_text = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    contract_sha256 = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    accepted_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    accepted_ip = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_MerchantAgreements", x => x.id);
                    table.ForeignKey(
                        name: "FK_MerchantAgreements_merchants_merchant_id",
                        column: x => x.merchant_id,
                        principalSchema: "dbo",
                        principalTable: "merchants",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_MerchantAgreements_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "MerchantSupportTickets",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    merchant_id = table.Column<int>(type: "int", nullable: false),
                    subject = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    category = table.Column<string>(type: "nvarchar(30)", maxLength: 30, nullable: false),
                    status = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_MerchantSupportTickets", x => x.id);
                    table.ForeignKey(
                        name: "FK_MerchantSupportTickets_merchants_merchant_id",
                        column: x => x.merchant_id,
                        principalSchema: "dbo",
                        principalTable: "merchants",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "MerchantSupportMessages",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    ticket_id = table.Column<int>(type: "int", nullable: false),
                    sender_user_id = table.Column<int>(type: "int", nullable: false),
                    sender_role = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: false),
                    content = table.Column<string>(type: "nvarchar(max)", maxLength: 10000, nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_MerchantSupportMessages", x => x.id);
                    table.ForeignKey(
                        name: "FK_MerchantSupportMessages_MerchantSupportTickets_ticket_id",
                        column: x => x.ticket_id,
                        principalSchema: "dbo",
                        principalTable: "MerchantSupportTickets",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_MerchantSupportMessages_users_sender_user_id",
                        column: x => x.sender_user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "MerchantSupportReads",
                schema: "dbo",
                columns: table => new
                {
                    ticket_id = table.Column<int>(type: "int", nullable: false),
                    user_id = table.Column<int>(type: "int", nullable: false),
                    last_read_message_id = table.Column<int>(type: "int", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_MerchantSupportReads", x => new { x.ticket_id, x.user_id });
                    table.ForeignKey(
                        name: "FK_MerchantSupportReads_MerchantSupportTickets_ticket_id",
                        column: x => x.ticket_id,
                        principalSchema: "dbo",
                        principalTable: "MerchantSupportTickets",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_MerchantSupportReads_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateIndex(
                name: "IX_ExternalLogins_provider_subject",
                schema: "dbo",
                table: "ExternalLogins",
                columns: new[] { "provider", "subject" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_ExternalLogins_user_id_provider",
                schema: "dbo",
                table: "ExternalLogins",
                columns: new[] { "user_id", "provider" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_MerchantAgreements_merchant_id",
                schema: "dbo",
                table: "MerchantAgreements",
                column: "merchant_id");

            migrationBuilder.CreateIndex(
                name: "IX_MerchantAgreements_user_id_version",
                schema: "dbo",
                table: "MerchantAgreements",
                columns: new[] { "user_id", "version" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_MerchantSupportMessages_sender_user_id",
                schema: "dbo",
                table: "MerchantSupportMessages",
                column: "sender_user_id");

            migrationBuilder.CreateIndex(
                name: "IX_MerchantSupportMessages_ticket_id_id",
                schema: "dbo",
                table: "MerchantSupportMessages",
                columns: new[] { "ticket_id", "id" });

            migrationBuilder.CreateIndex(
                name: "IX_MerchantSupportReads_user_id",
                schema: "dbo",
                table: "MerchantSupportReads",
                column: "user_id");

            migrationBuilder.CreateIndex(
                name: "IX_MerchantSupportTickets_merchant_id_updated_at",
                schema: "dbo",
                table: "MerchantSupportTickets",
                columns: new[] { "merchant_id", "updated_at" });

            migrationBuilder.CreateIndex(
                name: "IX_MerchantSupportTickets_updated_at",
                schema: "dbo",
                table: "MerchantSupportTickets",
                column: "updated_at");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "ExternalLogins",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "MerchantAgreements",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "MerchantSupportMessages",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "MerchantSupportReads",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "MerchantSupportTickets",
                schema: "dbo");
        }
    }
}
