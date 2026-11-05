using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace FashionAI.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class InitialFashionAi37Tables : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "dbo");

            migrationBuilder.CreateTable(
                name: "hashtags",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    name = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_hashtags", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "product_categories",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    name = table.Column<string>(type: "nvarchar(150)", maxLength: 150, nullable: false),
                    parent_id = table.Column<int>(type: "int", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_product_categories", x => x.id);
                    table.CheckConstraint("CK_product_categories_not_self", "[parent_id] IS NULL OR [parent_id] <> [id]");
                    table.ForeignKey(
                        name: "FK_product_categories_product_categories_parent_id",
                        column: x => x.parent_id,
                        principalSchema: "dbo",
                        principalTable: "product_categories",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "roles",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    code = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    name = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_roles", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "styles",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    name = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    description = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: true),
                    is_active = table.Column<bool>(type: "bit", nullable: false, defaultValue: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_styles", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "users",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    email = table.Column<string>(type: "nvarchar(254)", maxLength: 254, nullable: false),
                    password_hash = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: false),
                    status = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false, defaultValue: "active"),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "SYSUTCDATETIME()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_users", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "vip_plans",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    name = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    credits_per_period = table.Column<int>(type: "int", nullable: false),
                    duration_days = table.Column<int>(type: "int", nullable: false),
                    demo_price = table.Column<decimal>(type: "decimal(18,2)", precision: 18, scale: 2, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_vip_plans", x => x.id);
                    table.CheckConstraint("CK_vip_plans_values", "[credits_per_period] >= 0 AND [duration_days] > 0 AND [demo_price] >= 0");
                });

            migrationBuilder.CreateTable(
                name: "external_products",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    source = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    source_product_code = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    category_id = table.Column<int>(type: "int", nullable: true),
                    name = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    price = table.Column<decimal>(type: "decimal(18,2)", precision: 18, scale: 2, nullable: false),
                    product_url = table.Column<string>(type: "nvarchar(2048)", maxLength: 2048, nullable: false),
                    image_url = table.Column<string>(type: "nvarchar(2048)", maxLength: 2048, nullable: true),
                    currency = table.Column<string>(type: "nvarchar(3)", maxLength: 3, nullable: false, defaultValue: "VND"),
                    status = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false, defaultValue: "active"),
                    last_synced_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    description = table.Column<string>(type: "nvarchar(4000)", maxLength: 4000, nullable: true),
                    brand = table.Column<string>(type: "nvarchar(150)", maxLength: 150, nullable: true),
                    gender = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: true),
                    garment_type = table.Column<string>(type: "nvarchar(80)", maxLength: 80, nullable: true),
                    color = table.Column<string>(type: "nvarchar(80)", maxLength: 80, nullable: true),
                    material = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: true),
                    pattern = table.Column<string>(type: "nvarchar(80)", maxLength: 80, nullable: true),
                    fit = table.Column<string>(type: "nvarchar(80)", maxLength: 80, nullable: true),
                    style_id = table.Column<int>(type: "int", nullable: true),
                    sizes_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    style_tags_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    suitable_body_shapes_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    occasions_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    seasons_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    tags_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    embedding_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    embedding_model = table.Column<string>(type: "nvarchar(150)", maxLength: 150, nullable: true),
                    is_available = table.Column<bool>(type: "bit", nullable: false, defaultValue: true),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "SYSUTCDATETIME()"),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "SYSUTCDATETIME()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_external_products", x => x.id);
                    table.CheckConstraint("CK_external_products_embedding_json", "[embedding_json] IS NULL OR ISJSON([embedding_json]) = 1");
                    table.CheckConstraint("CK_external_products_occasions_json", "ISJSON([occasions_json]) = 1");
                    table.CheckConstraint("CK_external_products_price", "[price] >= 0");
                    table.CheckConstraint("CK_external_products_seasons_json", "ISJSON([seasons_json]) = 1");
                    table.CheckConstraint("CK_external_products_sizes_json", "ISJSON([sizes_json]) = 1");
                    table.CheckConstraint("CK_external_products_style_tags_json", "ISJSON([style_tags_json]) = 1");
                    table.CheckConstraint("CK_external_products_suitable_body_shapes_json", "ISJSON([suitable_body_shapes_json]) = 1");
                    table.CheckConstraint("CK_external_products_tags_json", "ISJSON([tags_json]) = 1");
                    table.ForeignKey(
                        name: "FK_external_products_product_categories_category_id",
                        column: x => x.category_id,
                        principalSchema: "dbo",
                        principalTable: "product_categories",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_external_products_styles_style_id",
                        column: x => x.style_id,
                        principalSchema: "dbo",
                        principalTable: "styles",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "ai_analysis_requests",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    user_id = table.Column<int>(type: "int", nullable: false),
                    image_path = table.Column<string>(type: "nvarchar(2048)", maxLength: 2048, nullable: false),
                    status = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false, defaultValue: "pending"),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "SYSUTCDATETIME()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ai_analysis_requests", x => x.id);
                    table.ForeignKey(
                        name: "FK_ai_analysis_requests_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "fashion_profiles",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    user_id = table.Column<int>(type: "int", nullable: false),
                    body_shape = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: true),
                    budget_min = table.Column<decimal>(type: "decimal(18,2)", precision: 18, scale: 2, nullable: false),
                    budget_max = table.Column<decimal>(type: "decimal(18,2)", precision: 18, scale: 2, nullable: false),
                    occasion = table.Column<string>(type: "nvarchar(120)", maxLength: 120, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_fashion_profiles", x => x.id);
                    table.CheckConstraint("CK_fashion_profiles_budget", "[budget_min] >= 0 AND [budget_max] >= [budget_min]");
                    table.ForeignKey(
                        name: "FK_fashion_profiles_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "follows",
                schema: "dbo",
                columns: table => new
                {
                    follower_id = table.Column<int>(type: "int", nullable: false),
                    following_id = table.Column<int>(type: "int", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "SYSUTCDATETIME()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_follows", x => new { x.follower_id, x.following_id });
                    table.CheckConstraint("CK_follows_not_self", "[follower_id] <> [following_id]");
                    table.ForeignKey(
                        name: "FK_follows_users_follower_id",
                        column: x => x.follower_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_follows_users_following_id",
                        column: x => x.following_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "merchants",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    owner_user_id = table.Column<int>(type: "int", nullable: false),
                    shop_name = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    description = table.Column<string>(type: "nvarchar(4000)", maxLength: 4000, nullable: true),
                    status = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false, defaultValue: "pending")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_merchants", x => x.id);
                    table.ForeignKey(
                        name: "FK_merchants_users_owner_user_id",
                        column: x => x.owner_user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "password_reset_tokens",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    user_id = table.Column<int>(type: "int", nullable: false),
                    token_hash = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    expires_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    used_at = table.Column<DateTime>(type: "datetime2", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_password_reset_tokens", x => x.id);
                    table.ForeignKey(
                        name: "FK_password_reset_tokens_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "posts",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    user_id = table.Column<int>(type: "int", nullable: false),
                    caption = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    visibility = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false, defaultValue: "public"),
                    status = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false, defaultValue: "active"),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "SYSUTCDATETIME()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_posts", x => x.id);
                    table.ForeignKey(
                        name: "FK_posts_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "user_profiles",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    user_id = table.Column<int>(type: "int", nullable: false),
                    display_name = table.Column<string>(type: "nvarchar(150)", maxLength: 150, nullable: false),
                    avatar_url = table.Column<string>(type: "nvarchar(2048)", maxLength: 2048, nullable: true),
                    bio = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_user_profiles", x => x.id);
                    table.ForeignKey(
                        name: "FK_user_profiles_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "user_roles",
                schema: "dbo",
                columns: table => new
                {
                    user_id = table.Column<int>(type: "int", nullable: false),
                    role_id = table.Column<int>(type: "int", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_user_roles", x => new { x.user_id, x.role_id });
                    table.ForeignKey(
                        name: "FK_user_roles_roles_role_id",
                        column: x => x.role_id,
                        principalSchema: "dbo",
                        principalTable: "roles",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_user_roles_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "vip_subscriptions",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    user_id = table.Column<int>(type: "int", nullable: false),
                    plan_id = table.Column<int>(type: "int", nullable: false),
                    starts_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    ends_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    status = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false, defaultValue: "active")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_vip_subscriptions", x => x.id);
                    table.CheckConstraint("CK_vip_subscriptions_dates", "[ends_at] > [starts_at]");
                    table.ForeignKey(
                        name: "FK_vip_subscriptions_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_vip_subscriptions_vip_plans_plan_id",
                        column: x => x.plan_id,
                        principalSchema: "dbo",
                        principalTable: "vip_plans",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "ai_recommendation_runs",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    request_id = table.Column<int>(type: "int", nullable: false),
                    model_version = table.Column<string>(type: "nvarchar(150)", maxLength: 150, nullable: false),
                    preferences_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "SYSUTCDATETIME()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ai_recommendation_runs", x => x.id);
                    table.CheckConstraint("CK_ai_recommendation_runs_preferences_json", "ISJSON([preferences_json]) = 1");
                    table.ForeignKey(
                        name: "FK_ai_recommendation_runs_ai_analysis_requests_request_id",
                        column: x => x.request_id,
                        principalSchema: "dbo",
                        principalTable: "ai_analysis_requests",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "fashion_profile_styles",
                schema: "dbo",
                columns: table => new
                {
                    fashion_profile_id = table.Column<int>(type: "int", nullable: false),
                    style_id = table.Column<int>(type: "int", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_fashion_profile_styles", x => new { x.fashion_profile_id, x.style_id });
                    table.ForeignKey(
                        name: "FK_fashion_profile_styles_fashion_profiles_fashion_profile_id",
                        column: x => x.fashion_profile_id,
                        principalSchema: "dbo",
                        principalTable: "fashion_profiles",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_fashion_profile_styles_styles_style_id",
                        column: x => x.style_id,
                        principalSchema: "dbo",
                        principalTable: "styles",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "campaigns",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    merchant_id = table.Column<int>(type: "int", nullable: false),
                    name = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    start_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    end_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    status = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false, defaultValue: "draft")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_campaigns", x => x.id);
                    table.CheckConstraint("CK_campaigns_dates", "[end_at] > [start_at]");
                    table.ForeignKey(
                        name: "FK_campaigns_merchants_merchant_id",
                        column: x => x.merchant_id,
                        principalSchema: "dbo",
                        principalTable: "merchants",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "products",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    merchant_id = table.Column<int>(type: "int", nullable: false),
                    category_id = table.Column<int>(type: "int", nullable: false),
                    name = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    price = table.Column<decimal>(type: "decimal(18,2)", precision: 18, scale: 2, nullable: false),
                    external_url = table.Column<string>(type: "nvarchar(2048)", maxLength: 2048, nullable: false),
                    status = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false, defaultValue: "active"),
                    currency = table.Column<string>(type: "nvarchar(3)", maxLength: 3, nullable: false, defaultValue: "VND"),
                    description = table.Column<string>(type: "nvarchar(4000)", maxLength: 4000, nullable: true),
                    brand = table.Column<string>(type: "nvarchar(150)", maxLength: 150, nullable: true),
                    gender = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: true),
                    garment_type = table.Column<string>(type: "nvarchar(80)", maxLength: 80, nullable: true),
                    color = table.Column<string>(type: "nvarchar(80)", maxLength: 80, nullable: true),
                    material = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: true),
                    pattern = table.Column<string>(type: "nvarchar(80)", maxLength: 80, nullable: true),
                    fit = table.Column<string>(type: "nvarchar(80)", maxLength: 80, nullable: true),
                    style_id = table.Column<int>(type: "int", nullable: true),
                    sizes_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    style_tags_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    suitable_body_shapes_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    occasions_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    seasons_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    tags_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    embedding_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    embedding_model = table.Column<string>(type: "nvarchar(150)", maxLength: 150, nullable: true),
                    is_available = table.Column<bool>(type: "bit", nullable: false, defaultValue: true),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "SYSUTCDATETIME()"),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "SYSUTCDATETIME()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_products", x => x.id);
                    table.CheckConstraint("CK_products_embedding_json", "[embedding_json] IS NULL OR ISJSON([embedding_json]) = 1");
                    table.CheckConstraint("CK_products_occasions_json", "ISJSON([occasions_json]) = 1");
                    table.CheckConstraint("CK_products_price", "[price] >= 0");
                    table.CheckConstraint("CK_products_seasons_json", "ISJSON([seasons_json]) = 1");
                    table.CheckConstraint("CK_products_sizes_json", "ISJSON([sizes_json]) = 1");
                    table.CheckConstraint("CK_products_style_tags_json", "ISJSON([style_tags_json]) = 1");
                    table.CheckConstraint("CK_products_suitable_body_shapes_json", "ISJSON([suitable_body_shapes_json]) = 1");
                    table.CheckConstraint("CK_products_tags_json", "ISJSON([tags_json]) = 1");
                    table.ForeignKey(
                        name: "FK_products_merchants_merchant_id",
                        column: x => x.merchant_id,
                        principalSchema: "dbo",
                        principalTable: "merchants",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_products_product_categories_category_id",
                        column: x => x.category_id,
                        principalSchema: "dbo",
                        principalTable: "product_categories",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_products_styles_style_id",
                        column: x => x.style_id,
                        principalSchema: "dbo",
                        principalTable: "styles",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "comments",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    post_id = table.Column<int>(type: "int", nullable: false),
                    user_id = table.Column<int>(type: "int", nullable: false),
                    parent_id = table.Column<int>(type: "int", nullable: true),
                    content = table.Column<string>(type: "nvarchar(4000)", maxLength: 4000, nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "SYSUTCDATETIME()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_comments", x => x.id);
                    table.CheckConstraint("CK_comments_not_self", "[parent_id] IS NULL OR [parent_id] <> [id]");
                    table.ForeignKey(
                        name: "FK_comments_comments_parent_id",
                        column: x => x.parent_id,
                        principalSchema: "dbo",
                        principalTable: "comments",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_comments_posts_post_id",
                        column: x => x.post_id,
                        principalSchema: "dbo",
                        principalTable: "posts",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_comments_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "post_hashtags",
                schema: "dbo",
                columns: table => new
                {
                    post_id = table.Column<int>(type: "int", nullable: false),
                    hashtag_id = table.Column<int>(type: "int", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_post_hashtags", x => new { x.post_id, x.hashtag_id });
                    table.ForeignKey(
                        name: "FK_post_hashtags_hashtags_hashtag_id",
                        column: x => x.hashtag_id,
                        principalSchema: "dbo",
                        principalTable: "hashtags",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_post_hashtags_posts_post_id",
                        column: x => x.post_id,
                        principalSchema: "dbo",
                        principalTable: "posts",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "post_images",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    post_id = table.Column<int>(type: "int", nullable: false),
                    image_url = table.Column<string>(type: "nvarchar(2048)", maxLength: 2048, nullable: false),
                    sort_order = table.Column<int>(type: "int", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_post_images", x => x.id);
                    table.CheckConstraint("CK_post_images_sort_order", "[sort_order] >= 0");
                    table.ForeignKey(
                        name: "FK_post_images_posts_post_id",
                        column: x => x.post_id,
                        principalSchema: "dbo",
                        principalTable: "posts",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "post_likes",
                schema: "dbo",
                columns: table => new
                {
                    post_id = table.Column<int>(type: "int", nullable: false),
                    user_id = table.Column<int>(type: "int", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "SYSUTCDATETIME()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_post_likes", x => new { x.post_id, x.user_id });
                    table.ForeignKey(
                        name: "FK_post_likes_posts_post_id",
                        column: x => x.post_id,
                        principalSchema: "dbo",
                        principalTable: "posts",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_post_likes_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "post_saves",
                schema: "dbo",
                columns: table => new
                {
                    post_id = table.Column<int>(type: "int", nullable: false),
                    user_id = table.Column<int>(type: "int", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "SYSUTCDATETIME()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_post_saves", x => new { x.post_id, x.user_id });
                    table.ForeignKey(
                        name: "FK_post_saves_posts_post_id",
                        column: x => x.post_id,
                        principalSchema: "dbo",
                        principalTable: "posts",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_post_saves_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "ai_credit_transactions",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    user_id = table.Column<int>(type: "int", nullable: false),
                    subscription_id = table.Column<int>(type: "int", nullable: true),
                    request_id = table.Column<int>(type: "int", nullable: true),
                    credit_change = table.Column<int>(type: "int", nullable: false),
                    reason = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ai_credit_transactions", x => x.id);
                    table.CheckConstraint("CK_ai_credit_transactions_change", "[credit_change] <> 0");
                    table.ForeignKey(
                        name: "FK_ai_credit_transactions_ai_analysis_requests_request_id",
                        column: x => x.request_id,
                        principalSchema: "dbo",
                        principalTable: "ai_analysis_requests",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_ai_credit_transactions_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_ai_credit_transactions_vip_subscriptions_subscription_id",
                        column: x => x.subscription_id,
                        principalSchema: "dbo",
                        principalTable: "vip_subscriptions",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "saved_outfits",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    user_id = table.Column<int>(type: "int", nullable: false),
                    run_id = table.Column<int>(type: "int", nullable: true),
                    items_snapshot_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "SYSUTCDATETIME()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_saved_outfits", x => x.id);
                    table.CheckConstraint("CK_saved_outfits_items_snapshot_json", "ISJSON([items_snapshot_json]) = 1");
                    table.ForeignKey(
                        name: "FK_saved_outfits_ai_recommendation_runs_run_id",
                        column: x => x.run_id,
                        principalSchema: "dbo",
                        principalTable: "ai_recommendation_runs",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_saved_outfits_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "ai_recommendation_items",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    run_id = table.Column<int>(type: "int", nullable: false),
                    product_id = table.Column<int>(type: "int", nullable: true),
                    external_product_id = table.Column<int>(type: "int", nullable: true),
                    external_product_code = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: true),
                    rank = table.Column<int>(type: "int", nullable: false),
                    score = table.Column<decimal>(type: "decimal(18,8)", precision: 18, scale: 8, nullable: false),
                    reason = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ai_recommendation_items", x => x.id);
                    table.UniqueConstraint("AK_ai_recommendation_items_id_run_id", x => new { x.id, x.run_id });
                    table.CheckConstraint("CK_ai_recommendation_items_product_target", "([product_id] IS NOT NULL AND [external_product_id] IS NULL AND [external_product_code] IS NULL) OR ([product_id] IS NULL AND [external_product_id] IS NOT NULL)");
                    table.CheckConstraint("CK_ai_recommendation_items_rank", "[rank] > 0");
                    table.ForeignKey(
                        name: "FK_ai_recommendation_items_ai_recommendation_runs_run_id",
                        column: x => x.run_id,
                        principalSchema: "dbo",
                        principalTable: "ai_recommendation_runs",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_ai_recommendation_items_external_products_external_product_id",
                        column: x => x.external_product_id,
                        principalSchema: "dbo",
                        principalTable: "external_products",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_ai_recommendation_items_products_product_id",
                        column: x => x.product_id,
                        principalSchema: "dbo",
                        principalTable: "products",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "campaign_impressions",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    campaign_id = table.Column<int>(type: "int", nullable: false),
                    product_id = table.Column<int>(type: "int", nullable: true),
                    user_id = table.Column<int>(type: "int", nullable: true),
                    occurred_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "SYSUTCDATETIME()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_campaign_impressions", x => x.id);
                    table.ForeignKey(
                        name: "FK_campaign_impressions_campaigns_campaign_id",
                        column: x => x.campaign_id,
                        principalSchema: "dbo",
                        principalTable: "campaigns",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_campaign_impressions_products_product_id",
                        column: x => x.product_id,
                        principalSchema: "dbo",
                        principalTable: "products",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_campaign_impressions_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "campaign_products",
                schema: "dbo",
                columns: table => new
                {
                    campaign_id = table.Column<int>(type: "int", nullable: false),
                    product_id = table.Column<int>(type: "int", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_campaign_products", x => new { x.campaign_id, x.product_id });
                    table.ForeignKey(
                        name: "FK_campaign_products_campaigns_campaign_id",
                        column: x => x.campaign_id,
                        principalSchema: "dbo",
                        principalTable: "campaigns",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_campaign_products_products_product_id",
                        column: x => x.product_id,
                        principalSchema: "dbo",
                        principalTable: "products",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "post_products",
                schema: "dbo",
                columns: table => new
                {
                    post_id = table.Column<int>(type: "int", nullable: false),
                    product_id = table.Column<int>(type: "int", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_post_products", x => new { x.post_id, x.product_id });
                    table.ForeignKey(
                        name: "FK_post_products_posts_post_id",
                        column: x => x.post_id,
                        principalSchema: "dbo",
                        principalTable: "posts",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_post_products_products_product_id",
                        column: x => x.product_id,
                        principalSchema: "dbo",
                        principalTable: "products",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "product_images",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    product_id = table.Column<int>(type: "int", nullable: false),
                    image_url = table.Column<string>(type: "nvarchar(2048)", maxLength: 2048, nullable: false),
                    sort_order = table.Column<int>(type: "int", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_product_images", x => x.id);
                    table.CheckConstraint("CK_product_images_sort_order", "[sort_order] >= 0");
                    table.ForeignKey(
                        name: "FK_product_images_products_product_id",
                        column: x => x.product_id,
                        principalSchema: "dbo",
                        principalTable: "products",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "reports",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    reporter_id = table.Column<int>(type: "int", nullable: false),
                    post_id = table.Column<int>(type: "int", nullable: true),
                    comment_id = table.Column<int>(type: "int", nullable: true),
                    reason = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: false),
                    status = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false, defaultValue: "pending")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_reports", x => x.id);
                    table.CheckConstraint("CK_reports_target", "([post_id] IS NOT NULL AND [comment_id] IS NULL) OR ([post_id] IS NULL AND [comment_id] IS NOT NULL)");
                    table.ForeignKey(
                        name: "FK_reports_comments_comment_id",
                        column: x => x.comment_id,
                        principalSchema: "dbo",
                        principalTable: "comments",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_reports_posts_post_id",
                        column: x => x.post_id,
                        principalSchema: "dbo",
                        principalTable: "posts",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_reports_users_reporter_id",
                        column: x => x.reporter_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "ai_feedback",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    user_id = table.Column<int>(type: "int", nullable: false),
                    run_id = table.Column<int>(type: "int", nullable: false),
                    item_id = table.Column<int>(type: "int", nullable: true),
                    rating = table.Column<int>(type: "int", nullable: false),
                    comment = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ai_feedback", x => x.id);
                    table.CheckConstraint("CK_ai_feedback_rating", "[rating] BETWEEN 1 AND 5");
                    table.ForeignKey(
                        name: "FK_ai_feedback_ai_recommendation_items_item_id_run_id",
                        columns: x => new { x.item_id, x.run_id },
                        principalSchema: "dbo",
                        principalTable: "ai_recommendation_items",
                        principalColumns: new[] { "id", "run_id" });
                    table.ForeignKey(
                        name: "FK_ai_feedback_ai_recommendation_runs_run_id",
                        column: x => x.run_id,
                        principalSchema: "dbo",
                        principalTable: "ai_recommendation_runs",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_ai_feedback_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "ai_recommendation_events",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    run_id = table.Column<int>(type: "int", nullable: false),
                    item_id = table.Column<int>(type: "int", nullable: true),
                    user_id = table.Column<int>(type: "int", nullable: true),
                    event_type = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    session_id = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    metadata_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    occurred_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "SYSUTCDATETIME()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ai_recommendation_events", x => x.id);
                    table.CheckConstraint("CK_ai_recommendation_events_item", "[event_type] = 'impression' OR [item_id] IS NOT NULL");
                    table.CheckConstraint("CK_ai_recommendation_events_metadata_json", "ISJSON([metadata_json]) = 1");
                    table.CheckConstraint("CK_ai_recommendation_events_type", "[event_type] IN ('impression','click','save','dismiss','purchase')");
                    table.ForeignKey(
                        name: "FK_ai_recommendation_events_ai_recommendation_items_item_id_run_id",
                        columns: x => new { x.item_id, x.run_id },
                        principalSchema: "dbo",
                        principalTable: "ai_recommendation_items",
                        principalColumns: new[] { "id", "run_id" });
                    table.ForeignKey(
                        name: "FK_ai_recommendation_events_ai_recommendation_runs_run_id",
                        column: x => x.run_id,
                        principalSchema: "dbo",
                        principalTable: "ai_recommendation_runs",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_ai_recommendation_events_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "campaign_clicks",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    campaign_id = table.Column<int>(type: "int", nullable: false),
                    product_id = table.Column<int>(type: "int", nullable: true),
                    user_id = table.Column<int>(type: "int", nullable: true),
                    impression_id = table.Column<int>(type: "int", nullable: true),
                    occurred_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "SYSUTCDATETIME()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_campaign_clicks", x => x.id);
                    table.ForeignKey(
                        name: "FK_campaign_clicks_campaign_impressions_impression_id",
                        column: x => x.impression_id,
                        principalSchema: "dbo",
                        principalTable: "campaign_impressions",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_campaign_clicks_campaigns_campaign_id",
                        column: x => x.campaign_id,
                        principalSchema: "dbo",
                        principalTable: "campaigns",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_campaign_clicks_products_product_id",
                        column: x => x.product_id,
                        principalSchema: "dbo",
                        principalTable: "products",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_campaign_clicks_users_user_id",
                        column: x => x.user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "admin_moderation_actions",
                schema: "dbo",
                columns: table => new
                {
                    id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    admin_user_id = table.Column<int>(type: "int", nullable: false),
                    report_id = table.Column<int>(type: "int", nullable: true),
                    target_user_id = table.Column<int>(type: "int", nullable: true),
                    merchant_id = table.Column<int>(type: "int", nullable: true),
                    action = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "SYSUTCDATETIME()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_admin_moderation_actions", x => x.id);
                    table.ForeignKey(
                        name: "FK_admin_moderation_actions_merchants_merchant_id",
                        column: x => x.merchant_id,
                        principalSchema: "dbo",
                        principalTable: "merchants",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_admin_moderation_actions_reports_report_id",
                        column: x => x.report_id,
                        principalSchema: "dbo",
                        principalTable: "reports",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_admin_moderation_actions_users_admin_user_id",
                        column: x => x.admin_user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_admin_moderation_actions_users_target_user_id",
                        column: x => x.target_user_id,
                        principalSchema: "dbo",
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateIndex(
                name: "IX_admin_moderation_actions_admin_user_id_created_at",
                schema: "dbo",
                table: "admin_moderation_actions",
                columns: new[] { "admin_user_id", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_admin_moderation_actions_merchant_id",
                schema: "dbo",
                table: "admin_moderation_actions",
                column: "merchant_id");

            migrationBuilder.CreateIndex(
                name: "IX_admin_moderation_actions_report_id",
                schema: "dbo",
                table: "admin_moderation_actions",
                column: "report_id");

            migrationBuilder.CreateIndex(
                name: "IX_admin_moderation_actions_target_user_id",
                schema: "dbo",
                table: "admin_moderation_actions",
                column: "target_user_id");

            migrationBuilder.CreateIndex(
                name: "IX_ai_analysis_requests_status",
                schema: "dbo",
                table: "ai_analysis_requests",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_ai_analysis_requests_user_id_created_at",
                schema: "dbo",
                table: "ai_analysis_requests",
                columns: new[] { "user_id", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_ai_credit_transactions_request_id",
                schema: "dbo",
                table: "ai_credit_transactions",
                column: "request_id");

            migrationBuilder.CreateIndex(
                name: "IX_ai_credit_transactions_subscription_id",
                schema: "dbo",
                table: "ai_credit_transactions",
                column: "subscription_id");

            migrationBuilder.CreateIndex(
                name: "IX_ai_credit_transactions_user_id_id",
                schema: "dbo",
                table: "ai_credit_transactions",
                columns: new[] { "user_id", "id" });

            migrationBuilder.CreateIndex(
                name: "IX_ai_feedback_item_id_run_id",
                schema: "dbo",
                table: "ai_feedback",
                columns: new[] { "item_id", "run_id" });

            migrationBuilder.CreateIndex(
                name: "IX_ai_feedback_run_id_user_id",
                schema: "dbo",
                table: "ai_feedback",
                columns: new[] { "run_id", "user_id" });

            migrationBuilder.CreateIndex(
                name: "IX_ai_feedback_user_id",
                schema: "dbo",
                table: "ai_feedback",
                column: "user_id");

            migrationBuilder.CreateIndex(
                name: "IX_ai_recommendation_events_item_id_event_type_occurred_at",
                schema: "dbo",
                table: "ai_recommendation_events",
                columns: new[] { "item_id", "event_type", "occurred_at" });

            migrationBuilder.CreateIndex(
                name: "IX_ai_recommendation_events_item_id_run_id",
                schema: "dbo",
                table: "ai_recommendation_events",
                columns: new[] { "item_id", "run_id" });

            migrationBuilder.CreateIndex(
                name: "IX_ai_recommendation_events_run_id_occurred_at",
                schema: "dbo",
                table: "ai_recommendation_events",
                columns: new[] { "run_id", "occurred_at" });

            migrationBuilder.CreateIndex(
                name: "IX_ai_recommendation_events_user_id_occurred_at",
                schema: "dbo",
                table: "ai_recommendation_events",
                columns: new[] { "user_id", "occurred_at" });

            migrationBuilder.CreateIndex(
                name: "IX_ai_recommendation_items_external_product_id",
                schema: "dbo",
                table: "ai_recommendation_items",
                column: "external_product_id");

            migrationBuilder.CreateIndex(
                name: "IX_ai_recommendation_items_product_id",
                schema: "dbo",
                table: "ai_recommendation_items",
                column: "product_id");

            migrationBuilder.CreateIndex(
                name: "IX_ai_recommendation_items_run_id_external_product_id",
                schema: "dbo",
                table: "ai_recommendation_items",
                columns: new[] { "run_id", "external_product_id" },
                unique: true,
                filter: "[external_product_id] IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "IX_ai_recommendation_items_run_id_product_id",
                schema: "dbo",
                table: "ai_recommendation_items",
                columns: new[] { "run_id", "product_id" },
                unique: true,
                filter: "[product_id] IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "IX_ai_recommendation_items_run_id_rank",
                schema: "dbo",
                table: "ai_recommendation_items",
                columns: new[] { "run_id", "rank" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_ai_recommendation_runs_request_id_created_at",
                schema: "dbo",
                table: "ai_recommendation_runs",
                columns: new[] { "request_id", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_campaign_clicks_campaign_id_occurred_at",
                schema: "dbo",
                table: "campaign_clicks",
                columns: new[] { "campaign_id", "occurred_at" });

            migrationBuilder.CreateIndex(
                name: "IX_campaign_clicks_impression_id",
                schema: "dbo",
                table: "campaign_clicks",
                column: "impression_id");

            migrationBuilder.CreateIndex(
                name: "IX_campaign_clicks_product_id",
                schema: "dbo",
                table: "campaign_clicks",
                column: "product_id");

            migrationBuilder.CreateIndex(
                name: "IX_campaign_clicks_user_id",
                schema: "dbo",
                table: "campaign_clicks",
                column: "user_id");

            migrationBuilder.CreateIndex(
                name: "IX_campaign_impressions_campaign_id_occurred_at",
                schema: "dbo",
                table: "campaign_impressions",
                columns: new[] { "campaign_id", "occurred_at" });

            migrationBuilder.CreateIndex(
                name: "IX_campaign_impressions_product_id",
                schema: "dbo",
                table: "campaign_impressions",
                column: "product_id");

            migrationBuilder.CreateIndex(
                name: "IX_campaign_impressions_user_id",
                schema: "dbo",
                table: "campaign_impressions",
                column: "user_id");

            migrationBuilder.CreateIndex(
                name: "IX_campaign_products_product_id",
                schema: "dbo",
                table: "campaign_products",
                column: "product_id");

            migrationBuilder.CreateIndex(
                name: "IX_campaigns_merchant_id",
                schema: "dbo",
                table: "campaigns",
                column: "merchant_id");

            migrationBuilder.CreateIndex(
                name: "IX_campaigns_status_start_at_end_at",
                schema: "dbo",
                table: "campaigns",
                columns: new[] { "status", "start_at", "end_at" });

            migrationBuilder.CreateIndex(
                name: "IX_comments_parent_id",
                schema: "dbo",
                table: "comments",
                column: "parent_id");

            migrationBuilder.CreateIndex(
                name: "IX_comments_post_id_created_at",
                schema: "dbo",
                table: "comments",
                columns: new[] { "post_id", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_comments_user_id",
                schema: "dbo",
                table: "comments",
                column: "user_id");

            migrationBuilder.CreateIndex(
                name: "IX_external_products_category_id",
                schema: "dbo",
                table: "external_products",
                column: "category_id");

            migrationBuilder.CreateIndex(
                name: "IX_external_products_gender_garment_type",
                schema: "dbo",
                table: "external_products",
                columns: new[] { "gender", "garment_type" });

            migrationBuilder.CreateIndex(
                name: "IX_external_products_source_source_product_code",
                schema: "dbo",
                table: "external_products",
                columns: new[] { "source", "source_product_code" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_external_products_status_is_available_category_id_price",
                schema: "dbo",
                table: "external_products",
                columns: new[] { "status", "is_available", "category_id", "price" });

            migrationBuilder.CreateIndex(
                name: "IX_external_products_style_id",
                schema: "dbo",
                table: "external_products",
                column: "style_id");

            migrationBuilder.CreateIndex(
                name: "IX_fashion_profile_styles_style_id",
                schema: "dbo",
                table: "fashion_profile_styles",
                column: "style_id");

            migrationBuilder.CreateIndex(
                name: "IX_fashion_profiles_user_id",
                schema: "dbo",
                table: "fashion_profiles",
                column: "user_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_follows_following_id",
                schema: "dbo",
                table: "follows",
                column: "following_id");

            migrationBuilder.CreateIndex(
                name: "IX_hashtags_name",
                schema: "dbo",
                table: "hashtags",
                column: "name",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_merchants_owner_user_id",
                schema: "dbo",
                table: "merchants",
                column: "owner_user_id");

            migrationBuilder.CreateIndex(
                name: "IX_merchants_status",
                schema: "dbo",
                table: "merchants",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_password_reset_tokens_token_hash",
                schema: "dbo",
                table: "password_reset_tokens",
                column: "token_hash",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_password_reset_tokens_user_id_expires_at",
                schema: "dbo",
                table: "password_reset_tokens",
                columns: new[] { "user_id", "expires_at" });

            migrationBuilder.CreateIndex(
                name: "IX_post_hashtags_hashtag_id",
                schema: "dbo",
                table: "post_hashtags",
                column: "hashtag_id");

            migrationBuilder.CreateIndex(
                name: "IX_post_images_post_id_sort_order",
                schema: "dbo",
                table: "post_images",
                columns: new[] { "post_id", "sort_order" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_post_likes_user_id",
                schema: "dbo",
                table: "post_likes",
                column: "user_id");

            migrationBuilder.CreateIndex(
                name: "IX_post_products_product_id",
                schema: "dbo",
                table: "post_products",
                column: "product_id");

            migrationBuilder.CreateIndex(
                name: "IX_post_saves_user_id_created_at",
                schema: "dbo",
                table: "post_saves",
                columns: new[] { "user_id", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_posts_status_visibility_created_at",
                schema: "dbo",
                table: "posts",
                columns: new[] { "status", "visibility", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_posts_user_id_created_at",
                schema: "dbo",
                table: "posts",
                columns: new[] { "user_id", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_product_categories_name",
                schema: "dbo",
                table: "product_categories",
                column: "name",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_product_categories_parent_id",
                schema: "dbo",
                table: "product_categories",
                column: "parent_id");

            migrationBuilder.CreateIndex(
                name: "IX_product_images_product_id_sort_order",
                schema: "dbo",
                table: "product_images",
                columns: new[] { "product_id", "sort_order" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_products_brand",
                schema: "dbo",
                table: "products",
                column: "brand");

            migrationBuilder.CreateIndex(
                name: "IX_products_category_id",
                schema: "dbo",
                table: "products",
                column: "category_id");

            migrationBuilder.CreateIndex(
                name: "IX_products_gender_garment_type",
                schema: "dbo",
                table: "products",
                columns: new[] { "gender", "garment_type" });

            migrationBuilder.CreateIndex(
                name: "IX_products_merchant_id",
                schema: "dbo",
                table: "products",
                column: "merchant_id");

            migrationBuilder.CreateIndex(
                name: "IX_products_status_is_available_category_id_price",
                schema: "dbo",
                table: "products",
                columns: new[] { "status", "is_available", "category_id", "price" });

            migrationBuilder.CreateIndex(
                name: "IX_products_style_id",
                schema: "dbo",
                table: "products",
                column: "style_id");

            migrationBuilder.CreateIndex(
                name: "IX_reports_comment_id",
                schema: "dbo",
                table: "reports",
                column: "comment_id");

            migrationBuilder.CreateIndex(
                name: "IX_reports_post_id",
                schema: "dbo",
                table: "reports",
                column: "post_id");

            migrationBuilder.CreateIndex(
                name: "IX_reports_reporter_id",
                schema: "dbo",
                table: "reports",
                column: "reporter_id");

            migrationBuilder.CreateIndex(
                name: "IX_reports_status",
                schema: "dbo",
                table: "reports",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_roles_code",
                schema: "dbo",
                table: "roles",
                column: "code",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_saved_outfits_run_id",
                schema: "dbo",
                table: "saved_outfits",
                column: "run_id");

            migrationBuilder.CreateIndex(
                name: "IX_saved_outfits_user_id_created_at",
                schema: "dbo",
                table: "saved_outfits",
                columns: new[] { "user_id", "created_at" });

            migrationBuilder.CreateIndex(
                name: "IX_styles_name",
                schema: "dbo",
                table: "styles",
                column: "name",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_user_profiles_user_id",
                schema: "dbo",
                table: "user_profiles",
                column: "user_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_user_roles_role_id",
                schema: "dbo",
                table: "user_roles",
                column: "role_id");

            migrationBuilder.CreateIndex(
                name: "IX_users_email",
                schema: "dbo",
                table: "users",
                column: "email",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_vip_subscriptions_plan_id",
                schema: "dbo",
                table: "vip_subscriptions",
                column: "plan_id");

            migrationBuilder.CreateIndex(
                name: "IX_vip_subscriptions_user_id_status_ends_at",
                schema: "dbo",
                table: "vip_subscriptions",
                columns: new[] { "user_id", "status", "ends_at" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "admin_moderation_actions",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "ai_credit_transactions",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "ai_feedback",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "ai_recommendation_events",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "campaign_clicks",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "campaign_products",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "fashion_profile_styles",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "follows",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "password_reset_tokens",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "post_hashtags",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "post_images",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "post_likes",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "post_products",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "post_saves",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "product_images",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "saved_outfits",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "user_profiles",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "user_roles",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "reports",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "vip_subscriptions",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "ai_recommendation_items",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "campaign_impressions",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "fashion_profiles",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "hashtags",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "roles",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "comments",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "vip_plans",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "ai_recommendation_runs",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "external_products",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "campaigns",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "products",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "posts",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "ai_analysis_requests",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "merchants",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "product_categories",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "styles",
                schema: "dbo");

            migrationBuilder.DropTable(
                name: "users",
                schema: "dbo");
        }
    }
}
