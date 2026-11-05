IF OBJECT_ID(N'[__EFMigrationsHistory]') IS NULL
BEGIN
    CREATE TABLE [__EFMigrationsHistory] (
        [MigrationId] nvarchar(150) NOT NULL,
        [ProductVersion] nvarchar(32) NOT NULL,
        CONSTRAINT [PK___EFMigrationsHistory] PRIMARY KEY ([MigrationId])
    );
END;
GO

BEGIN TRANSACTION;
CREATE TABLE [dbo].[hashtags] (
    [id] int NOT NULL IDENTITY,
    [name] nvarchar(100) NOT NULL,
    CONSTRAINT [PK_hashtags] PRIMARY KEY ([id])
);

CREATE TABLE [dbo].[product_categories] (
    [id] int NOT NULL IDENTITY,
    [name] nvarchar(150) NOT NULL,
    [parent_id] int NULL,
    CONSTRAINT [PK_product_categories] PRIMARY KEY ([id]),
    CONSTRAINT [CK_product_categories_not_self] CHECK ([parent_id] IS NULL OR [parent_id] <> [id]),
    CONSTRAINT [FK_product_categories_product_categories_parent_id] FOREIGN KEY ([parent_id]) REFERENCES [dbo].[product_categories] ([id])
);

CREATE TABLE [dbo].[roles] (
    [id] int NOT NULL IDENTITY,
    [code] nvarchar(50) NOT NULL,
    [name] nvarchar(100) NOT NULL,
    CONSTRAINT [PK_roles] PRIMARY KEY ([id])
);

CREATE TABLE [dbo].[styles] (
    [id] int NOT NULL IDENTITY,
    [name] nvarchar(100) NOT NULL,
    [description] nvarchar(2000) NULL,
    [is_active] bit NOT NULL DEFAULT CAST(1 AS bit),
    CONSTRAINT [PK_styles] PRIMARY KEY ([id])
);

CREATE TABLE [dbo].[users] (
    [id] int NOT NULL IDENTITY,
    [email] nvarchar(254) NOT NULL,
    [password_hash] nvarchar(512) NOT NULL,
    [status] nvarchar(32) NOT NULL DEFAULT N'active',
    [created_at] datetime2 NOT NULL DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_users] PRIMARY KEY ([id])
);

CREATE TABLE [dbo].[vip_plans] (
    [id] int NOT NULL IDENTITY,
    [name] nvarchar(100) NOT NULL,
    [credits_per_period] int NOT NULL,
    [duration_days] int NOT NULL,
    [demo_price] decimal(18,2) NOT NULL,
    CONSTRAINT [PK_vip_plans] PRIMARY KEY ([id]),
    CONSTRAINT [CK_vip_plans_values] CHECK ([credits_per_period] >= 0 AND [duration_days] > 0 AND [demo_price] >= 0)
);

CREATE TABLE [dbo].[external_products] (
    [id] int NOT NULL IDENTITY,
    [source] nvarchar(64) NOT NULL,
    [source_product_code] nvarchar(200) NOT NULL,
    [category_id] int NULL,
    [name] nvarchar(200) NOT NULL,
    [price] decimal(18,2) NOT NULL,
    [product_url] nvarchar(2048) NOT NULL,
    [image_url] nvarchar(2048) NULL,
    [currency] nvarchar(3) NOT NULL DEFAULT N'VND',
    [status] nvarchar(32) NOT NULL DEFAULT N'active',
    [last_synced_at] datetime2 NULL,
    [description] nvarchar(4000) NULL,
    [brand] nvarchar(150) NULL,
    [gender] nvarchar(32) NULL,
    [garment_type] nvarchar(80) NULL,
    [color] nvarchar(80) NULL,
    [material] nvarchar(200) NULL,
    [pattern] nvarchar(80) NULL,
    [fit] nvarchar(80) NULL,
    [style_id] int NULL,
    [sizes_json] nvarchar(max) NOT NULL,
    [style_tags_json] nvarchar(max) NOT NULL,
    [suitable_body_shapes_json] nvarchar(max) NOT NULL,
    [occasions_json] nvarchar(max) NOT NULL,
    [seasons_json] nvarchar(max) NOT NULL,
    [tags_json] nvarchar(max) NOT NULL,
    [embedding_json] nvarchar(max) NULL,
    [embedding_model] nvarchar(150) NULL,
    [is_available] bit NOT NULL DEFAULT CAST(1 AS bit),
    [created_at] datetime2 NOT NULL DEFAULT (SYSUTCDATETIME()),
    [updated_at] datetime2 NOT NULL DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_external_products] PRIMARY KEY ([id]),
    CONSTRAINT [CK_external_products_embedding_json] CHECK ([embedding_json] IS NULL OR ISJSON([embedding_json]) = 1),
    CONSTRAINT [CK_external_products_occasions_json] CHECK (ISJSON([occasions_json]) = 1),
    CONSTRAINT [CK_external_products_price] CHECK ([price] >= 0),
    CONSTRAINT [CK_external_products_seasons_json] CHECK (ISJSON([seasons_json]) = 1),
    CONSTRAINT [CK_external_products_sizes_json] CHECK (ISJSON([sizes_json]) = 1),
    CONSTRAINT [CK_external_products_style_tags_json] CHECK (ISJSON([style_tags_json]) = 1),
    CONSTRAINT [CK_external_products_suitable_body_shapes_json] CHECK (ISJSON([suitable_body_shapes_json]) = 1),
    CONSTRAINT [CK_external_products_tags_json] CHECK (ISJSON([tags_json]) = 1),
    CONSTRAINT [FK_external_products_product_categories_category_id] FOREIGN KEY ([category_id]) REFERENCES [dbo].[product_categories] ([id]),
    CONSTRAINT [FK_external_products_styles_style_id] FOREIGN KEY ([style_id]) REFERENCES [dbo].[styles] ([id])
);

