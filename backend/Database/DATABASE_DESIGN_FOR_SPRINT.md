# 3. Database Design for Sprint

> **Schema baseline:** This document describes the current EF Core model and migration snapshot in `backend/FashionAI.Infrastructure/Migrations/AppDbContextModelSnapshot.cs`. It includes all **44 application tables** and their 290 mapped columns. Table/column names, SQL Server types and constraints are taken from the source model; short descriptions explain each field’s role.
>
> **Verification note:** A live SQL Server connection was not available during preparation. The table inventory below is the checked-in model/migration schema, not a fresh query of a running database. `__EFMigrationsHistory` is an EF Core technical table and is excluded from the 44 application tables.

## Table inventory

| Domain | Tables |
|---|---:|
| Identity & account management | 8 |
| Fashion profiles & master data | 6 |
| Community | 11 |
| Merchants, catalog & advertising | 9 |
| VIP & AI recommendations | 9 |
| Administration | 1 |
| **Total application tables** | **44** |

## Table definitions by domain

### Identity & account management

#### 3.1 Table `users`

**Purpose:** Core user accounts, authentication identifiers and account state.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `created_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was created. |
| 3 | `email` | `nvarchar(254)` | Unique index; NOT NULL | User email address; unique where constrained. |
| 4 | `is_email_verified` | `bit` | NOT NULL; Default false | Whether the user email address has been verified. |
| 5 | `last_password_changed_at` | `datetime2` | NULL | Time of the latest password change. |
| 6 | `password_hash` | `nvarchar(512)` | NOT NULL | Password hash; plaintext passwords are not stored. |
| 7 | `public_id` | `uniqueidentifier` | Unique index; NOT NULL; Default NEWID() | Public id for the users record. |
| 8 | `status` | `nvarchar(32)` | NOT NULL; Default active | Current lifecycle or moderation status. |
| 9 | `username` | `nvarchar(50)` | Unique index; NOT NULL | User-chosen account handle. |

**Additional constraints:** Unique index on `email`; Unique index on `public_id`; Unique index on `username`.

#### 3.2 Table `roles`

**Purpose:** Catalog of supported application roles.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `code` | `nvarchar(50)` | Unique index; NOT NULL | Stable machine-readable code. |
| 3 | `name` | `nvarchar(100)` | NOT NULL | Display name. |

**Additional constraints:** Unique index on `code`.

#### 3.3 Table `user_roles`

**Purpose:** Many-to-many assignment of roles to users.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `user_id` | `int` | PK; FK → `users.id`; NOT NULL | Foreign key to `users.id`. |
| 2 | `role_id` | `int` | PK; FK → `roles.id`; NOT NULL | Foreign key to `roles.id`. |

#### 3.4 Table `password_reset_tokens`

**Purpose:** Hashed password reset tokens and their validity/usage state.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `expires_at` | `datetime2` | NOT NULL | UTC expiration time. |
| 3 | `token_hash` | `nvarchar(128)` | Unique index; NOT NULL | Token hash for the password reset tokens record. |
| 4 | `used_at` | `datetime2` | NULL | Optional UTC time when the token was used. |
| 5 | `user_id` | `int` | FK → `users.id`; NOT NULL | Foreign key to `users.id`. |

**Additional constraints:** Unique index on `token_hash`.

#### 3.5 Table `user_profiles`

**Purpose:** Public profile, contact preferences and user-facing profile settings.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `avatar_url` | `nvarchar(2048)` | NULL | URL of the profile avatar. |
| 3 | `bio` | `nvarchar(2000)` | NULL | Bio for the user profiles record. |
| 4 | `display_name` | `nvarchar(150)` | NOT NULL | Human-readable display name. |
| 5 | `is_profile_public` | `bit` | NOT NULL; Default true | Whether the user profile is public. |
| 6 | `receive_weekly_style_emails` | `bit` | NOT NULL; Default false | Whether weekly style emails are enabled. |
| 7 | `user_id` | `int` | FK → `users.id`; Unique index; NOT NULL | Foreign key to `users.id`. |

**Additional constraints:** Unique index on `user_id`.

#### 3.6 Table `user_sessions`

**Purpose:** Login sessions with device, network and expiration metadata.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `session_id` | `uniqueidentifier` | PK; NOT NULL | Session identifier or event-session token. |
| 2 | `browser` | `nvarchar(120)` | NOT NULL | Browser label captured for the session. |
| 3 | `created_at` | `datetime2` | NOT NULL | UTC timestamp when the record was created. |
| 4 | `device_name` | `nvarchar(120)` | NOT NULL | Device label captured for the session. |
| 5 | `expires_at` | `datetime2` | NOT NULL | UTC expiration time. |
| 6 | `ip_address` | `nvarchar(45)` | NOT NULL | Client IP address captured for the session. |
| 7 | `last_active_at` | `datetime2` | NOT NULL | UTC timestamp of the latest session activity. |
| 8 | `location` | `nvarchar(160)` | NOT NULL | User/session location or storefront location. |
| 9 | `operating_system` | `nvarchar(120)` | NOT NULL | Operating system label captured for the session. |
| 10 | `revoked_at` | `datetime2` | NULL | Optional UTC time when the session was revoked. |
| 11 | `user_id` | `int` | FK → `users.id`; NOT NULL | Foreign key to `users.id`. |

#### 3.7 Table `data_export_requests`

**Purpose:** Requests for a user data export and the resulting download location.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `request_id` | `uniqueidentifier` | PK; NOT NULL | Unique identifier for the data-export request. |
| 2 | `download_url` | `nvarchar(2048)` | NULL | Optional URL for the generated data export. |
| 3 | `requested_at` | `datetime2` | NOT NULL | UTC timestamp when the request was submitted. |
| 4 | `status` | `nvarchar(32)` | NOT NULL; Default requested | Current lifecycle or moderation status. |
| 5 | `user_id` | `int` | FK → `users.id`; NOT NULL | Foreign key to `users.id`. |

#### 3.8 Table `account_deletion_requests`

**Purpose:** Requests and schedule for user account deletion.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `request_id` | `uniqueidentifier` | PK; NOT NULL | Unique identifier for the account-deletion request. |
| 2 | `requested_at` | `datetime2` | NOT NULL | UTC timestamp when the request was submitted. |
| 3 | `scheduled_deletion_at` | `datetime2` | NULL | Optional scheduled account deletion time. |
| 4 | `status` | `nvarchar(32)` | NOT NULL; Default requested | Current lifecycle or moderation status. |
| 5 | `user_id` | `int` | FK → `users.id`; NOT NULL | Foreign key to `users.id`. |

### Fashion profiles & master data

#### 3.9 Table `fashion_profiles`

**Purpose:** Personal fashion preferences, body measurements, budget and occasions.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `body_shape` | `nvarchar(50)` | NULL | Body-shape category. |
| 3 | `budget_max` | `decimal(18,2)` | NOT NULL | Maximum preferred product budget. |
| 4 | `budget_min` | `decimal(18,2)` | NOT NULL | Minimum preferred product budget. |
| 5 | `height` | `decimal(5,2)` | NOT NULL; Default 0m | User height in centimeters. |
| 6 | `last_updated_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the fashion profile was last updated. |
| 7 | `occasion` | `nvarchar(120)` | NULL | Preferred occasion(s) for fashion recommendations. |
| 8 | `user_id` | `int` | FK → `users.id`; Unique index; NOT NULL | Foreign key to `users.id`. |
| 9 | `weight` | `decimal(5,2)` | NOT NULL; Default 0m | User weight in kilograms. |

