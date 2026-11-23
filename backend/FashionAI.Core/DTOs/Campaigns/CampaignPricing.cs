namespace FashionAI.Core.DTOs.Campaigns;

public readonly record struct CampaignPriceQuote(
    int Days,
    decimal DailyRateVnd,
    decimal TotalAmountVnd,
    string NormalizedTier);

public static class CampaignPricing
{
    public const decimal StandardDailyRateVnd = 10_000m;
    public const decimal ProDailyRateVnd = 20_000m;
    public const decimal PremiumDailyRateVnd = 30_000m;

    public static string NormalizeBoostTier(string? boostTier)
    {
        if (string.Equals(boostTier, "Premium", StringComparison.OrdinalIgnoreCase)) return "Premium";
        if (string.Equals(boostTier, "Pro", StringComparison.OrdinalIgnoreCase)) return "Pro";
        return "Standard";
    }

    public static decimal GetDailyRateVnd(string? boostTier) => NormalizeBoostTier(boostTier) switch
    {
        "Premium" => PremiumDailyRateVnd,
        "Pro" => ProDailyRateVnd,
        _ => StandardDailyRateVnd
    };

    public static int GetBoostRank(string? boostTier) => NormalizeBoostTier(boostTier) switch
    {
        "Premium" => 3,
        "Pro" => 2,
        _ => 1
    };

    public static CampaignPriceQuote Calculate(DateTime startAt, DateTime endAt, string? boostTier)
    {
        var normalized = NormalizeBoostTier(boostTier);
        var totalHours = (endAt - startAt).TotalHours;
        var days = totalHours <= 0 ? 1 : Math.Max(1, (int)Math.Ceiling(totalHours / 24.0));
        var dailyRate = GetDailyRateVnd(normalized);
        return new CampaignPriceQuote(days, dailyRate, days * dailyRate, normalized);
    }
}