CREATE TABLE [dbo].[ai_analysis_requests] (
    [id] int NOT NULL IDENTITY,
    [user_id] int NOT NULL,
    [image_path] nvarchar(2048) NOT NULL,
    [status] nvarchar(32) NOT NULL DEFAULT N'pending',
    [created_at] datetime2 NOT NULL DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_ai_analysis_requests] PRIMARY KEY ([id]),
    CONSTRAINT [FK_ai_analysis_requests_users_user_id] FOREIGN KEY ([user_id]) REFERENCES [dbo].[users] ([id])
);

CREATE TABLE [dbo].[fashion_profiles] (
    [id] int NOT NULL IDENTITY,
    [user_id] int NOT NULL,
    [body_shape] nvarchar(50) NULL,
    [budget_min] decimal(18,2) NOT NULL,
    [budget_max] decimal(18,2) NOT NULL,
    [occasion] nvarchar(120) NULL,
    CONSTRAINT [PK_fashion_profiles] PRIMARY KEY ([id]),
    CONSTRAINT [CK_fashion_profiles_budget] CHECK ([budget_min] >= 0 AND [budget_max] >= [budget_min]),
    CONSTRAINT [FK_fashion_profiles_users_user_id] FOREIGN KEY ([user_id]) REFERENCES [dbo].[users] ([id])
);

CREATE TABLE [dbo].[follows] (
    [follower_id] int NOT NULL,
    [following_id] int NOT NULL,
    [created_at] datetime2 NOT NULL DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_follows] PRIMARY KEY ([follower_id], [following_id]),
    CONSTRAINT [CK_follows_not_self] CHECK ([follower_id] <> [following_id]),
    CONSTRAINT [FK_follows_users_follower_id] FOREIGN KEY ([follower_id]) REFERENCES [dbo].[users] ([id]),
    CONSTRAINT [FK_follows_users_following_id] FOREIGN KEY ([following_id]) REFERENCES [dbo].[users] ([id])
);

CREATE TABLE [dbo].[merchants] (
    [id] int NOT NULL IDENTITY,
    [owner_user_id] int NOT NULL,
    [shop_name] nvarchar(200) NOT NULL,
    [description] nvarchar(4000) NULL,
    [status] nvarchar(32) NOT NULL DEFAULT N'pending',
    CONSTRAINT [PK_merchants] PRIMARY KEY ([id]),
    CONSTRAINT [FK_merchants_users_owner_user_id] FOREIGN KEY ([owner_user_id]) REFERENCES [dbo].[users] ([id])
);

CREATE TABLE [dbo].[password_reset_tokens] (
    [id] int NOT NULL IDENTITY,
    [user_id] int NOT NULL,
    [token_hash] nvarchar(128) NOT NULL,
    [expires_at] datetime2 NOT NULL,
    [used_at] datetime2 NULL,
    CONSTRAINT [PK_password_reset_tokens] PRIMARY KEY ([id]),
    CONSTRAINT [FK_password_reset_tokens_users_user_id] FOREIGN KEY ([user_id]) REFERENCES [dbo].[users] ([id])
);

CREATE TABLE [dbo].[posts] (
    [id] int NOT NULL IDENTITY,
    [user_id] int NOT NULL,
    [caption] nvarchar(max) NOT NULL,
    [visibility] nvarchar(32) NOT NULL DEFAULT N'public',
    [status] nvarchar(32) NOT NULL DEFAULT N'active',
    [created_at] datetime2 NOT NULL DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_posts] PRIMARY KEY ([id]),
    CONSTRAINT [FK_posts_users_user_id] FOREIGN KEY ([user_id]) REFERENCES [dbo].[users] ([id])
);

CREATE TABLE [dbo].[user_profiles] (
    [id] int NOT NULL IDENTITY,
    [user_id] int NOT NULL,
    [display_name] nvarchar(150) NOT NULL,
    [avatar_url] nvarchar(2048) NULL,
    [bio] nvarchar(2000) NULL,
    CONSTRAINT [PK_user_profiles] PRIMARY KEY ([id]),
    CONSTRAINT [FK_user_profiles_users_user_id] FOREIGN KEY ([user_id]) REFERENCES [dbo].[users] ([id])
);

CREATE TABLE [dbo].[user_roles] (
    [user_id] int NOT NULL,
    [role_id] int NOT NULL,
    CONSTRAINT [PK_user_roles] PRIMARY KEY ([user_id], [role_id]),
    CONSTRAINT [FK_user_roles_roles_role_id] FOREIGN KEY ([role_id]) REFERENCES [dbo].[roles] ([id]),
    CONSTRAINT [FK_user_roles_users_user_id] FOREIGN KEY ([user_id]) REFERENCES [dbo].[users] ([id])
);