**Additional constraints:** Unique index on `user_id`; CHECK `CK_fashion_profiles_budget`: `[budget_min] >= 0 AND [budget_max] >= [budget_min]`; CHECK `CK_fashion_profiles_measurements`: `([height] = 0 OR [height] BETWEEN 50 AND 250) AND ([weight] = 0 OR [weight] BETWEEN 10 AND 500)`.

#### 3.10 Table `fashion_profile_styles`

**Purpose:** Style preferences linked to a fashion profile.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `fashion_profile_id` | `int` | PK; FK → `fashion_profiles.id`; NOT NULL | Foreign key to `fashion_profiles.id`. |
| 2 | `style_id` | `int` | PK; FK → `styles.id`; NOT NULL | Foreign key to `styles.id`. |

#### 3.11 Table `styles`

**Purpose:** Style tag catalog used by profiles, products and campaigns.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `code` | `nvarchar(100)` | Unique index; NOT NULL | Stable machine-readable code. |
| 3 | `created_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was created. |
| 4 | `description` | `nvarchar(2000)` | NULL | Optional explanatory description. |
| 5 | `display_order` | `int` | NOT NULL; Default 0 | Sort order used in catalog displays. |
| 6 | `is_active` | `bit` | NOT NULL; Default true | Whether the catalog entry is active. |
| 7 | `name` | `nvarchar(100)` | Unique index; NOT NULL | Display name of the style tag. |
| 8 | `updated_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was last updated. |

**Additional constraints:** Unique index on `code`; Unique index on `name`.

#### 3.12 Table `occasions`

**Purpose:** Occasion catalog for fashion discovery and recommendation.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `code` | `nvarchar(24)` | Unique index; NOT NULL | Stable machine-readable code. |
| 3 | `created_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was created. |
| 4 | `description` | `nvarchar(2000)` | NULL | Optional explanatory description. |
| 5 | `display_name` | `nvarchar(150)` | NOT NULL | Localized display name of the occasion. |
| 6 | `display_order` | `int` | NOT NULL; Default 0 | Sort order used in catalog displays. |
| 7 | `is_active` | `bit` | NOT NULL; Default true | Whether the catalog entry is active. |
| 8 | `updated_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was last updated. |

