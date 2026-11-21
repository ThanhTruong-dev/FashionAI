using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace FashionAI.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class AddSePayPayments : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "payment_orders",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    code = table.Column<string>(type: "nvarchar(40)", maxLength: 40, nullable: false),
                    user_id = table.Column<int>(type: "int", nullable: false),
                    plan_id = table.Column<int>(type: "int", nullable: false),
                    package_code = table.Column<string>(type: "nvarchar(30)", maxLength: 30, nullable: false),
                    plan_name = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    amount = table.Column<decimal>(type: "decimal(18,2)", precision: 18, scale: 2, nullable: false),
                    credits = table.Column<int>(type: "int", nullable: false),
                    duration_days = table.Column<int>(type: "int", nullable: false),
                    status = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: false),
                    mode = table.Column<string>(type: "nvarchar(10)", maxLength: 10, nullable: false),
                    bank_code = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    account_number = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    account_name = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    expires_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    paid_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    credit_transaction_id = table.Column<int>(type: "int", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_payment_orders", x => x.id);
                    table.CheckConstraint("CK_payment_orders_values", "[amount] > 0 AND [credits] > 0 AND [duration_days] > 0");
                    table.ForeignKey(
                        name: "FK_payment_orders_ai_credit_transactions_credit_transaction_id",
                        column: x => x.credit_transaction_id,
                        principalSchema: "dbo",
                        principalTable: "ai_credit_transactions",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_payment_orders_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_payment_orders_vip_plans_plan_id",
                        column: x => x.plan_id,
                        principalSchema: "dbo",
                        principalTable: "vip_plans",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "sepay_transactions",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false),
                    mode = table.Column<string>(type: "nvarchar(10)", maxLength: 10, nullable: false),
                    order_id = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    amount = table.Column<decimal>(type: "decimal(18,2)", precision: 18, scale: 2, nullable: false),
                    outcome = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    received_at = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sepay_transactions", x => new { x.mode, x.id });
                    table.ForeignKey(
                        name: "FK_sepay_transactions_payment_orders_order_id",
                        column: x => x.order_id,
                        principalSchema: "dbo",
                        principalTable: "payment_orders",
                        principalColumn: "id");
                });

            migrationBuilder.CreateIndex(
                name: "IX_payment_orders_code",
                schema: "dbo",
                table: "payment_orders",
                column: "code",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_payment_orders_credit_transaction_id",
                schema: "dbo",
                table: "payment_orders",
                column: "credit_transaction_id",
                unique: true,
                filter: "[credit_transaction_id] IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "IX_payment_orders_plan_id",
                schema: "dbo",
                table: "payment_orders",
                column: "plan_id");

            migrationBuilder.CreateIndex(
                name: "IX_payment_orders_user_id_created_at",
                schema: "dbo",
                table: "payment_orders",
                columns: new[] { "user_id", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_sepay_transactions_order_id",
                schema: "dbo",
                table: "sepay_transactions",
                column: "order_id");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "sepay_transactions",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "payment_orders",
                schema: "dbo");
        }
    }
}
