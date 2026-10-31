# Từ điển cột Database FashionAI

Danh sách thuộc tính scalar của đủ 37 bảng. Kiểu SQL, độ dài, default, PK/FK/index/CHECK chi tiết nằm trong InitialFashionAi37Tables.sql và EF migration. Dấu ? thể hiện thuộc tính nullable.

## admin_moderation_actions

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| admin_user_id | AdminUserId | int |
| report_id | ReportId | int? |
| target_user_id | TargetUserId | int? |
| merchant_id | MerchantId | int? |
| action | Action | string |
| created_at | CreatedAt | DateTime |

## ai_analysis_requests

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| user_id | UserId | int |
| image_path | ImagePath | string |
| status | Status | string |
| created_at | CreatedAt | DateTime |

## ai_credit_transactions

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| user_id | UserId | int |
| subscription_id | SubscriptionId | int? |
| request_id | RequestId | int? |
| credit_change | CreditChange | int |
| reason | Reason | string |

## ai_feedback

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| user_id | UserId | int |
| run_id | RunId | int |
| item_id | ItemId | int? |
| rating | Rating | int |
| comment | Comment | string? |

## ai_recommendation_events

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| run_id | RunId | int |
| item_id | ItemId | int? |
| user_id | UserId | int? |
| event_type | EventType | string |
| session_id | SessionId | string? |
| metadata_json | MetadataJson | string |
| occurred_at | OccurredAt | DateTime |

## ai_recommendation_items

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| run_id | RunId | int |
| product_id | ProductId | int? |
| external_product_id | ExternalProductId | int? |
| external_product_code | ExternalProductCode | string? |
| rank | Rank | int |
| score | Score | decimal |
| reason | Reason | string? |

## ai_recommendation_runs

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| request_id | RequestId | int |
| model_version | ModelVersion | string |
| preferences_json | PreferencesJson | string |
| created_at | CreatedAt | DateTime |

## campaigns

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| merchant_id | MerchantId | int |
| name | Name | string |
| start_at | StartAt | DateTime |
| end_at | EndAt | DateTime |
| status | Status | string |

## campaign_clicks

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| campaign_id | CampaignId | int |
| product_id | ProductId | int? |
| user_id | UserId | int? |
| impression_id | ImpressionId | int? |
| occurred_at | OccurredAt | DateTime |

## campaign_impressions

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| campaign_id | CampaignId | int |
| product_id | ProductId | int? |
| user_id | UserId | int? |
| occurred_at | OccurredAt | DateTime |

## campaign_products

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| campaign_id | CampaignId | int |
| product_id | ProductId | int |

## comments

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| post_id | PostId | int |
| user_id | UserId | int |
| parent_id | ParentId | int? |
| content | Content | string |
| created_at | CreatedAt | DateTime |

## external_products

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| source | Source | string |
| source_product_code | SourceProductCode | string |
| category_id | CategoryId | int? |
| name | Name | string |
| price | Price | decimal |
| product_url | ProductUrl | string |
| image_url | ImageUrl | string? |
| currency | Currency | string |
| status | Status | string |
| last_synced_at | LastSyncedAt | DateTime? |
| description | Description | string? |
| brand | Brand | string? |
| gender | Gender | string? |
| garment_type | GarmentType | string? |
| color | Color | string? |
| material | Material | string? |
| pattern | Pattern | string? |
| fit | Fit | string? |
| style_id | StyleId | int? |
| sizes_json | SizesJson | string |
| style_tags_json | StyleTagsJson | string |
| suitable_body_shapes_json | SuitableBodyShapesJson | string |
| occasions_json | OccasionsJson | string |
| seasons_json | SeasonsJson | string |
| tags_json | TagsJson | string |
| embedding_json | EmbeddingJson | string? |
| embedding_model | EmbeddingModel | string? |
| is_available | IsAvailable | bool |
| created_at | CreatedAt | DateTime |
| updated_at | UpdatedAt | DateTime |

## fashion_profiles

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| user_id | UserId | int |
| body_shape | BodyShape | string? |
| budget_min | BudgetMin | decimal |
| budget_max | BudgetMax | decimal |
| occasion | Occasion | string? |