**Additional constraints:** Unique index on `code`.

#### 3.13 Table `product_categories`

**Purpose:** Hierarchical product category catalog.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `code` | `nvarchar(100)` | Unique index; NOT NULL | Stable machine-readable code. |
| 3 | `created_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was created. |
| 4 | `description` | `nvarchar(2000)` | NULL | Optional explanatory description. |
| 5 | `display_order` | `int` | NOT NULL; Default 0 | Sort order used in catalog displays. |
| 6 | `is_active` | `bit` | NOT NULL; Default true | Whether the catalog entry is active. |
| 7 | `name` | `nvarchar(150)` | Unique index; NOT NULL | Display name. |
| 8 | `parent_id` | `int` | FK → `product_categories.id`; NULL | Foreign key to `product_categories.id`. |
| 9 | `updated_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was last updated. |

**Additional constraints:** Unique index on `code`; Unique index on `name`; CHECK `CK_product_categories_not_self`: `[parent_id] IS NULL OR [parent_id] <> [id]`.

#### 3.14 Table `hashtags`

**Purpose:** Unique hashtag catalog.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `name` | `nvarchar(100)` | Unique index; NOT NULL | Display name. |

**Additional constraints:** Unique index on `name`.

### Community

#### 3.15 Table `posts`

**Purpose:** Community posts, author, visibility and publication state.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `caption` | `nvarchar(max)` | NOT NULL | Text caption accompanying the community post. |
| 3 | `created_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was created. |
| 4 | `status` | `nvarchar(32)` | NOT NULL; Default active | Publication/moderation state of the post. |
| 5 | `user_id` | `int` | FK → `users.id`; NOT NULL | Foreign key to `users.id`. |
| 6 | `visibility` | `nvarchar(32)` | NOT NULL; Default public | Audience visibility for the post. |

#### 3.16 Table `post_images`

**Purpose:** Images belonging to community posts.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `image_url` | `nvarchar(max)` | NOT NULL | URL of the image asset. |
| 3 | `post_id` | `int` | FK → `posts.id`; Part of composite unique index; NOT NULL | Foreign key to `posts.id`. |
| 4 | `sort_order` | `int` | Part of composite unique index; NOT NULL | Ordering position among associated images. |

**Additional constraints:** Unique index on `post_id`, `sort_order`; CHECK `CK_post_images_sort_order`: `[sort_order] >= 0`.

#### 3.17 Table `post_products`

**Purpose:** Products attached to community posts.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `post_id` | `int` | PK; FK → `posts.id`; NOT NULL | Foreign key to `posts.id`. |
| 2 | `product_id` | `int` | PK; FK → `products.id`; NOT NULL | Foreign key to `products.id`. |

#### 3.18 Table `post_product_tags`

**Purpose:** Clickable product tag positions on a post image.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `position_x` | `decimal(9,8)` | NOT NULL | Horizontal product-tag position normalized to the image width (0–1). |
| 3 | `position_y` | `decimal(9,8)` | NOT NULL | Vertical product-tag position normalized to the image height (0–1). |
| 4 | `post_id` | `int` | NOT NULL | Community post associated with this record. |
| 5 | `post_image_id` | `int` | NOT NULL | Post image on which the product tag is positioned. |
| 6 | `product_id` | `int` | NOT NULL | Internal catalog product associated with this record. |

**Additional constraints:** CHECK `CK_post_product_tags_position_x`: `[position_x] >= 0 AND [position_x] <= 1`; CHECK `CK_post_product_tags_position_y`: `[position_y] >= 0 AND [position_y] <= 1`.

#### 3.19 Table `post_likes`

**Purpose:** Post likes by users.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `post_id` | `int` | PK; FK → `posts.id`; NOT NULL | Foreign key to `posts.id`. |
| 2 | `user_id` | `int` | PK; FK → `users.id`; NOT NULL | Foreign key to `users.id`. |
| 3 | `created_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was created. |

#### 3.20 Table `post_saves`

**Purpose:** Posts saved by users.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `post_id` | `int` | PK; FK → `posts.id`; NOT NULL | Foreign key to `posts.id`. |
| 2 | `user_id` | `int` | PK; FK → `users.id`; NOT NULL | Foreign key to `users.id`. |
| 3 | `created_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was created. |

#### 3.21 Table `comments`

**Purpose:** Comments and threaded replies on posts.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `content` | `nvarchar(4000)` | NOT NULL | Comment or message content. |
| 3 | `created_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was created. |
| 4 | `is_deleted` | `bit` | NOT NULL; Default false | Whether the comment is soft-deleted. |
| 5 | `parent_id` | `int` | FK → `comments.id`; NULL | Foreign key to `comments.id`. |
| 6 | `post_id` | `int` | FK → `posts.id`; NOT NULL | Foreign key to `posts.id`. |
| 7 | `user_id` | `int` | FK → `users.id`; NOT NULL | Foreign key to `users.id`. |