CREATE TABLE [dbo].[vip_subscriptions] (
    [id] int NOT NULL IDENTITY,
    [user_id] int NOT NULL,
    [plan_id] int NOT NULL,
    [starts_at] datetime2 NOT NULL,
    [ends_at] datetime2 NOT NULL,
    [status] nvarchar(32) NOT NULL DEFAULT N'active',
    CONSTRAINT [PK_vip_subscriptions] PRIMARY KEY ([id]),
    CONSTRAINT [CK_vip_subscriptions_dates] CHECK ([ends_at] > [starts_at]),
    CONSTRAINT [FK_vip_subscriptions_users_user_id] FOREIGN KEY ([user_id]) REFERENCES [dbo].[users] ([id]),
    CONSTRAINT [FK_vip_subscriptions_vip_plans_plan_id] FOREIGN KEY ([plan_id]) REFERENCES [dbo].[vip_plans] ([id])
);

CREATE TABLE [dbo].[ai_recommendation_runs] (
    [id] int NOT NULL IDENTITY,
    [request_id] int NOT NULL,
    [model_version] nvarchar(150) NOT NULL,
    [preferences_json] nvarchar(max) NOT NULL,
    [created_at] datetime2 NOT NULL DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_ai_recommendation_runs] PRIMARY KEY ([id]),
    CONSTRAINT [CK_ai_recommendation_runs_preferences_json] CHECK (ISJSON([preferences_json]) = 1),
    CONSTRAINT [FK_ai_recommendation_runs_ai_analysis_requests_request_id] FOREIGN KEY ([request_id]) REFERENCES [dbo].[ai_analysis_requests] ([id])
);

CREATE TABLE [dbo].[fashion_profile_styles] (
    [fashion_profile_id] int NOT NULL,
    [style_id] int NOT NULL,
    CONSTRAINT [PK_fashion_profile_styles] PRIMARY KEY ([fashion_profile_id], [style_id]),
    CONSTRAINT [FK_fashion_profile_styles_fashion_profiles_fashion_profile_id] FOREIGN KEY ([fashion_profile_id]) REFERENCES [dbo].[fashion_profiles] ([id]),
    CONSTRAINT [FK_fashion_profile_styles_styles_style_id] FOREIGN KEY ([style_id]) REFERENCES [dbo].[styles] ([id])
);

CREATE TABLE [dbo].[campaigns] (
    [id] int NOT NULL IDENTITY,
    [merchant_id] int NOT NULL,
    [name] nvarchar(200) NOT NULL,
    [start_at] datetime2 NOT NULL,
    [end_at] datetime2 NOT NULL,
    [status] nvarchar(32) NOT NULL DEFAULT N'draft',
    CONSTRAINT [PK_campaigns] PRIMARY KEY ([id]),
    CONSTRAINT [CK_campaigns_dates] CHECK ([end_at] > [start_at]),
    CONSTRAINT [FK_campaigns_merchants_merchant_id] FOREIGN KEY ([merchant_id]) REFERENCES [dbo].[merchants] ([id])
);

CREATE TABLE [dbo].[products] (
    [id] int NOT NULL IDENTITY,
    [merchant_id] int NOT NULL,
    [category_id] int NOT NULL,
    [name] nvarchar(200) NOT NULL,
    [price] decimal(18,2) NOT NULL,
    [external_url] nvarchar(2048) NOT NULL,
    [status] nvarchar(32) NOT NULL DEFAULT N'active',
    [currency] nvarchar(3) NOT NULL DEFAULT N'VND',
    [description] nvarchar(4000) NULL,
    [brand] nvarchar(150) NULL,
    [gender] nvarchar(32) NULL,
    [garment_type] nvarchar(80) NULL,
    [color] nvarchar(80) NULL,
    [material] nvarchar(200) NULL,
    [pattern] nvarchar(80) NULL,
    [fit] nvarchar(80) NULL,
    [style_id] int NULL,
    [sizes_json] nvarchar(max) NOT NULL,
    [style_tags_json] nvarchar(max) NOT NULL,
    [suitable_body_shapes_json] nvarchar(max) NOT NULL,
    [occasions_json] nvarchar(max) NOT NULL,
    [seasons_json] nvarchar(max) NOT NULL,
    [tags_json] nvarchar(max) NOT NULL,
    [embedding_json] nvarchar(max) NULL,
    [embedding_model] nvarchar(150) NULL,
    [is_available] bit NOT NULL DEFAULT CAST(1 AS bit),
    [created_at] datetime2 NOT NULL DEFAULT (SYSUTCDATETIME()),
    [updated_at] datetime2 NOT NULL DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_products] PRIMARY KEY ([id]),
    CONSTRAINT [CK_products_embedding_json] CHECK ([embedding_json] IS NULL OR ISJSON([embedding_json]) = 1),
    CONSTRAINT [CK_products_occasions_json] CHECK (ISJSON([occasions_json]) = 1),
    CONSTRAINT [CK_products_price] CHECK ([price] >= 0),
    CONSTRAINT [CK_products_seasons_json] CHECK (ISJSON([seasons_json]) = 1),
    CONSTRAINT [CK_products_sizes_json] CHECK (ISJSON([sizes_json]) = 1),
    CONSTRAINT [CK_products_style_tags_json] CHECK (ISJSON([style_tags_json]) = 1),
    CONSTRAINT [CK_products_suitable_body_shapes_json] CHECK (ISJSON([suitable_body_shapes_json]) = 1),
    CONSTRAINT [CK_products_tags_json] CHECK (ISJSON([tags_json]) = 1),
    CONSTRAINT [FK_products_merchants_merchant_id] FOREIGN KEY ([merchant_id]) REFERENCES [dbo].[merchants] ([id]),
    CONSTRAINT [FK_products_product_categories_category_id] FOREIGN KEY ([category_id]) REFERENCES [dbo].[product_categories] ([id]),
    CONSTRAINT [FK_products_styles_style_id] FOREIGN KEY ([style_id]) REFERENCES [dbo].[styles] ([id])
);