## fashion_profile_styles

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| fashion_profile_id | FashionProfileId | int |
| style_id | StyleId | int |

## follows

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| follower_id | FollowerId | int |
| following_id | FollowingId | int |
| created_at | CreatedAt | DateTime |

## hashtags

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| name | Name | string |

## merchants

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| owner_user_id | OwnerUserId | int |
| shop_name | ShopName | string |
| description | Description | string? |
| status | Status | string |

## password_reset_tokens

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| user_id | UserId | int |
| token_hash | TokenHash | string |
| expires_at | ExpiresAt | DateTime |
| used_at | UsedAt | DateTime? |

## posts

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| user_id | UserId | int |
| caption | Caption | string |
| visibility | Visibility | string |
| status | Status | string |
| created_at | CreatedAt | DateTime |

## post_hashtags

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| post_id | PostId | int |
| hashtag_id | HashtagId | int |

## post_images

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| post_id | PostId | int |
| image_url | ImageUrl | string |
| sort_order | SortOrder | int |

## post_likes

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| post_id | PostId | int |
| user_id | UserId | int |
| created_at | CreatedAt | DateTime |

## post_products

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| post_id | PostId | int |
| product_id | ProductId | int |

## post_saves

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| post_id | PostId | int |
| user_id | UserId | int |
| created_at | CreatedAt | DateTime |

## products

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| merchant_id | MerchantId | int |
| category_id | CategoryId | int |
| name | Name | string |
| price | Price | decimal |
| external_url | ExternalUrl | string |
| status | Status | string |
| currency | Currency | string |
| description | Description | string? |
| brand | Brand | string? |
| gender | Gender | string? |
| garment_type | GarmentType | string? |
| color | Color | string? |
| material | Material | string? |
| pattern | Pattern | string? |
| fit | Fit | string? |
| style_id | StyleId | int? |
| sizes_json | SizesJson | string |
| style_tags_json | StyleTagsJson | string |
| suitable_body_shapes_json | SuitableBodyShapesJson | string |
| occasions_json | OccasionsJson | string |
| seasons_json | SeasonsJson | string |
| tags_json | TagsJson | string |
| embedding_json | EmbeddingJson | string? |
| embedding_model | EmbeddingModel | string? |
| is_available | IsAvailable | bool |
| created_at | CreatedAt | DateTime |
| updated_at | UpdatedAt | DateTime |

## product_categories

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| name | Name | string |
| parent_id | ParentId | int? |

## product_images

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| product_id | ProductId | int |
| image_url | ImageUrl | string |
| sort_order | SortOrder | int |

## reports

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| reporter_id | ReporterId | int |
| post_id | PostId | int? |
| comment_id | CommentId | int? |
| reason | Reason | string |
| status | Status | string |

## roles

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| code | Code | string |
| name | Name | string |

## saved_outfits

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| user_id | UserId | int |
| run_id | RunId | int? |
| items_snapshot_json | ItemsSnapshotJson | string |
| created_at | CreatedAt | DateTime |

## styles

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| name | Name | string |
| description | Description | string? |
| is_active | IsActive | bool |

## users

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| email | Email | string |
| password_hash | PasswordHash | string |
| status | Status | string |
| created_at | CreatedAt | DateTime |

## user_profiles

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| user_id | UserId | int |
| display_name | DisplayName | string |
| avatar_url | AvatarUrl | string? |
| bio | Bio | string? |

## user_roles

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| user_id | UserId | int |
| role_id | RoleId | int |

## vip_plans

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| name | Name | string |
| credits_per_period | CreditsPerPeriod | int |
| duration_days | DurationDays | int |
| demo_price | DemoPrice | decimal |

## vip_subscriptions

| Cột SQL | Thuộc tính C# | Kiểu C# |
|---|---|---|
| id | Id | int |
| user_id | UserId | int |
| plan_id | PlanId | int |
| starts_at | StartsAt | DateTime |
| ends_at | EndsAt | DateTime |
| status | Status | string |

