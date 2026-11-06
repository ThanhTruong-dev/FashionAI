using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs.Admin;

public sealed class ReviewMerchantVerificationRequest : IValidatableObject
{
    [Required]
    [RegularExpression("^(approve|request_changes)$", ErrorMessage = "Decision must be approve or request_changes.")]
    public string Decision { get; init; } = string.Empty;

    [StringLength(2000)]
    public string? Note { get; init; }

    public IEnumerable<ValidationResult> Validate(ValidationContext validationContext)
    {
        if (string.Equals(Decision, "request_changes", StringComparison.OrdinalIgnoreCase) && string.IsNullOrWhiteSpace(Note))
            yield return new ValidationResult("Note is required when requesting additional information.", [nameof(Note)]);
    }
}