CREATE TABLE [dbo].[comments] (
    [id] int NOT NULL IDENTITY,
    [post_id] int NOT NULL,
    [user_id] int NOT NULL,
    [parent_id] int NULL,
    [content] nvarchar(4000) NOT NULL,
    [created_at] datetime2 NOT NULL DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_comments] PRIMARY KEY ([id]),
    CONSTRAINT [CK_comments_not_self] CHECK ([parent_id] IS NULL OR [parent_id] <> [id]),
    CONSTRAINT [FK_comments_comments_parent_id] FOREIGN KEY ([parent_id]) REFERENCES [dbo].[comments] ([id]),
    CONSTRAINT [FK_comments_posts_post_id] FOREIGN KEY ([post_id]) REFERENCES [dbo].[posts] ([id]),
    CONSTRAINT [FK_comments_users_user_id] FOREIGN KEY ([user_id]) REFERENCES [dbo].[users] ([id])
);

CREATE TABLE [dbo].[post_hashtags] (
    [post_id] int NOT NULL,
    [hashtag_id] int NOT NULL,
    CONSTRAINT [PK_post_hashtags] PRIMARY KEY ([post_id], [hashtag_id]),
    CONSTRAINT [FK_post_hashtags_hashtags_hashtag_id] FOREIGN KEY ([hashtag_id]) REFERENCES [dbo].[hashtags] ([id]),
    CONSTRAINT [FK_post_hashtags_posts_post_id] FOREIGN KEY ([post_id]) REFERENCES [dbo].[posts] ([id])
);

CREATE TABLE [dbo].[post_images] (
    [id] int NOT NULL IDENTITY,
    [post_id] int NOT NULL,
    [image_url] nvarchar(2048) NOT NULL,
    [sort_order] int NOT NULL,
    CONSTRAINT [PK_post_images] PRIMARY KEY ([id]),
    CONSTRAINT [CK_post_images_sort_order] CHECK ([sort_order] >= 0),
    CONSTRAINT [FK_post_images_posts_post_id] FOREIGN KEY ([post_id]) REFERENCES [dbo].[posts] ([id])
);

CREATE TABLE [dbo].[post_likes] (
    [post_id] int NOT NULL,
    [user_id] int NOT NULL,
    [created_at] datetime2 NOT NULL DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_post_likes] PRIMARY KEY ([post_id], [user_id]),
    CONSTRAINT [FK_post_likes_posts_post_id] FOREIGN KEY ([post_id]) REFERENCES [dbo].[posts] ([id]),
    CONSTRAINT [FK_post_likes_users_user_id] FOREIGN KEY ([user_id]) REFERENCES [dbo].[users] ([id])
);

CREATE TABLE [dbo].[post_saves] (
    [post_id] int NOT NULL,
    [user_id] int NOT NULL,
    [created_at] datetime2 NOT NULL DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_post_saves] PRIMARY KEY ([post_id], [user_id]),
    CONSTRAINT [FK_post_saves_posts_post_id] FOREIGN KEY ([post_id]) REFERENCES [dbo].[posts] ([id]),
    CONSTRAINT [FK_post_saves_users_user_id] FOREIGN KEY ([user_id]) REFERENCES [dbo].[users] ([id])
);

CREATE TABLE [dbo].[ai_credit_transactions] (
    [id] int NOT NULL IDENTITY,
    [user_id] int NOT NULL,
    [subscription_id] int NULL,
    [request_id] int NULL,
    [credit_change] int NOT NULL,
    [reason] nvarchar(500) NOT NULL,
    CONSTRAINT [PK_ai_credit_transactions] PRIMARY KEY ([id]),
    CONSTRAINT [CK_ai_credit_transactions_change] CHECK ([credit_change] <> 0),
    CONSTRAINT [FK_ai_credit_transactions_ai_analysis_requests_request_id] FOREIGN KEY ([request_id]) REFERENCES [dbo].[ai_analysis_requests] ([id]),
    CONSTRAINT [FK_ai_credit_transactions_users_user_id] FOREIGN KEY ([user_id]) REFERENCES [dbo].[users] ([id]),
    CONSTRAINT [FK_ai_credit_transactions_vip_subscriptions_subscription_id] FOREIGN KEY ([subscription_id]) REFERENCES [dbo].[vip_subscriptions] ([id])
);

