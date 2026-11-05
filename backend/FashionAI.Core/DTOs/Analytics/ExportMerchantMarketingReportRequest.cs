using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs.Analytics;

public sealed class ExportMerchantMarketingReportRequest : IValidatableObject
{
    public DateTimeOffset FromUtc { get; init; }
    public DateTimeOffset ToUtc { get; init; }

    [Required]
    [RegularExpression("^csv$", ErrorMessage = "Format must be csv.")]
    public string Format { get; init; } = "csv";

    [RegularExpression("^(all|products|campaigns)$", ErrorMessage = "Scope must be all, products, or campaigns.")]
    public string Scope { get; init; } = "all";

    public IEnumerable<ValidationResult> Validate(ValidationContext validationContext)
    {
        if (FromUtc == default)
            yield return new ValidationResult("FromUtc is required.", [nameof(FromUtc)]);

        if (ToUtc == default || ToUtc <= FromUtc)
            yield return new ValidationResult("ToUtc must be later than FromUtc.", [nameof(ToUtc)]);
    }
}

public sealed class ExportMerchantMarketingReportResponse
{
    public string FileName { get; init; } = string.Empty;
    public string ContentType { get; init; } = "text/csv";
    public string ContentBase64 { get; init; } = string.Empty;
}
