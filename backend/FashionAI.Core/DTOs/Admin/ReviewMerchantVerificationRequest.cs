using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs.Admin;

public sealed class ReviewMerchantVerificationRequest : IValidatableObject
{
    [Required]
    [RegularExpression("^(approve|request_changes|reject)$", ErrorMessage = "Decision must be approve, request_changes or reject.")]
    public string Decision { get; init; } = string.Empty;

    [StringLength(2000)]
    public string? Note { get; init; }

    public IEnumerable<ValidationResult> Validate(ValidationContext validationContext)
    {
        if ((Decision is "request_changes" or "reject") && string.IsNullOrWhiteSpace(Note))
            yield return new ValidationResult("Note is required when rejecting or requesting additional information.", [nameof(Note)]);
    }
}