CREATE TABLE [dbo].[saved_outfits] (
    [id] int NOT NULL IDENTITY,
    [user_id] int NOT NULL,
    [run_id] int NULL,
    [items_snapshot_json] nvarchar(max) NOT NULL,
    [created_at] datetime2 NOT NULL DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_saved_outfits] PRIMARY KEY ([id]),
    CONSTRAINT [CK_saved_outfits_items_snapshot_json] CHECK (ISJSON([items_snapshot_json]) = 1),
    CONSTRAINT [FK_saved_outfits_ai_recommendation_runs_run_id] FOREIGN KEY ([run_id]) REFERENCES [dbo].[ai_recommendation_runs] ([id]),
    CONSTRAINT [FK_saved_outfits_users_user_id] FOREIGN KEY ([user_id]) REFERENCES [dbo].[users] ([id])
);

CREATE TABLE [dbo].[ai_recommendation_items] (
    [id] int NOT NULL IDENTITY,
    [run_id] int NOT NULL,
    [product_id] int NULL,
    [external_product_id] int NULL,
    [external_product_code] nvarchar(200) NULL,
    [rank] int NOT NULL,
    [score] decimal(18,8) NOT NULL,
    [reason] nvarchar(2000) NULL,
    CONSTRAINT [PK_ai_recommendation_items] PRIMARY KEY ([id]),
    CONSTRAINT [AK_ai_recommendation_items_id_run_id] UNIQUE ([id], [run_id]),
    CONSTRAINT [CK_ai_recommendation_items_product_target] CHECK (([product_id] IS NOT NULL AND [external_product_id] IS NULL AND [external_product_code] IS NULL) OR ([product_id] IS NULL AND [external_product_id] IS NOT NULL)),
    CONSTRAINT [CK_ai_recommendation_items_rank] CHECK ([rank] > 0),
    CONSTRAINT [FK_ai_recommendation_items_ai_recommendation_runs_run_id] FOREIGN KEY ([run_id]) REFERENCES [dbo].[ai_recommendation_runs] ([id]),
    CONSTRAINT [FK_ai_recommendation_items_external_products_external_product_id] FOREIGN KEY ([external_product_id]) REFERENCES [dbo].[external_products] ([id]),
    CONSTRAINT [FK_ai_recommendation_items_products_product_id] FOREIGN KEY ([product_id]) REFERENCES [dbo].[products] ([id])
);

CREATE TABLE [dbo].[campaign_impressions] (
    [id] int NOT NULL IDENTITY,
    [campaign_id] int NOT NULL,
    [product_id] int NULL,
    [user_id] int NULL,
    [occurred_at] datetime2 NOT NULL DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_campaign_impressions] PRIMARY KEY ([id]),
    CONSTRAINT [FK_campaign_impressions_campaigns_campaign_id] FOREIGN KEY ([campaign_id]) REFERENCES [dbo].[campaigns] ([id]),
    CONSTRAINT [FK_campaign_impressions_products_product_id] FOREIGN KEY ([product_id]) REFERENCES [dbo].[products] ([id]),
    CONSTRAINT [FK_campaign_impressions_users_user_id] FOREIGN KEY ([user_id]) REFERENCES [dbo].[users] ([id])
);

CREATE TABLE [dbo].[campaign_products] (
    [campaign_id] int NOT NULL,
    [product_id] int NOT NULL,
    CONSTRAINT [PK_campaign_products] PRIMARY KEY ([campaign_id], [product_id]),
    CONSTRAINT [FK_campaign_products_campaigns_campaign_id] FOREIGN KEY ([campaign_id]) REFERENCES [dbo].[campaigns] ([id]),
    CONSTRAINT [FK_campaign_products_products_product_id] FOREIGN KEY ([product_id]) REFERENCES [dbo].[products] ([id])
);

CREATE TABLE [dbo].[post_products] (
    [post_id] int NOT NULL,
    [product_id] int NOT NULL,
    CONSTRAINT [PK_post_products] PRIMARY KEY ([post_id], [product_id]),
    CONSTRAINT [FK_post_products_posts_post_id] FOREIGN KEY ([post_id]) REFERENCES [dbo].[posts] ([id]),
    CONSTRAINT [FK_post_products_products_product_id] FOREIGN KEY ([product_id]) REFERENCES [dbo].[products] ([id])
);

CREATE TABLE [dbo].[product_images] (
    [id] int NOT NULL IDENTITY,
    [product_id] int NOT NULL,
    [image_url] nvarchar(2048) NOT NULL,
    [sort_order] int NOT NULL,
    CONSTRAINT [PK_product_images] PRIMARY KEY ([id]),
    CONSTRAINT [CK_product_images_sort_order] CHECK ([sort_order] >= 0),
    CONSTRAINT [FK_product_images_products_product_id] FOREIGN KEY ([product_id]) REFERENCES [dbo].[products] ([id])
);