**Additional constraints:** CHECK `CK_comments_not_self`: `[parent_id] IS NULL OR [parent_id] <> [id]`.

#### 3.22 Table `CommentLikes`

**Purpose:** Comment likes by users.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `comment_id` | `int` | PK; FK → `comments.id`; NOT NULL | Foreign key to `comments.id`. |
| 2 | `user_id` | `int` | PK; FK → `users.id`; NOT NULL | Foreign key to `users.id`. |
| 3 | `created_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was created. |

#### 3.23 Table `post_hashtags`

**Purpose:** Hashtags attached to posts.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `post_id` | `int` | PK; FK → `posts.id`; NOT NULL | Foreign key to `posts.id`. |
| 2 | `hashtag_id` | `int` | PK; FK → `hashtags.id`; NOT NULL | Foreign key to `hashtags.id`. |

#### 3.24 Table `reports`

**Purpose:** User reports on posts or comments and their moderation state.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `comment_id` | `int` | FK → `comments.id`; NULL | Foreign key to `comments.id`. |
| 3 | `post_id` | `int` | FK → `posts.id`; NULL | Foreign key to `posts.id`. |
| 4 | `reason` | `nvarchar(2000)` | NOT NULL | Human-readable reason or rationale. |
| 5 | `reporter_id` | `int` | FK → `users.id`; NOT NULL | Foreign key to `users.id`. |
| 6 | `status` | `nvarchar(32)` | NOT NULL; Default pending | Moderation workflow state of the report. |

**Additional constraints:** CHECK `CK_reports_target`: `([post_id] IS NOT NULL AND [comment_id] IS NULL) OR ([post_id] IS NULL AND [comment_id] IS NOT NULL)`.

#### 3.25 Table `follows`

**Purpose:** Directed follower-to-followed user relationships.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `follower_id` | `int` | PK; FK → `users.id`; NOT NULL | Foreign key to `users.id`. |
| 2 | `following_id` | `int` | PK; FK → `users.id`; NOT NULL | Foreign key to `users.id`. |
| 3 | `created_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was created. |

**Additional constraints:** CHECK `CK_follows_not_self`: `[follower_id] <> [following_id]`.

### Merchants, catalog & advertising

#### 3.26 Table `merchants`

**Purpose:** Merchant storefront profile and owner account.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `description` | `nvarchar(4000)` | NULL | Optional explanatory description. |
| 3 | `owner_user_id` | `int` | FK → `users.id`; NOT NULL | Foreign key to `users.id`. |
| 4 | `shop_name` | `nvarchar(200)` | NOT NULL | Merchant storefront name. |
| 5 | `status` | `nvarchar(32)` | NOT NULL; Default pending | Merchant verification/account state. |

#### 3.27 Table `products`

**Purpose:** Merchant-owned products with catalog, marketplace and AI matching attributes.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `brand` | `nvarchar(150)` | NULL | Product brand. |
| 3 | `category_id` | `int` | FK → `product_categories.id`; NOT NULL | Foreign key to `product_categories.id`. |
| 4 | `color` | `nvarchar(80)` | NULL | Product color. |
| 5 | `created_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was created. |
| 6 | `currency` | `nvarchar(3)` | NOT NULL; Default VND | ISO-style currency code for the monetary value. |
| 7 | `description` | `nvarchar(4000)` | NULL | Optional explanatory description. |
| 8 | `embedding_json` | `nvarchar(max)` | NULL | Product vector embedding stored as JSON. |
| 9 | `embedding_model` | `nvarchar(150)` | NULL | Name/version of the model that generated the embedding. |
| 10 | `external_url` | `nvarchar(2048)` | NOT NULL | External product/store URL. |
| 11 | `fit` | `nvarchar(80)` | NULL | Garment fit. |
| 12 | `garment_type` | `nvarchar(80)` | NULL | Garment category used by AI matching. |
| 13 | `gender` | `nvarchar(32)` | NULL | Target or profile gender category. |
| 14 | `is_available` | `bit` | NOT NULL; Default true | Whether the product is currently available. |
| 15 | `material` | `nvarchar(200)` | NULL | Product material. |
| 16 | `merchant_id` | `int` | FK → `merchants.id`; NOT NULL | Foreign key to `merchants.id`. |
| 17 | `name` | `nvarchar(200)` | NOT NULL | Display name. |
| 18 | `occasions_json` | `nvarchar(max)` | NOT NULL | JSON list of suitable occasions. |
| 19 | `pattern` | `nvarchar(80)` | NULL | Product pattern. |
| 20 | `price` | `decimal(18,2)` | NOT NULL | Product or plan price, in the configured currency. |
| 21 | `seasons_json` | `nvarchar(max)` | NOT NULL | JSON list of seasons. |
| 22 | `sizes_json` | `nvarchar(max)` | NOT NULL | JSON list of available sizes. |
| 23 | `status` | `nvarchar(32)` | NOT NULL; Default active | Catalog moderation or publication state. |
  | 24 | `style_id` | `int` | FK → `styles.id`; NULL | Foreign key to `styles.id`. |
| 25 | `style_tags_json` | `nvarchar(max)` | NOT NULL | JSON list of style tags. |
| 26 | `suitable_body_shapes_json` | `nvarchar(max)` | NOT NULL | JSON list of compatible body shapes. |
| 27 | `tags_json` | `nvarchar(max)` | NOT NULL | JSON list of product tags. |
  | 28 | `updated_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was last updated. |

