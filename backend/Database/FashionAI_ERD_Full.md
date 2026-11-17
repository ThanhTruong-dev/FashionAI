# FashionAI Database ERD

This ERD is generated from the current EF Core model in `backend/FashionAI.Infrastructure/Data/` and its migrations. It shows all 44 modeled tables and their declared foreign-key relationships. Column lists are intentionally limited to primary and foreign keys so the diagram stays readable; scalar fields, indexes, defaults, and check constraints remain defined in the EF model/migrations.

```mermaid
erDiagram
    users {
        int id PK
    }
    roles {
        int id PK
    }
    user_roles {
        int user_id PK, FK
        int role_id PK, FK
    }
    password_reset_tokens {
        int id PK
        int user_id FK
    }
    user_profiles {
        int id PK
        int user_id FK, UK
    }
    user_sessions {
        uniqueidentifier session_id PK
        int user_id FK
    }
    data_export_requests {
        uniqueidentifier request_id PK
        int user_id FK
    }
    account_deletion_requests {
        uniqueidentifier request_id PK
        int user_id FK
    }
    fashion_profiles {
        int id PK
        int user_id FK, UK
    }
    fashion_profile_styles {
        int fashion_profile_id PK, FK
        int style_id PK, FK
    }
    styles {
        int id PK
    }
    occasions {
        int id PK
    }
    follows {
        int follower_id PK, FK
        int following_id PK, FK
    }
    posts {
        int id PK
        int user_id FK
    }
    post_products {
        int post_id PK, FK
        int product_id PK, FK
    }
    post_product_tags {
        int id PK
        int post_id FK
        int post_image_id FK
        int product_id FK
    }
    post_saves {
        int post_id PK, FK
        int user_id PK, FK
    }
    post_likes {
        int post_id PK, FK
        int user_id PK, FK
    }
    comments {
        int id PK
        int post_id FK
        int user_id FK
        int parent_id FK
    }
    CommentLikes {
        int comment_id PK, FK
        int user_id PK, FK
    }
    post_images {
        int id PK
        int post_id FK
    }
    hashtags {
        int id PK
    }
    post_hashtags {
        int post_id PK, FK
        int hashtag_id PK, FK
    }
    reports {
        int id PK
        int reporter_id FK
        int post_id FK
        int comment_id FK
    }
    admin_moderation_actions {
        int id PK
        int admin_user_id FK
        int report_id FK
        int post_id FK
        int target_user_id FK
        int merchant_id FK
    }
    vip_plans {
        int id PK
    }
    vip_subscriptions {
        int id PK
        int user_id FK
        int plan_id FK
    }
    ai_credit_transactions {
        int id PK
        int user_id FK
        int subscription_id FK
        int request_id FK
    }
    merchants {
        int id PK
        int owner_user_id FK
    }
    product_categories {
        int id PK
        int parent_id FK
    }
    products {
        int id PK
        int merchant_id FK
        int category_id FK
        int style_id FK
    }
    product_images {
        int id PK
        int product_id FK
    }
    campaigns {
        int id PK
        int merchant_id FK
    }
    campaign_products {
        int campaign_id PK, FK
        int product_id PK, FK
    }
    campaign_style_tags {
        int campaign_id PK, FK
        int style_id PK, FK
    }
    campaign_impressions {
        int id PK
        int campaign_id FK
        int product_id FK
        int user_id FK
    }
    campaign_clicks {
        int id PK
        int campaign_id FK
        int product_id FK
        int user_id FK
        int impression_id FK
    }
    external_products {
        int id PK
        int category_id FK
        int style_id FK
    }
    ai_analysis_requests {
        int id PK
        int user_id FK
    }
    ai_recommendation_runs {
        int id PK
        int request_id FK
    }
    ai_recommendation_items {
        int id PK
        int run_id FK
        int product_id FK
        int external_product_id FK
    }
    ai_feedback {
        int id PK
        int user_id FK
        int run_id FK
        int item_id FK
    }
    saved_outfits {
        int id PK
        int user_id FK
        int run_id FK
    }
    ai_recommendation_events {
        int id PK
        int run_id FK
        int user_id FK
        int item_id FK
    }

    users ||--o{ user_roles : assigned
    roles ||--o{ user_roles : grants
    users ||--o{ password_reset_tokens : requests
    users ||--o| user_profiles : has
    users ||--o{ user_sessions : opens
    users ||--o{ data_export_requests : requests
    users ||--o{ account_deletion_requests : requests
    users ||--o| fashion_profiles : has
    fashion_profiles ||--o{ fashion_profile_styles : selects
    styles ||--o{ fashion_profile_styles : selected_as
    users ||--o{ follows : follower
    users ||--o{ follows : followed
    users ||--o{ posts : authors
    posts ||--o{ post_products : tags
    products ||--o{ post_products : appears_in
    posts ||--o{ post_product_tags : has_product_tags
    post_images ||--o{ post_product_tags : locates_on
    products ||--o{ post_product_tags : tagged_product
    posts ||--o{ post_saves : saved
    users ||--o{ post_saves : saves
    posts ||--o{ post_likes : liked
    users ||--o{ post_likes : likes
    posts ||--o{ comments : receives
    users ||--o{ comments : writes
    comments ||--o{ comments : parent_of
    comments ||--o{ CommentLikes : receives
    users ||--o{ CommentLikes : likes
    posts ||--o{ post_images : contains
    posts ||--o{ post_hashtags : tagged
    hashtags ||--o{ post_hashtags : used_by
    users ||--o{ reports : submits
    posts o|--o{ reports : reported_post
    comments o|--o{ reports : reported_comment
    users ||--o{ admin_moderation_actions : performs
    reports o|--o{ admin_moderation_actions : reviewed_in
    posts o|--o{ admin_moderation_actions : moderated_in
    users o|--o{ admin_moderation_actions : target_user
    merchants o|--o{ admin_moderation_actions : target_merchant
    users ||--o{ vip_subscriptions : subscribes
    vip_plans ||--o{ vip_subscriptions : selected_plan
    users ||--o{ ai_credit_transactions : owns
    vip_subscriptions o|--o{ ai_credit_transactions : related_subscription
    ai_analysis_requests o|--o{ ai_credit_transactions : related_request
    users ||--o{ merchants : owns
    product_categories o|--o{ product_categories : parent_category
    merchants ||--o{ products : owns
    product_categories ||--o{ products : classifies
    styles o|--o{ products : style
    products ||--o{ product_images : has
    merchants ||--o{ campaigns : creates
    campaigns ||--o{ campaign_products : promotes
    products ||--o{ campaign_products : promoted_in
    campaigns ||--o{ campaign_style_tags : tagged_with
    styles ||--o{ campaign_style_tags : selected_for
    campaigns ||--o{ campaign_impressions : receives
    products ||--o{ campaign_impressions : shown_product
    users o|--o{ campaign_impressions : viewer
    campaigns ||--o{ campaign_clicks : receives
    products ||--o{ campaign_clicks : clicked_product
    users o|--o{ campaign_clicks : clicker
    campaign_impressions o|--o{ campaign_clicks : attributed_impression
    product_categories o|--o{ external_products : classifies
    styles o|--o{ external_products : style
    users ||--o{ ai_analysis_requests : submits
    ai_analysis_requests ||--o{ ai_recommendation_runs : produces
    ai_recommendation_runs ||--o{ ai_recommendation_items : contains
    products o|--o{ ai_recommendation_items : recommended_product
    external_products o|--o{ ai_recommendation_items : recommended_external_product
    users ||--o{ ai_feedback : gives
    ai_recommendation_runs ||--o{ ai_feedback : receives
    ai_recommendation_items o|--o{ ai_feedback : feedback_for
    users ||--o{ saved_outfits : saves
    ai_recommendation_runs o|--o{ saved_outfits : based_on
    ai_recommendation_runs ||--o{ ai_recommendation_events : records
    users o|--o{ ai_recommendation_events : actor
    ai_recommendation_items o|--o{ ai_recommendation_events : event_item
```

## Notes

- `fashion_profiles.occasion` and product occasion/style/tag lists are stored as scalar/JSON data in this model; there is no FK from those fields to `occasions` or `styles` unless shown above.
- `ai_recommendation_items` may reference an internal product, an `external_products` row, or an external product code/snapshot. Only the first two are foreign keys.
- `ai_feedback` and `ai_recommendation_events` reference an item using the composite `(item_id, run_id)` key; the ERD lists the FK columns but Mermaid cannot fully express this composite constraint.
- Optional (`NULL`) foreign keys are marked with `o|` on the dependent side where applicable. Confirm actual deployed SQL Server state after Docker is available; this diagram describes the current EF Core model/migrations.