CREATE TABLE [dbo].[reports] (
    [id] int NOT NULL IDENTITY,
    [reporter_id] int NOT NULL,
    [post_id] int NULL,
    [comment_id] int NULL,
    [reason] nvarchar(2000) NOT NULL,
    [status] nvarchar(32) NOT NULL DEFAULT N'pending',
    CONSTRAINT [PK_reports] PRIMARY KEY ([id]),
    CONSTRAINT [CK_reports_target] CHECK (([post_id] IS NOT NULL AND [comment_id] IS NULL) OR ([post_id] IS NULL AND [comment_id] IS NOT NULL)),
    CONSTRAINT [FK_reports_comments_comment_id] FOREIGN KEY ([comment_id]) REFERENCES [dbo].[comments] ([id]),
    CONSTRAINT [FK_reports_posts_post_id] FOREIGN KEY ([post_id]) REFERENCES [dbo].[posts] ([id]),
    CONSTRAINT [FK_reports_users_reporter_id] FOREIGN KEY ([reporter_id]) REFERENCES [dbo].[users] ([id])
);

CREATE TABLE [dbo].[ai_feedback] (
    [id] int NOT NULL IDENTITY,
    [user_id] int NOT NULL,
    [run_id] int NOT NULL,
    [item_id] int NULL,
    [rating] int NOT NULL,
    [comment] nvarchar(2000) NULL,
    CONSTRAINT [PK_ai_feedback] PRIMARY KEY ([id]),
    CONSTRAINT [CK_ai_feedback_rating] CHECK ([rating] BETWEEN 1 AND 5),
    CONSTRAINT [FK_ai_feedback_ai_recommendation_items_item_id_run_id] FOREIGN KEY ([item_id], [run_id]) REFERENCES [dbo].[ai_recommendation_items] ([id], [run_id]),
    CONSTRAINT [FK_ai_feedback_ai_recommendation_runs_run_id] FOREIGN KEY ([run_id]) REFERENCES [dbo].[ai_recommendation_runs] ([id]),
    CONSTRAINT [FK_ai_feedback_users_user_id] FOREIGN KEY ([user_id]) REFERENCES [dbo].[users] ([id])
);

CREATE TABLE [dbo].[ai_recommendation_events] (
    [id] int NOT NULL IDENTITY,
    [run_id] int NOT NULL,
    [item_id] int NULL,
    [user_id] int NULL,
    [event_type] nvarchar(32) NOT NULL,
    [session_id] nvarchar(100) NULL,
    [metadata_json] nvarchar(max) NOT NULL,
    [occurred_at] datetime2 NOT NULL DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_ai_recommendation_events] PRIMARY KEY ([id]),
    CONSTRAINT [CK_ai_recommendation_events_item] CHECK ([event_type] = 'impression' OR [item_id] IS NOT NULL),
    CONSTRAINT [CK_ai_recommendation_events_metadata_json] CHECK (ISJSON([metadata_json]) = 1),
    CONSTRAINT [CK_ai_recommendation_events_type] CHECK ([event_type] IN ('impression','click','save','dismiss','purchase')),
    CONSTRAINT [FK_ai_recommendation_events_ai_recommendation_items_item_id_run_id] FOREIGN KEY ([item_id], [run_id]) REFERENCES [dbo].[ai_recommendation_items] ([id], [run_id]),
    CONSTRAINT [FK_ai_recommendation_events_ai_recommendation_runs_run_id] FOREIGN KEY ([run_id]) REFERENCES [dbo].[ai_recommendation_runs] ([id]),
    CONSTRAINT [FK_ai_recommendation_events_users_user_id] FOREIGN KEY ([user_id]) REFERENCES [dbo].[users] ([id])
);

CREATE TABLE [dbo].[campaign_clicks] (
    [id] int NOT NULL IDENTITY,
    [campaign_id] int NOT NULL,
    [product_id] int NULL,
    [user_id] int NULL,
    [impression_id] int NULL,
    [occurred_at] datetime2 NOT NULL DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_campaign_clicks] PRIMARY KEY ([id]),
    CONSTRAINT [FK_campaign_clicks_campaign_impressions_impression_id] FOREIGN KEY ([impression_id]) REFERENCES [dbo].[campaign_impressions] ([id]),
    CONSTRAINT [FK_campaign_clicks_campaigns_campaign_id] FOREIGN KEY ([campaign_id]) REFERENCES [dbo].[campaigns] ([id]),
    CONSTRAINT [FK_campaign_clicks_products_product_id] FOREIGN KEY ([product_id]) REFERENCES [dbo].[products] ([id]),
    CONSTRAINT [FK_campaign_clicks_users_user_id] FOREIGN KEY ([user_id]) REFERENCES [dbo].[users] ([id])
);

CREATE TABLE [dbo].[admin_moderation_actions] (
    [id] int NOT NULL IDENTITY,
    [admin_user_id] int NOT NULL,
    [report_id] int NULL,
    [target_user_id] int NULL,
    [merchant_id] int NULL,
    [action] nvarchar(100) NOT NULL,
    [created_at] datetime2 NOT NULL DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_admin_moderation_actions] PRIMARY KEY ([id]),
    CONSTRAINT [FK_admin_moderation_actions_merchants_merchant_id] FOREIGN KEY ([merchant_id]) REFERENCES [dbo].[merchants] ([id]),
    CONSTRAINT [FK_admin_moderation_actions_reports_report_id] FOREIGN KEY ([report_id]) REFERENCES [dbo].[reports] ([id]),
    CONSTRAINT [FK_admin_moderation_actions_users_admin_user_id] FOREIGN KEY ([admin_user_id]) REFERENCES [dbo].[users] ([id]),
    CONSTRAINT [FK_admin_moderation_actions_users_target_user_id] FOREIGN KEY ([target_user_id]) REFERENCES [dbo].[users] ([id])
);