**Additional constraints:** CHECK `CK_products_embedding_json`: `[embedding_json] IS NULL OR ISJSON([embedding_json]) = 1`; CHECK `CK_products_occasions_json`: `ISJSON([occasions_json]) = 1`; CHECK `CK_products_price`: `[price] >= 0`; CHECK `CK_products_seasons_json`: `ISJSON([seasons_json]) = 1`; CHECK `CK_products_sizes_json`: `ISJSON([sizes_json]) = 1`; CHECK `CK_products_style_tags_json`: `ISJSON([style_tags_json]) = 1`; CHECK `CK_products_suitable_body_shapes_json`: `ISJSON([suitable_body_shapes_json]) = 1`; CHECK `CK_products_tags_json`: `ISJSON([tags_json]) = 1`.

#### 3.28 Table `product_images`

**Purpose:** Images belonging to merchant products.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `image_url` | `nvarchar(2048)` | NOT NULL | URL of the image asset. |
| 3 | `product_id` | `int` | FK → `products.id`; Part of composite unique index; NOT NULL | Foreign key to `products.id`. |
| 4 | `sort_order` | `int` | Part of composite unique index; NOT NULL | Ordering position among associated images. |

**Additional constraints:** Unique index on `product_id`, `sort_order`; CHECK `CK_product_images_sort_order`: `[sort_order] >= 0`.

#### 3.29 Table `external_products`

**Purpose:** External marketplace catalog items and AI attributes.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `brand` | `nvarchar(150)` | NULL | Product brand. |
| 3 | `category_id` | `int` | FK → `product_categories.id`; NULL | Foreign key to `product_categories.id`. |
| 4 | `color` | `nvarchar(80)` | NULL | Product color. |
  | 5 | `created_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was created. |
| 6 | `currency` | `nvarchar(3)` | NOT NULL; Default VND | ISO-style currency code for the monetary value. |
| 7 | `description` | `nvarchar(4000)` | NULL | Optional explanatory description. |
| 8 | `embedding_json` | `nvarchar(max)` | NULL | Product vector embedding stored as JSON. |
| 9 | `embedding_model` | `nvarchar(150)` | NULL | Name/version of the model that generated the embedding. |
| 10 | `fit` | `nvarchar(80)` | NULL | Garment fit. |
| 11 | `garment_type` | `nvarchar(80)` | NULL | Garment category used by AI matching. |
| 12 | `gender` | `nvarchar(32)` | NULL | Target or profile gender category. |
| 13 | `image_url` | `nvarchar(2048)` | NULL | URL of the image asset. |
| 14 | `is_available` | `bit` | NOT NULL; Default true | Whether the product is currently available. |
| 15 | `last_synced_at` | `datetime2` | NULL | Last synced at for the external products record. |
| 16 | `material` | `nvarchar(200)` | NULL | Product material. |
| 17 | `name` | `nvarchar(200)` | NOT NULL | Display name. |
  | 18 | `occasions_json` | `nvarchar(max)` | NOT NULL | JSON list of suitable occasions. |
| 19 | `pattern` | `nvarchar(80)` | NULL | Product pattern. |
| 20 | `price` | `decimal(18,2)` | NOT NULL | Product or plan price, in the configured currency. |
| 21 | `product_url` | `nvarchar(2048)` | NOT NULL | Product URL at the external marketplace. |
| 22 | `seasons_json` | `nvarchar(max)` | NOT NULL | JSON list of seasons. |
| 23 | `sizes_json` | `nvarchar(max)` | NOT NULL | JSON list of available sizes. |
| 24 | `source` | `nvarchar(64)` | Part of composite unique index; NOT NULL | Origin marketplace or data source. |
  | 25 | `source_product_code` | `nvarchar(200)` | Part of composite unique index; NOT NULL | Product identifier within its source marketplace. |
| 26 | `status` | `nvarchar(32)` | NOT NULL; Default active | Current lifecycle or moderation status. |
| 27 | `style_id` | `int` | FK → `styles.id`; NULL | Foreign key to `styles.id`. |
| 28 | `style_tags_json` | `nvarchar(max)` | NOT NULL | JSON list of style tags. |
| 29 | `suitable_body_shapes_json` | `nvarchar(max)` | NOT NULL | JSON list of compatible body shapes. |
| 30 | `tags_json` | `nvarchar(max)` | NOT NULL | JSON list of product tags. |
| 31 | `updated_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was last updated. |

