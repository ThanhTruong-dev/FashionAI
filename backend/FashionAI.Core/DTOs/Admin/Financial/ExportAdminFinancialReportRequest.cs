using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs.Admin.Financial;

public sealed class ExportAdminFinancialReportRequest : IValidatableObject
{
    public DateTimeOffset FromUtc { get; init; }
    public DateTimeOffset ToUtc { get; init; }

    [StringLength(10)]
    public string Format { get; init; } = "csv";

    [StringLength(30)]
    public string Scope { get; init; } = "all";

    [StringLength(20)]
    public string RevenueType { get; init; } = "all";

    [StringLength(200)]
    public string? Search { get; init; }

    public IEnumerable<ValidationResult> Validate(ValidationContext validationContext)
    {
        if (FromUtc == default)
            yield return new ValidationResult("FromUtc is required.", [nameof(FromUtc)]);
        if (ToUtc == default || ToUtc <= FromUtc)
            yield return new ValidationResult("ToUtc must be later than FromUtc.", [nameof(ToUtc)]);
        if (!Format.Equals("csv", StringComparison.OrdinalIgnoreCase))
            yield return new ValidationResult("Only CSV export is currently supported.", [nameof(Format)]);
        if (!new[] { "all", "transactions", "merchants", "ctr" }.Contains(Scope, StringComparer.OrdinalIgnoreCase))
            yield return new ValidationResult("Scope must be all, transactions, merchants, or ctr.", [nameof(Scope)]);
        if (!new[] { "all", "advertising", "vip" }.Contains(RevenueType, StringComparer.OrdinalIgnoreCase))
            yield return new ValidationResult("RevenueType must be all, advertising, or vip.", [nameof(RevenueType)]);
    }
}
