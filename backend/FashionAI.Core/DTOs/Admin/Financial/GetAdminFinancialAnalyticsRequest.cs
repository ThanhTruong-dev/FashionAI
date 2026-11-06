using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs.Admin.Financial;

public sealed class GetAdminFinancialAnalyticsRequest : IValidatableObject
{
    public DateTimeOffset FromUtc { get; init; }
    public DateTimeOffset ToUtc { get; init; }

    [StringLength(10)]
    public string Granularity { get; init; } = "day";

    [StringLength(20)]
    public string Tab { get; init; } = "overview";

    [StringLength(20)]
    public string RevenueType { get; init; } = "all";

    [StringLength(200)]
    public string? Search { get; init; }

    [Range(1, int.MaxValue)]
    public int Page { get; init; } = 1;

    [Range(1, 100)]
    public int PageSize { get; init; } = 20;

    public IEnumerable<ValidationResult> Validate(ValidationContext validationContext)
    {
        if (FromUtc == default)
            yield return new ValidationResult("FromUtc is required.", [nameof(FromUtc)]);

        if (ToUtc == default || ToUtc <= FromUtc)
            yield return new ValidationResult("ToUtc must be later than FromUtc.", [nameof(ToUtc)]);

        if (!new[] { "day", "week", "month" }.Contains(Granularity, StringComparer.OrdinalIgnoreCase))
            yield return new ValidationResult("Granularity must be day, week, or month.", [nameof(Granularity)]);

        if (!new[] { "overview", "ctr" }.Contains(Tab, StringComparer.OrdinalIgnoreCase))
            yield return new ValidationResult("Tab must be overview or ctr.", [nameof(Tab)]);

        if (!new[] { "all", "advertising", "vip" }.Contains(RevenueType, StringComparer.OrdinalIgnoreCase))
            yield return new ValidationResult("RevenueType must be all, advertising, or vip.", [nameof(RevenueType)]);
    }
}