**Additional constraints:** Unique index on `source`, `source_product_code`; CHECK `CK_external_products_embedding_json`: `[embedding_json] IS NULL OR ISJSON([embedding_json]) = 1`; CHECK `CK_external_products_occasions_json`: `ISJSON([occasions_json]) = 1`; CHECK `CK_external_products_price`: `[price] >= 0`; CHECK `CK_external_products_seasons_json`: `ISJSON([seasons_json]) = 1`; CHECK `CK_external_products_sizes_json`: `ISJSON([sizes_json]) = 1`; CHECK `CK_external_products_style_tags_json`: `ISJSON([style_tags_json]) = 1`; CHECK `CK_external_products_suitable_body_shapes_json`: `ISJSON([suitable_body_shapes_json]) = 1`; CHECK `CK_external_products_tags_json`: `ISJSON([tags_json]) = 1`.

#### 3.30 Table `campaigns`

**Purpose:** Native ad campaign configuration, schedule, status and maximum budget.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `caption` | `nvarchar(4000)` | NOT NULL | Post or sponsored content caption. |
| 3 | `created_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was created. |
  | 4 | `end_at` | `datetime2` | NOT NULL | Campaign end time. |
| 5 | `image_url` | `nvarchar(2048)` | NOT NULL | URL of the image asset. |
| 6 | `max_budget` | `decimal(18,2)` | NOT NULL | Campaign spending ceiling in VND; not actual spend. |
| 7 | `merchant_id` | `int` | FK → `merchants.id`; NOT NULL | Foreign key to `merchants.id`. |
| 8 | `name` | `nvarchar(200)` | NOT NULL | Merchant-managed campaign name. |
| 9 | `placement_location` | `nvarchar(100)` | NOT NULL | Placement location for the campaigns record. |
| 10 | `start_at` | `datetime2` | NOT NULL | Campaign start time. |
| 11 | `status` | `nvarchar(32)` | NOT NULL; Default draft | Campaign lifecycle state, such as draft or pending review. |

**Additional constraints:** CHECK `CK_campaigns_budget`: `[max_budget] > 0`; CHECK `CK_campaigns_dates`: `[end_at] > [start_at]`.

#### 3.31 Table `campaign_products`

**Purpose:** Products promoted by campaigns.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `campaign_id` | `int` | PK; FK → `campaigns.id`; NOT NULL | Foreign key to `campaigns.id`. |
| 2 | `product_id` | `int` | PK; FK → `products.id`; NOT NULL | Foreign key to `products.id`. |

#### 3.32 Table `campaign_style_tags`

**Purpose:** Style tags attached to campaigns.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `campaign_id` | `int` | PK; FK → `campaigns.id`; NOT NULL | Foreign key to `campaigns.id`. |
| 2 | `style_id` | `int` | PK; FK → `styles.id`; NOT NULL | Foreign key to `styles.id`. |

#### 3.33 Table `campaign_impressions`

**Purpose:** Recorded sponsored campaign impressions.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `campaign_id` | `int` | FK → `campaigns.id`; NOT NULL | Foreign key to `campaigns.id`. |
  | 3 | `occurred_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC time when the event occurred. |
| 4 | `product_id` | `int` | FK → `products.id`; NULL | Foreign key to `products.id`. |
| 5 | `user_id` | `int` | FK → `users.id`; NULL | Foreign key to `users.id`. |

#### 3.34 Table `campaign_clicks`

