namespace FashionAI.Core.DTOs.Admin.Financial;

public sealed class AdminFinancialAnalyticsResponse
{
    public FinancialReportPeriodDto Period { get; init; } = new();
    public string Tab { get; init; } = "overview";
    public FinancialKpiDto Kpis { get; init; } = new();
    public List<RevenueTrendPointDto> RevenueTrend { get; init; } = [];
    public List<RevenueBreakdownItemDto> RevenueBreakdown { get; init; } = [];
    public CtrAnalyticsDto? CtrAnalytics { get; init; }
    public PagedResult<RevenueTransactionRowDto> Transactions { get; init; } = new();
    public List<TopSpendingMerchantDto> TopMerchants { get; init; } = [];
    public string DataAvailabilityNote { get; init; } = string.Empty;
}

public sealed class FinancialReportPeriodDto
{
    public DateTimeOffset FromUtc { get; init; }
    public DateTimeOffset ToUtc { get; init; }
    public string Granularity { get; init; } = "day";
}

public sealed class FinancialKpiDto
{
    public decimal? TotalRevenueVnd { get; init; }
    public decimal? AdvertisingRevenueVnd { get; init; }
    public decimal? VipSubscriptionRevenueVnd { get; init; }
    public long AffiliateClicksCount { get; init; }
    public double? RevenueGrowthPercent { get; init; }
    public bool IsRevenueVerified { get; init; }
}

public sealed class RevenueTrendPointDto
{
    public DateTimeOffset PeriodStartUtc { get; init; }
    public decimal? AdvertisingRevenueVnd { get; init; }
    public decimal? VipRevenueVnd { get; init; }
    public decimal? TotalRevenueVnd { get; init; }
}

public sealed class RevenueBreakdownItemDto
{
    public string Source { get; init; } = string.Empty;
    public decimal? RevenueVnd { get; init; }
    public double? SharePercent { get; init; }
}

public sealed class CtrAnalyticsDto
{
    public long ImpressionsCount { get; init; }
    public long PpcClicksCount { get; init; }
    public double CtrPercent { get; init; }
    public List<CtrTrendPointDto> Trend { get; init; } = [];
}

public sealed class CtrTrendPointDto
{
    public DateTimeOffset PeriodStartUtc { get; init; }
    public long ImpressionsCount { get; init; }
    public long PpcClicksCount { get; init; }
    public double CtrPercent { get; init; }
}

public sealed class RevenueTransactionRowDto
{
    public string? TransactionCode { get; init; }
    public string RevenueType { get; init; } = string.Empty;
    public string PayerName { get; init; } = string.Empty;
    public string? PayerRole { get; init; }
    public decimal? AmountVnd { get; init; }
    public string? PaymentMethod { get; init; }
    public string? Status { get; init; }
    public DateTimeOffset? CreatedAtUtc { get; init; }
    public int? CampaignId { get; init; }
    public int? VipSubscriptionId { get; init; }
}

public sealed class TopSpendingMerchantDto
{
    public int MerchantId { get; init; }
    public string MerchantName { get; init; } = string.Empty;
    public decimal? CampaignBudgetTotalVnd { get; init; }
    public int CampaignCount { get; init; }
    public long PpcClicksCount { get; init; }
}

public sealed class PagedResult<T>
{
    public int Page { get; init; }
    public int PageSize { get; init; }
    public int TotalCount { get; init; }
    public List<T> Items { get; init; } = [];
}

public sealed class ExportAdminFinancialReportResponse
{
    public string FileName { get; init; } = string.Empty;
    public string ContentType { get; init; } = "text/csv; charset=utf-8";
    public string ContentBase64 { get; init; } = string.Empty;
}

public sealed class AdminFinancialDailyMetrics
{
    public DateTime PeriodStartUtc { get; init; }
    public long ImpressionsCount { get; init; }
    public long PpcClicksCount { get; init; }
    public decimal AdvertisingRevenueVnd { get; init; }
    public decimal InFeedAdRevenueVnd { get; init; }
    public decimal TopNAiAdRevenueVnd { get; init; }
    public decimal VipRevenueVnd { get; init; }
}

public sealed class AdminMerchantAdMetrics
{
    public int MerchantId { get; init; }
    public string MerchantName { get; init; } = string.Empty;
    public decimal CampaignBudgetTotalVnd { get; init; }
    public int CampaignCount { get; init; }
    public long PpcClicksCount { get; init; }
}
