using System.Text.Json.Serialization;

namespace FashionAI.Core.Contracts.Admin;

public class AdminDashboardOverviewDto
{
    [JsonPropertyName("users")]
    public UserMetricsDto Users { get; set; } = new();

    [JsonPropertyName("merchants")]
    public MerchantMetricsDto Merchants { get; set; } = new();

    [JsonPropertyName("products")]
    public ProductMetricsDto Products { get; set; } = new();

    [JsonPropertyName("community")]
    public CommunityMetricsDto Community { get; set; } = new();

    [JsonPropertyName("moderation")]
    public ModerationMetricsDto Moderation { get; set; } = new();

    [JsonPropertyName("ai_service")]
    public AiMetricsDto AiService { get; set; } = new();

    [JsonPropertyName("vip_subscriptions")]
    public VipMetricsDto VipSubscriptions { get; set; } = new();

    [JsonPropertyName("ai_credits")]
    public AiCreditMetricsDto AiCredits { get; set; } = new();

    [JsonPropertyName("campaigns")]
    public CampaignMetricsDto Campaigns { get; set; } = new();

    [JsonPropertyName("generated_at")]
    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
}

public class UserMetricsDto
{
    [JsonPropertyName("total_users")]
    public int TotalUsers { get; set; }

    [JsonPropertyName("active_users")]
    public int ActiveUsers { get; set; }

    [JsonPropertyName("new_users_today")]
    public int NewUsersToday { get; set; }

    [JsonPropertyName("new_users_last_7_days")]
    public int NewUsersLast7Days { get; set; }

    [JsonPropertyName("new_users_last_30_days")]
    public int NewUsersLast30Days { get; set; }
}

public class MerchantMetricsDto
{
    [JsonPropertyName("total_merchants")]
    public int TotalMerchants { get; set; }

    [JsonPropertyName("merchant_accounts")]
    public int MerchantAccounts { get; set; }

    [JsonPropertyName("active_merchants")]
    public int ActiveMerchants { get; set; }

    [JsonPropertyName("pending_merchants")]
    public int PendingMerchants { get; set; }

    [JsonPropertyName("suspended_merchants")]
    public int SuspendedMerchants { get; set; }
}

public class ProductMetricsDto
{
    [JsonPropertyName("total_products")]
    public int TotalProducts { get; set; }

    [JsonPropertyName("active_selling_products")]
    public int ActiveSellingProducts { get; set; }

    [JsonPropertyName("internal_products")]
    public int InternalProducts { get; set; }

    [JsonPropertyName("internal_active_selling")]
    public int InternalActiveSelling { get; set; }

    [JsonPropertyName("external_products")]
    public int ExternalProducts { get; set; }

    [JsonPropertyName("external_active_selling")]
    public int ExternalActiveSelling { get; set; }
}

public class CommunityMetricsDto
{
    [JsonPropertyName("total_posts")]
    public int TotalPosts { get; set; }

    [JsonPropertyName("total_comments")]
    public int TotalComments { get; set; }
}

public class ModerationMetricsDto
{
    [JsonPropertyName("total_reports")]
    public int TotalReports { get; set; }

    [JsonPropertyName("pending_reports")]
    public int PendingReports { get; set; }

    [JsonPropertyName("resolved_reports")]
    public int ResolvedReports { get; set; }

    [JsonPropertyName("dismissed_reports")]
    public int DismissedReports { get; set; }
}

public class AiMetricsDto
{
    [JsonPropertyName("total_analysis_requests")]
    public int TotalAnalysisRequests { get; set; }

    [JsonPropertyName("completed_analysis_requests")]
    public int CompletedAnalysisRequests { get; set; }

    [JsonPropertyName("total_recommendation_runs")]
    public int TotalRecommendationRuns { get; set; }
}

public class VipMetricsDto
{
    [JsonPropertyName("active_subscriptions")]
    public int ActiveSubscriptions { get; set; }

    [JsonPropertyName("total_subscriptions")]
    public int TotalSubscriptions { get; set; }
}

public class AiCreditMetricsDto
{
    [JsonPropertyName("total_credits_used")]
    public long TotalCreditsUsed { get; set; }

    [JsonPropertyName("total_transactions")]
    public int TotalTransactions { get; set; }
}

public class CampaignMetricsDto
{
    [JsonPropertyName("total_campaigns")]
    public int TotalCampaigns { get; set; }

    [JsonPropertyName("draft_campaigns")]
    public int DraftCampaigns { get; set; }

    [JsonPropertyName("pending_payment_campaigns")]
    public int PendingPaymentCampaigns { get; set; }

    [JsonPropertyName("active_campaigns")]
    public int ActiveCampaigns { get; set; }

    [JsonPropertyName("scheduled_campaigns")]
    public int ScheduledCampaigns { get; set; }

    [JsonPropertyName("expired_campaigns")]
    public int ExpiredCampaigns { get; set; }

    [JsonPropertyName("completed_campaigns")]
    public int CompletedCampaigns { get; set; }

    [JsonPropertyName("cancelled_campaigns")]
    public int CancelledCampaigns { get; set; }
}

public class DailyMetricPointDto
{
    [JsonPropertyName("date")]
    public string Date { get; set; } = "";

    [JsonPropertyName("new_users")]
    public int NewUsers { get; set; }

    [JsonPropertyName("new_posts")]
    public int NewPosts { get; set; }

    [JsonPropertyName("ai_analyses")]
    public int AiAnalyses { get; set; }

    [JsonPropertyName("recommendation_runs")]
    public int RecommendationRuns { get; set; }

    [JsonPropertyName("new_campaigns")]
    public int NewCampaigns { get; set; }
}

public class ChartTotalsDto
{
    [JsonPropertyName("total_new_users")]
    public int TotalNewUsers { get; set; }

    [JsonPropertyName("total_new_posts")]
    public int TotalNewPosts { get; set; }

    [JsonPropertyName("total_ai_analyses")]
    public int TotalAiAnalyses { get; set; }

    [JsonPropertyName("total_recommendation_runs")]
    public int TotalRecommendationRuns { get; set; }

    [JsonPropertyName("total_new_campaigns")]
    public int TotalNewCampaigns { get; set; }
}

public class AdminChartSeriesDto
{
    [JsonPropertyName("period_days")]
    public int PeriodDays { get; set; }

    [JsonPropertyName("start_date")]
    public string StartDate { get; set; } = "";

    [JsonPropertyName("end_date")]
    public string EndDate { get; set; } = "";

    [JsonPropertyName("daily_series")]
    public List<DailyMetricPointDto> DailySeries { get; set; } = new();

    [JsonPropertyName("totals")]
    public ChartTotalsDto Totals { get; set; } = new();
}