**Purpose:** Recorded sponsored and outbound campaign clicks.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `campaign_id` | `int` | FK → `campaigns.id`; NOT NULL | Foreign key to `campaigns.id`. |
| 3 | `impression_id` | `int` | FK → `campaign_impressions.id`; NULL | Foreign key to `campaign_impressions.id`. |
| 4 | `occurred_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC time when the event occurred. |
| 5 | `product_id` | `int` | FK → `products.id`; NULL | Foreign key to `products.id`. |
| 6 | `user_id` | `int` | FK → `users.id`; NULL | Foreign key to `users.id`. |

### VIP & AI recommendations

#### 3.35 Table `vip_plans`

**Purpose:** VIP plan definitions, credit allowance, duration and demo price.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `credits_per_period` | `int` | NOT NULL | AI credits provided per plan period. |
| 3 | `demo_price` | `decimal(18,2)` | NOT NULL | Demonstration price for the VIP plan; not a confirmed payment. |
| 4 | `duration_days` | `int` | NOT NULL | Plan duration in days. |
| 5 | `name` | `nvarchar(100)` | NOT NULL | Display name. |

**Additional constraints:** CHECK `CK_vip_plans_values`: `[credits_per_period] >= 0 AND [duration_days] > 0 AND [demo_price] >= 0`.

#### 3.36 Table `vip_subscriptions`

**Purpose:** Users’ VIP plan subscriptions and effective dates.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `ends_at` | `datetime2` | NOT NULL | UTC end time of the subscription. |
| 3 | `plan_id` | `int` | FK → `vip_plans.id`; NOT NULL | Foreign key to `vip_plans.id`. |
| 4 | `starts_at` | `datetime2` | NOT NULL | UTC start time of the subscription. |
| 5 | `status` | `nvarchar(32)` | NOT NULL; Default active | Subscription lifecycle state. |
| 6 | `user_id` | `int` | FK → `users.id`; NOT NULL | Foreign key to `users.id`. |

**Additional constraints:** CHECK `CK_vip_subscriptions_dates`: `[ends_at] > [starts_at]`.

#### 3.37 Table `ai_credit_transactions`

**Purpose:** Ledger of AI credit changes associated with users, subscriptions or requests.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `credit_change` | `int` | NOT NULL | Signed number of AI credits added or removed. |
| 3 | `reason` | `nvarchar(500)` | NOT NULL | Human-readable reason or rationale. |
| 4 | `request_id` | `int` | FK → `ai_analysis_requests.id`; NULL | Foreign key to `ai_analysis_requests.id`. |
| 5 | `subscription_id` | `int` | FK → `vip_subscriptions.id`; NULL | Foreign key to `vip_subscriptions.id`. |
| 6 | `user_id` | `int` | FK → `users.id`; NOT NULL | Foreign key to `users.id`. |

**Additional constraints:** CHECK `CK_ai_credit_transactions_change`: `[credit_change] <> 0`.

#### 3.38 Table `ai_analysis_requests`

**Purpose:** User-submitted image/style analysis requests.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `created_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was created. |
| 3 | `image_path` | `nvarchar(2048)` | NOT NULL | Storage path for the submitted image. |
| 4 | `status` | `nvarchar(32)` | NOT NULL; Default pending | Processing state of the AI request. |
| 5 | `user_id` | `int` | FK → `users.id`; NOT NULL | Foreign key to `users.id`. |

#### 3.39 Table `ai_recommendation_runs`

**Purpose:** AI recommendation runs and input preferences/model version.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `created_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was created. |
| 3 | `model_version` | `nvarchar(150)` | NOT NULL | AI model version used for the recommendation. |
| 4 | `preferences_json` | `nvarchar(max)` | NOT NULL | JSON preferences used for the recommendation run. |
| 5 | `request_id` | `int` | FK → `ai_analysis_requests.id`; NOT NULL | Foreign key to `ai_analysis_requests.id`. |

**Additional constraints:** CHECK `CK_ai_recommendation_runs_preferences_json`: `ISJSON([preferences_json]) = 1`.

#### 3.40 Table `ai_recommendation_items`

**Purpose:** Ranked recommended internal, external or snapshot products.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `external_product_code` | `nvarchar(200)` | NULL | Snapshot marketplace product code. |
| 3 | `external_product_id` | `int` | FK → `external_products.id`; Part of composite unique index; NULL | Foreign key to `external_products.id`. |
| 4 | `product_id` | `int` | FK → `products.id`; Part of composite unique index; NULL | Foreign key to `products.id`. |
| 5 | `product_snapshot_json` | `nvarchar(max)` | NULL | JSON snapshot of a product when no live product FK is available. |
| 6 | `rank` | `int` | Part of composite unique index; NOT NULL | Position in the ordered recommendation results. |
| 7 | `reason` | `nvarchar(2000)` | NULL | Human-readable reason or rationale. |
| 8 | `run_id` | `int` | FK → `ai_recommendation_runs.id`; Part of composite unique index; NOT NULL | Foreign key to `ai_recommendation_runs.id`. |
| 9 | `score` | `decimal(18,8)` | NOT NULL | AI matching score. |

**Additional constraints:** Unique index on `run_id`, `external_product_id`; Unique index on `run_id`, `product_id`; Unique index on `run_id`, `rank`; CHECK `CK_ai_recommendation_items_product_target`: `([product_id] IS NOT NULL AND [external_product_id] IS NULL AND [external_product_code] IS NULL) OR ([product_id] IS NULL AND [external_product_id] IS NOT NULL) OR ([product_id] IS NULL AND [external_product_id] IS NULL AND [external_product_code] IS NOT NULL AND [product_snapshot_json] IS NOT NULL)`; CHECK `CK_ai_recommendation_items_rank`: `[rank] > 0`; CHECK `CK_ai_recommendation_items_snapshot`: `[product_snapshot_json] IS NULL OR ISJSON([product_snapshot_json]) = 1`.

#### 3.41 Table `ai_feedback`

**Purpose:** User ratings and comments about AI recommendations.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `comment` | `nvarchar(2000)` | NULL | Comment for the ai feedback record. |
| 3 | `created_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was created. |
| 4 | `item_id` | `int` | FK → `ai_recommendation_items.id, run_id`; Part of composite unique index; NULL | Foreign key to `ai_recommendation_items.id, run_id`. |
| 5 | `rating` | `int` | NOT NULL | User feedback rating. |
| 6 | `run_id` | `int` | FK → `ai_recommendation_runs.id`; FK (item_id, run_id) → `ai_recommendation_items(id, run_id)`; Part of composite unique index; NOT NULL | References the recommendation run and, together with `item_id`, ensures the selected item belongs to that same run. |
| 7 | `updated_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was last updated. |
| 8 | `user_id` | `int` | FK → `users.id`; Part of composite unique index; NOT NULL | Foreign key to `users.id`. |

**Additional constraints:** Unique index on `user_id`, `run_id`, `item_id`; CHECK `CK_ai_feedback_rating`: `[rating] BETWEEN 1 AND 5`.

#### 3.42 Table `ai_recommendation_events`

**Purpose:** Recommendation impressions, clicks, saves and other interaction events.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `event_type` | `nvarchar(32)` | NOT NULL | Recommendation interaction type. |
| 3 | `item_id` | `int` | FK → `ai_recommendation_items.id, run_id`; NULL | Foreign key to `ai_recommendation_items.id, run_id`. |
| 4 | `metadata_json` | `nvarchar(max)` | NOT NULL | JSON metadata associated with the event. |
| 5 | `occurred_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC time when the event occurred. |
| 6 | `run_id` | `int` | FK → `ai_recommendation_runs.id`; FK (item_id, run_id) → `ai_recommendation_items(id, run_id)`; NOT NULL | References the recommendation run and, together with `item_id`, ensures the selected item belongs to that same run. |
| 7 | `session_id` | `nvarchar(100)` | NULL | Session identifier or event-session token. |
| 8 | `user_id` | `int` | FK → `users.id`; NULL | Foreign key to `users.id`. |

