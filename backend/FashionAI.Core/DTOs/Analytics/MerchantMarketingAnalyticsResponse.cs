namespace FashionAI.Core.DTOs.Analytics;

public sealed class MerchantMarketingAnalyticsResponse
{
    public ReportPeriodDto Period { get; init; } = new();
    public string Tab { get; init; } = "overview";
    public MarketingKpiDto Kpis { get; init; } = new();
    public List<CtrTrendPointDto> CtrTrend { get; init; } = [];
    public PagedResult<ProductMarketingRowDto> Products { get; init; } = new();
    public PagedResult<CampaignMarketingRowDto> Campaigns { get; init; } = new();
    public RevenueFormulaDto? FormulaExplanation { get; init; }
}

public sealed class ReportPeriodDto
{
    public DateTimeOffset FromUtc { get; init; }
    public DateTimeOffset ToUtc { get; init; }
    public string Granularity { get; init; } = "day";
}

public sealed class MarketingKpiDto
{
    public long SponsoredImpressionsCount { get; init; }
    public long StoreClicksCount { get; init; }
    public double CtrPercent { get; init; }
    public long? OrganicImpressionsCount { get; init; }
    public long? TotalImpressionsCount { get; init; }
    public decimal? EstimatedRevenueVnd { get; init; }
    public bool IsRevenueEstimated { get; init; }
    public RevenueAssumptionsDto? RevenueAssumptions { get; init; }
}

public sealed class RevenueAssumptionsDto
{
    public decimal AssumedConversionRatePercent { get; init; }
    public decimal? AverageProductPriceVnd { get; init; }
    public long EligibleClicksCount { get; init; }
    public string Formula { get; init; } = string.Empty;
}

public sealed class CtrTrendPointDto
{
    public DateTimeOffset Date { get; init; }
    public long ImpressionsCount { get; init; }
    public long ClicksCount { get; init; }
    public double CtrPercent { get; init; }
}

public sealed class ProductMarketingRowDto
{
    public int ProductId { get; init; }
    public string ProductName { get; init; } = string.Empty;
    public long ImpressionsCount { get; init; }
    public long ClicksCount { get; init; }
    public double CtrPercent { get; init; }
    public string ExternalUrl { get; init; } = string.Empty;
    public string? StorePlatform { get; init; }
}

public sealed class CampaignMarketingRowDto
{
    public int CampaignId { get; init; }
    public string CampaignName { get; init; } = string.Empty;
    public string Status { get; init; } = string.Empty;
    public DateTime StartAt { get; init; }
    public DateTime EndAt { get; init; }
    public string Source { get; init; } = "Sponsored";
    public long ImpressionsCount { get; init; }
    public long ClicksCount { get; init; }
    public double CtrPercent { get; init; }
}

public sealed class PagedResult<T>
{
    public int Page { get; init; }
    public int PageSize { get; init; }
    public int TotalCount { get; init; }
    public List<T> Items { get; init; } = [];
}

public sealed class RevenueFormulaDto
{
    public string Formula { get; init; } = string.Empty;
    public string Explanation { get; init; } = string.Empty;
    public string Disclaimer { get; init; } = string.Empty;
}

public sealed class MarketingDailyAggregate
{
    public DateTime DateUtc { get; init; }
    public long ImpressionsCount { get; init; }
    public long ClicksCount { get; init; }
}

public sealed class RevenueEstimateDataDto
{
    public long EligibleClicksCount { get; init; }
    public decimal? AverageProductPriceVnd { get; init; }
}