CREATE INDEX [IX_admin_moderation_actions_admin_user_id_created_at] ON [dbo].[admin_moderation_actions] ([admin_user_id], [created_at]);

CREATE INDEX [IX_admin_moderation_actions_merchant_id] ON [dbo].[admin_moderation_actions] ([merchant_id]);

CREATE INDEX [IX_admin_moderation_actions_report_id] ON [dbo].[admin_moderation_actions] ([report_id]);

CREATE INDEX [IX_admin_moderation_actions_target_user_id] ON [dbo].[admin_moderation_actions] ([target_user_id]);

CREATE INDEX [IX_ai_analysis_requests_status] ON [dbo].[ai_analysis_requests] ([status]);

CREATE INDEX [IX_ai_analysis_requests_user_id_created_at] ON [dbo].[ai_analysis_requests] ([user_id], [created_at]);

CREATE INDEX [IX_ai_credit_transactions_request_id] ON [dbo].[ai_credit_transactions] ([request_id]);

CREATE INDEX [IX_ai_credit_transactions_subscription_id] ON [dbo].[ai_credit_transactions] ([subscription_id]);

CREATE INDEX [IX_ai_credit_transactions_user_id_id] ON [dbo].[ai_credit_transactions] ([user_id], [id]);

CREATE INDEX [IX_ai_feedback_item_id_run_id] ON [dbo].[ai_feedback] ([item_id], [run_id]);

CREATE INDEX [IX_ai_feedback_run_id_user_id] ON [dbo].[ai_feedback] ([run_id], [user_id]);

CREATE INDEX [IX_ai_feedback_user_id] ON [dbo].[ai_feedback] ([user_id]);

CREATE INDEX [IX_ai_recommendation_events_item_id_event_type_occurred_at] ON [dbo].[ai_recommendation_events] ([item_id], [event_type], [occurred_at]);

CREATE INDEX [IX_ai_recommendation_events_item_id_run_id] ON [dbo].[ai_recommendation_events] ([item_id], [run_id]);

CREATE INDEX [IX_ai_recommendation_events_run_id_occurred_at] ON [dbo].[ai_recommendation_events] ([run_id], [occurred_at]);

CREATE INDEX [IX_ai_recommendation_events_user_id_occurred_at] ON [dbo].[ai_recommendation_events] ([user_id], [occurred_at]);

CREATE INDEX [IX_ai_recommendation_items_external_product_id] ON [dbo].[ai_recommendation_items] ([external_product_id]);

CREATE INDEX [IX_ai_recommendation_items_product_id] ON [dbo].[ai_recommendation_items] ([product_id]);

CREATE UNIQUE INDEX [IX_ai_recommendation_items_run_id_external_product_id] ON [dbo].[ai_recommendation_items] ([run_id], [external_product_id]) WHERE [external_product_id] IS NOT NULL;

CREATE UNIQUE INDEX [IX_ai_recommendation_items_run_id_product_id] ON [dbo].[ai_recommendation_items] ([run_id], [product_id]) WHERE [product_id] IS NOT NULL;

CREATE UNIQUE INDEX [IX_ai_recommendation_items_run_id_rank] ON [dbo].[ai_recommendation_items] ([run_id], [rank]);

CREATE INDEX [IX_ai_recommendation_runs_request_id_created_at] ON [dbo].[ai_recommendation_runs] ([request_id], [created_at]);

CREATE INDEX [IX_campaign_clicks_campaign_id_occurred_at] ON [dbo].[campaign_clicks] ([campaign_id], [occurred_at]);

CREATE INDEX [IX_campaign_clicks_impression_id] ON [dbo].[campaign_clicks] ([impression_id]);

CREATE INDEX [IX_campaign_clicks_product_id] ON [dbo].[campaign_clicks] ([product_id]);

CREATE INDEX [IX_campaign_clicks_user_id] ON [dbo].[campaign_clicks] ([user_id]);

CREATE INDEX [IX_campaign_impressions_campaign_id_occurred_at] ON [dbo].[campaign_impressions] ([campaign_id], [occurred_at]);

CREATE INDEX [IX_campaign_impressions_product_id] ON [dbo].[campaign_impressions] ([product_id]);

CREATE INDEX [IX_campaign_impressions_user_id] ON [dbo].[campaign_impressions] ([user_id]);

CREATE INDEX [IX_campaign_products_product_id] ON [dbo].[campaign_products] ([product_id]);

CREATE INDEX [IX_campaigns_merchant_id] ON [dbo].[campaigns] ([merchant_id]);

CREATE INDEX [IX_campaigns_status_start_at_end_at] ON [dbo].[campaigns] ([status], [start_at], [end_at]);

CREATE INDEX [IX_comments_parent_id] ON [dbo].[comments] ([parent_id]);

CREATE INDEX [IX_comments_post_id_created_at] ON [dbo].[comments] ([post_id], [created_at]);

