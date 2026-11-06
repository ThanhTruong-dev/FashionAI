using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

#pragma warning disable CA1814 // Prefer jagged arrays over multidimensional

namespace FashionAI.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class AddAccountAndCommunityEnhancements : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<bool>(
                name: "is_email_verified",
                schema: "dbo",
                table: "users",
                type: "bit",
                nullable: false,
                defaultValue: false);

            migrationBuilder.AddColumn<DateTime>(
                name: "last_password_changed_at",
                schema: "dbo",
                table: "users",
                type: "datetime2",
                nullable: true);

            migrationBuilder.AddColumn<Guid>(
                name: "public_id",
                schema: "dbo",
                table: "users",
                type: "uniqueidentifier",
                nullable: false,
                defaultValueSql: "NEWID()");

            migrationBuilder.AddColumn<string>(
                name: "username",
                schema: "dbo",
                table: "users",
                type: "nvarchar(50)",
                maxLength: 50,
                nullable: false,
                defaultValue: "");

            migrationBuilder.AddColumn<bool>(
                name: "is_profile_public",
                schema: "dbo",
                table: "user_profiles",
                type: "bit",
                nullable: false,
                defaultValue: true);

            migrationBuilder.AddColumn<bool>(
                name: "receive_weekly_style_emails",
                schema: "dbo",
                table: "user_profiles",
                type: "bit",
                nullable: false,
                defaultValue: false);

            migrationBuilder.AlterColumn<string>(
                name: "image_url",
                schema: "dbo",
                table: "post_images",
                type: "nvarchar(max)",
                nullable: false,
                oldClrType: typeof(string),
                oldType: "nvarchar(2048)",
                oldMaxLength: 2048);

            migrationBuilder.AddColumn<decimal>(
                name: "height",
                schema: "dbo",
                table: "fashion_profiles",
                type: "decimal(5,2)",
                precision: 5,
                scale: 2,
                nullable: false,
                defaultValue: 0m);

            migrationBuilder.AddColumn<DateTime>(
                name: "last_updated_at",
                schema: "dbo",
                table: "fashion_profiles",
                type: "datetime2",
                nullable: false,
                defaultValueSql: "SYSUTCDATETIME()");

            migrationBuilder.AddColumn<decimal>(
                name: "weight",
                schema: "dbo",
                table: "fashion_profiles",
                type: "decimal(5,2)",
                precision: 5,
                scale: 2,
                nullable: false,
                defaultValue: 0m);

            migrationBuilder.AddColumn<bool>(
                name: "is_deleted",
                schema: "dbo",
                table: "comments",
                type: "bit",
                nullable: false,
                defaultValue: false);

            migrationBuilder.AddColumn<int>(
                name: "post_id",
                schema: "dbo",
                table: "admin_moderation_actions",
                type: "int",
                nullable: true);

            migrationBuilder.CreateTable(
                name: "account_deletion_requests",
                schema: "dbo",
                columns: table => new
                {
                    request_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    user_id = table.Column<int>(type: "int", nullable: false),
                    status = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false, defaultValue: "requested"),
                    requested_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    scheduled_deletion_at = table.Column<DateTime>(type: "datetime2", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_account_deletion_requests", x => x.request_id);
                    table.ForeignKey(
                        name: "FK_account_deletion_requests_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "data_export_requests",
                schema: "dbo",
                columns: table => new
                {
                    request_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    user_id = table.Column<int>(type: "int", nullable: false),
                    status = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false, defaultValue: "requested"),
                    requested_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    download_url = table.Column<string>(type: "nvarchar(2048)", maxLength: 2048, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_data_export_requests", x => x.request_id);
                    table.ForeignKey(
                        name: "FK_data_export_requests_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "post_product_tags",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    post_id = table.Column<int>(type: "int", nullable: false),
                    post_image_id = table.Column<int>(type: "int", nullable: false),
                    product_id = table.Column<int>(type: "int", nullable: false),
                    position_x = table.Column<decimal>(type: "decimal(9,8)", precision: 9, scale: 8, nullable: false),
                    position_y = table.Column<decimal>(type: "decimal(9,8)", precision: 9, scale: 8, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_post_product_tags", x => x.id);
                    table.CheckConstraint("CK_post_product_tags_position_x", "[position_x] >= 0 AND [position_x] <= 1");
                    table.CheckConstraint("CK_post_product_tags_position_y", "[position_y] >= 0 AND [position_y] <= 1");
                    table.ForeignKey(
                        name: "FK_post_product_tags_post_images_post_image_id",
                        column: x => x.post_image_id,
                        principalSchema: "dbo",
                        principalTable: "post_images",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_post_product_tags_posts_post_id",
                        column: x => x.post_id,
                        principalSchema: "dbo",
                        principalTable: "posts",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_post_product_tags_products_product_id",
                        column: x => x.product_id,
                        principalSchema: "dbo",
                        principalTable: "products",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "user_sessions",
                schema: "dbo",
                columns: table => new
                {
                    session_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    user_id = table.Column<int>(type: "int", nullable: false),
                    device_name = table.Column<string>(type: "nvarchar(120)", maxLength: 120, nullable: false),
                    browser = table.Column<string>(type: "nvarchar(120)", maxLength: 120, nullable: false),
                    operating_system = table.Column<string>(type: "nvarchar(120)", maxLength: 120, nullable: false),
                    location = table.Column<string>(type: "nvarchar(160)", maxLength: 160, nullable: false),
                    ip_address = table.Column<string>(type: "nvarchar(45)", maxLength: 45, nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    last_active_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    expires_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    revoked_at = table.Column<DateTime>(type: "datetime2", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_user_sessions", x => x.session_id);
                    table.ForeignKey(
                        name: "FK_user_sessions_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.Sql(@"
                -- Đồng bộ role Shopper theo code (giữ nguyên identity/id tự sinh nếu id=1 đã dùng)
                IF NOT EXISTS (SELECT 1 FROM dbo.roles WHERE code = 'Shopper')
                BEGIN
                    IF NOT EXISTS (SELECT 1 FROM dbo.roles WHERE id = 1)
                    BEGIN
                        SET IDENTITY_INSERT dbo.roles ON;
                        INSERT INTO dbo.roles (id, code, name) VALUES (1, 'Shopper', 'Shopper');
                        SET IDENTITY_INSERT dbo.roles OFF;
                    END
                    ELSE
                    BEGIN
                        INSERT INTO dbo.roles (code, name) VALUES ('Shopper', 'Shopper');
                    END
                END;

                -- Đồng bộ role Merchant theo code (giữ nguyên identity/id tự sinh nếu id=2 đã dùng)
                IF NOT EXISTS (SELECT 1 FROM dbo.roles WHERE code = 'Merchant')
                BEGIN
                    IF NOT EXISTS (SELECT 1 FROM dbo.roles WHERE id = 2)
                    BEGIN
                        SET IDENTITY_INSERT dbo.roles ON;
                        INSERT INTO dbo.roles (id, code, name) VALUES (2, 'Merchant', 'Merchant');
                        SET IDENTITY_INSERT dbo.roles OFF;
                    END
                    ELSE
                    BEGIN
                        INSERT INTO dbo.roles (code, name) VALUES ('Merchant', 'Merchant');
                    END
                END;

                -- Chuẩn hóa code='Admin' cho ID=1002 để khớp với Authorize Roles Admin, giữ nguyên ID 1002 và các quan hệ user_roles
                UPDATE dbo.roles SET code = 'Admin' WHERE id = 1002 AND code = 'admin';
            ");

            migrationBuilder.InsertData(
                schema: "dbo",
                table: "styles",
                columns: new[] { "id", "description", "is_active", "name" },
                values: new object[,]
                {
                    { 1, null, true, "Minimalist" },
                    { 2, null, true, "Smart Casual" },
                    { 3, null, true, "Streetwear" },
                    { 4, null, true, "Vintage" },
                    { 5, null, true, "Feminine" },
                    { 6, null, true, "Sporty" },
                    { 7, null, true, "Classic" }
                });

            migrationBuilder.Sql(@"
                -- Backfill an toan dung EXEC de tri hoan bien dich (deferred compile) sau khi ALTER TABLE da them cot
                EXEC(N'
                    UPDATE dbo.users
                    SET public_id = NEWID()
                    WHERE public_id IS NULL OR public_id = ''00000000-0000-0000-0000-000000000000'';

                    UPDATE dbo.users
                    SET username = CONCAT(''user_'', id)
                    WHERE username IS NULL OR username = '''';

                    IF EXISTS (SELECT username FROM dbo.users GROUP BY username HAVING COUNT(*) > 1)
                        THROW 50001, ''Backfill error: duplicate username detected before index creation.'', 1;

                    IF EXISTS (SELECT public_id FROM dbo.users GROUP BY public_id HAVING COUNT(*) > 1)
                        THROW 50002, ''Backfill error: duplicate public_id detected before index creation.'', 1;
                ');
            ");

            migrationBuilder.CreateIndex(
                name: "IX_users_public_id",
                schema: "dbo",
                table: "users",
                column: "public_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_users_username",
                schema: "dbo",
                table: "users",
                column: "username",
                unique: true);

            migrationBuilder.AddCheckConstraint(
                name: "CK_fashion_profiles_measurements",
                schema: "dbo",
                table: "fashion_profiles",
                sql: "([height] = 0 OR [height] BETWEEN 50 AND 250) AND ([weight] = 0 OR [weight] BETWEEN 10 AND 500)");

            migrationBuilder.CreateIndex(
                name: "IX_admin_moderation_actions_post_id_created_at",
                schema: "dbo",
                table: "admin_moderation_actions",
                columns: new[] { "post_id", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_account_deletion_requests_user_id_status",
                schema: "dbo",
                table: "account_deletion_requests",
                columns: new[] { "user_id", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_data_export_requests_user_id_requested_at",
                schema: "dbo",
                table: "data_export_requests",
                columns: new[] { "user_id", "requested_at" });

            migrationBuilder.CreateIndex(
                name: "IX_post_product_tags_post_id_id",
                schema: "dbo",
                table: "post_product_tags",
                columns: new[] { "post_id", "id" });

            migrationBuilder.CreateIndex(
                name: "IX_post_product_tags_post_image_id",
                schema: "dbo",
                table: "post_product_tags",
                column: "post_image_id");

            migrationBuilder.CreateIndex(
                name: "IX_post_product_tags_product_id",
                schema: "dbo",
                table: "post_product_tags",
                column: "product_id");

            migrationBuilder.CreateIndex(
                name: "IX_user_sessions_user_id_revoked_at_expires_at",
                schema: "dbo",
                table: "user_sessions",
                columns: new[] { "user_id", "revoked_at", "expires_at" });

            migrationBuilder.AddForeignKey(
                name: "FK_admin_moderation_actions_posts_post_id",
                schema: "dbo",
                table: "admin_moderation_actions",
                column: "post_id",
                principalSchema: "dbo",
                principalTable: "posts",
                principalColumn: "id");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_admin_moderation_actions_posts_post_id",
                schema: "dbo",
                table: "admin_moderation_actions");

            migrationBuilder.DropTable(
                name: "account_deletion_requests",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "data_export_requests",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "post_product_tags",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "user_sessions",
                schema: "dbo");

            migrationBuilder.DropIndex(
                name: "IX_users_public_id",
                schema: "dbo",
                table: "users");

            migrationBuilder.DropIndex(
                name: "IX_users_username",
                schema: "dbo",
                table: "users");

            migrationBuilder.DropCheckConstraint(
                name: "CK_fashion_profiles_measurements",
                schema: "dbo",
                table: "fashion_profiles");

            migrationBuilder.DropIndex(
                name: "IX_admin_moderation_actions_post_id_created_at",
                schema: "dbo",
                table: "admin_moderation_actions");

            migrationBuilder.Sql(@"
                DELETE FROM dbo.roles WHERE code IN ('Shopper', 'Merchant') AND id NOT IN (1002);
            ");

            migrationBuilder.DeleteData(
                schema: "dbo",
                table: "styles",
                keyColumn: "id",
                keyValue: 1);

            migrationBuilder.DeleteData(
                schema: "dbo",
                table: "styles",
                keyColumn: "id",
                keyValue: 2);

            migrationBuilder.DeleteData(
                schema: "dbo",
                table: "styles",
                keyColumn: "id",
                keyValue: 3);

            migrationBuilder.DeleteData(
                schema: "dbo",
                table: "styles",
                keyColumn: "id",
                keyValue: 4);

            migrationBuilder.DeleteData(
                schema: "dbo",
                table: "styles",
                keyColumn: "id",
                keyValue: 5);

            migrationBuilder.DeleteData(
                schema: "dbo",
                table: "styles",
                keyColumn: "id",
                keyValue: 6);

            migrationBuilder.DeleteData(
                schema: "dbo",
                table: "styles",
                keyColumn: "id",
                keyValue: 7);

            migrationBuilder.DropColumn(
                name: "is_email_verified",
                schema: "dbo",
                table: "users");

            migrationBuilder.DropColumn(
                name: "last_password_changed_at",
                schema: "dbo",
                table: "users");

            migrationBuilder.DropColumn(
                name: "public_id",
                schema: "dbo",
                table: "users");

            migrationBuilder.DropColumn(
                name: "username",
                schema: "dbo",
                table: "users");

            migrationBuilder.DropColumn(
                name: "is_profile_public",
                schema: "dbo",
                table: "user_profiles");

            migrationBuilder.DropColumn(
                name: "receive_weekly_style_emails",
                schema: "dbo",
                table: "user_profiles");

            migrationBuilder.DropColumn(
                name: "height",
                schema: "dbo",
                table: "fashion_profiles");

            migrationBuilder.DropColumn(
                name: "last_updated_at",
                schema: "dbo",
                table: "fashion_profiles");

            migrationBuilder.DropColumn(
                name: "weight",
                schema: "dbo",
                table: "fashion_profiles");

            migrationBuilder.DropColumn(
                name: "is_deleted",
                schema: "dbo",
                table: "comments");

            migrationBuilder.DropColumn(
                name: "post_id",
                schema: "dbo",
                table: "admin_moderation_actions");

            migrationBuilder.AlterColumn<string>(
                name: "image_url",
                schema: "dbo",
                table: "post_images",
                type: "nvarchar(2048)",
                maxLength: 2048,
                nullable: false,
                oldClrType: typeof(string),
                oldType: "nvarchar(max)");
        }
    }
}
