using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs.Analytics;

public sealed class GetMerchantMarketingAnalyticsRequest : IValidatableObject
{
    public DateTimeOffset FromUtc { get; init; }
    public DateTimeOffset ToUtc { get; init; }

    [StringLength(20)]
    public string Tab { get; init; } = "overview";

    [StringLength(20)]
    public string? Granularity { get; init; }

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

        if (!new[] { "overview", "products", "campaigns" }.Contains(Tab, StringComparer.OrdinalIgnoreCase))
            yield return new ValidationResult("Tab must be overview, products, or campaigns.", [nameof(Tab)]);

        if (Granularity is not null && !new[] { "day", "week", "month" }.Contains(Granularity, StringComparer.OrdinalIgnoreCase))
            yield return new ValidationResult("Granularity must be day, week, or month.", [nameof(Granularity)]);
    }
}