CREATE INDEX [IX_comments_user_id] ON [dbo].[comments] ([user_id]);

CREATE INDEX [IX_external_products_category_id] ON [dbo].[external_products] ([category_id]);

CREATE INDEX [IX_external_products_gender_garment_type] ON [dbo].[external_products] ([gender], [garment_type]);

CREATE UNIQUE INDEX [IX_external_products_source_source_product_code] ON [dbo].[external_products] ([source], [source_product_code]);

CREATE INDEX [IX_external_products_status_is_available_category_id_price] ON [dbo].[external_products] ([status], [is_available], [category_id], [price]);

CREATE INDEX [IX_external_products_style_id] ON [dbo].[external_products] ([style_id]);

CREATE INDEX [IX_fashion_profile_styles_style_id] ON [dbo].[fashion_profile_styles] ([style_id]);

CREATE UNIQUE INDEX [IX_fashion_profiles_user_id] ON [dbo].[fashion_profiles] ([user_id]);

CREATE INDEX [IX_follows_following_id] ON [dbo].[follows] ([following_id]);

CREATE UNIQUE INDEX [IX_hashtags_name] ON [dbo].[hashtags] ([name]);

CREATE INDEX [IX_merchants_owner_user_id] ON [dbo].[merchants] ([owner_user_id]);

CREATE INDEX [IX_merchants_status] ON [dbo].[merchants] ([status]);

CREATE UNIQUE INDEX [IX_password_reset_tokens_token_hash] ON [dbo].[password_reset_tokens] ([token_hash]);

CREATE INDEX [IX_password_reset_tokens_user_id_expires_at] ON [dbo].[password_reset_tokens] ([user_id], [expires_at]);

CREATE INDEX [IX_post_hashtags_hashtag_id] ON [dbo].[post_hashtags] ([hashtag_id]);

CREATE UNIQUE INDEX [IX_post_images_post_id_sort_order] ON [dbo].[post_images] ([post_id], [sort_order]);

CREATE INDEX [IX_post_likes_user_id] ON [dbo].[post_likes] ([user_id]);

CREATE INDEX [IX_post_products_product_id] ON [dbo].[post_products] ([product_id]);

CREATE INDEX [IX_post_saves_user_id_created_at] ON [dbo].[post_saves] ([user_id], [created_at]);

CREATE INDEX [IX_posts_status_visibility_created_at] ON [dbo].[posts] ([status], [visibility], [created_at]);

CREATE INDEX [IX_posts_user_id_created_at] ON [dbo].[posts] ([user_id], [created_at]);

CREATE UNIQUE INDEX [IX_product_categories_name] ON [dbo].[product_categories] ([name]);

CREATE INDEX [IX_product_categories_parent_id] ON [dbo].[product_categories] ([parent_id]);

CREATE UNIQUE INDEX [IX_product_images_product_id_sort_order] ON [dbo].[product_images] ([product_id], [sort_order]);

CREATE INDEX [IX_products_brand] ON [dbo].[products] ([brand]);

CREATE INDEX [IX_products_category_id] ON [dbo].[products] ([category_id]);

CREATE INDEX [IX_products_gender_garment_type] ON [dbo].[products] ([gender], [garment_type]);

CREATE INDEX [IX_products_merchant_id] ON [dbo].[products] ([merchant_id]);

CREATE INDEX [IX_products_status_is_available_category_id_price] ON [dbo].[products] ([status], [is_available], [category_id], [price]);

CREATE INDEX [IX_products_style_id] ON [dbo].[products] ([style_id]);

CREATE INDEX [IX_reports_comment_id] ON [dbo].[reports] ([comment_id]);

CREATE INDEX [IX_reports_post_id] ON [dbo].[reports] ([post_id]);

CREATE INDEX [IX_reports_reporter_id] ON [dbo].[reports] ([reporter_id]);

CREATE INDEX [IX_reports_status] ON [dbo].[reports] ([status]);

CREATE UNIQUE INDEX [IX_roles_code] ON [dbo].[roles] ([code]);

CREATE INDEX [IX_saved_outfits_run_id] ON [dbo].[saved_outfits] ([run_id]);

CREATE INDEX [IX_saved_outfits_user_id_created_at] ON [dbo].[saved_outfits] ([user_id], [created_at]);

CREATE UNIQUE INDEX [IX_styles_name] ON [dbo].[styles] ([name]);

CREATE UNIQUE INDEX [IX_user_profiles_user_id] ON [dbo].[user_profiles] ([user_id]);

CREATE INDEX [IX_user_roles_role_id] ON [dbo].[user_roles] ([role_id]);

CREATE UNIQUE INDEX [IX_users_email] ON [dbo].[users] ([email]);

CREATE INDEX [IX_vip_subscriptions_plan_id] ON [dbo].[vip_subscriptions] ([plan_id]);

CREATE INDEX [IX_vip_subscriptions_user_id_status_ends_at] ON [dbo].[vip_subscriptions] ([user_id], [status], [ends_at]);

INSERT INTO [__EFMigrationsHistory] ([MigrationId], [ProductVersion])
VALUES (N'20261031150350_InitialFashionAi37Tables', N'10.0.12');

COMMIT;
GO