**Additional constraints:** CHECK `CK_ai_recommendation_events_item`: `[event_type] = 'impression' OR [item_id] IS NOT NULL`; CHECK `CK_ai_recommendation_events_metadata_json`: `ISJSON([metadata_json]) = 1`; CHECK `CK_ai_recommendation_events_type`: `[event_type] IN ('impression','click','save','dismiss','purchase')`.

#### 3.43 Table `saved_outfits`

**Purpose:** User-saved outfit snapshots and optional source recommendation run.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `created_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was created. |
| 3 | `items_snapshot_json` | `nvarchar(max)` | NOT NULL | JSON snapshot of the saved outfit items. |
| 4 | `run_id` | `int` | FK → `ai_recommendation_runs.id`; NULL | Foreign key to `ai_recommendation_runs.id`. |
| 5 | `user_id` | `int` | FK → `users.id`; NOT NULL | Foreign key to `users.id`. |

**Additional constraints:** CHECK `CK_saved_outfits_items_snapshot_json`: `ISJSON([items_snapshot_json]) = 1`.

### Administration

#### 3.44 Table `admin_moderation_actions`

**Purpose:** Audit trail of moderation actions performed by administrators.

| No. | Field | SQL type | Constraint | Description |
|---:|---|---|---|---|
| 1 | `id` | `int` | PK; IDENTITY; NOT NULL | Unique row identifier. |
| 2 | `action` | `nvarchar(100)` | NOT NULL | Moderation action type. |
| 3 | `admin_user_id` | `int` | FK → `users.id`; NOT NULL | Foreign key to `users.id`. |
| 4 | `created_at` | `datetime2` | NOT NULL; Default SYSUTCDATETIME() | UTC timestamp when the record was created. |
| 5 | `merchant_id` | `int` | FK → `merchants.id`; NULL | Foreign key to `merchants.id`. |
| 6 | `post_id` | `int` | FK → `posts.id`; NULL | Foreign key to `posts.id`. |
| 7 | `reason` | `nvarchar(2000)` | NULL | Human-readable reason or rationale. |
| 8 | `report_id` | `int` | FK → `reports.id`; NULL | Foreign key to `reports.id`. |
| 9 | `target_user_id` | `int` | FK → `users.id`; NULL | Foreign key to `users.id`. |

## 3.3 Relationship and implementation notes

- Foreign-key entries identify the referenced table and key. Composite keys are shown together in the table definition. All configured foreign keys use `NO ACTION` delete behavior in the current EF model.
- SQL Server table names and column names use the exact casing from the current model. In particular, the model currently maps comment likes to `CommentLikes` (case-sensitive spelling); do not silently rename it in documentation or scripts.
- JSON-backed fields use SQL Server `nvarchar(max)` and are validated by model/database checks where configured.
- Monetary values use the mapped SQL decimal precision; `campaigns.max_budget` is a maximum budget, not a recorded payment or actual advertising spend.
- EF Core’s `__EFMigrationsHistory` records applied migrations and is not part of the application ERD/table count.
- Apply pending migrations only to the intended Development database, following the project’s migration ownership rule in `backend/AGENTS.md`.
