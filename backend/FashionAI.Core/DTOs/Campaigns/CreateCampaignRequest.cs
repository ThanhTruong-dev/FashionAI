using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs.Campaigns;

public sealed class CreateCampaignRequest : IValidatableObject
{
    [Required]
    [StringLength(200, MinimumLength = 1)]
    public string CampaignName { get; init; } = string.Empty;

    [Required]
    [MinLength(1)]
    public List<int> ProductIds { get; init; } = [];

    [Required]
    [StringLength(100, MinimumLength = 1)]
    public string PlacementLocation { get; init; } = string.Empty;

    public DateTime StartAt { get; init; }
    public DateTime EndAt { get; init; }

    public decimal MaxBudget { get; init; }

    [Required]
    [StringLength(32)]
    public string BoostTier { get; init; } = "Standard";

    [StringLength(2048)]
    public string? ImageUrl { get; init; } = string.Empty;

    [StringLength(4000)]
    public string? Caption { get; init; } = string.Empty;

    public List<int> StyleTagIds { get; init; } = [];
    public bool IsDraft { get; init; }

    public IEnumerable<ValidationResult> Validate(ValidationContext validationContext)
    {
        if (StartAt == default)
            yield return new ValidationResult("StartAt is required.", [nameof(StartAt)]);

        if (EndAt == default)
            yield return new ValidationResult("EndAt is required.", [nameof(EndAt)]);
        else if (StartAt != default && EndAt <= StartAt)
            yield return new ValidationResult("EndAt must be later than StartAt.", [nameof(EndAt)]);

        if (ProductIds is not null && ProductIds.Count != ProductIds.Distinct().Count())
            yield return new ValidationResult("ProductIds must not contain duplicates.", [nameof(ProductIds)]);

        if (StyleTagIds is not null && StyleTagIds.Count != StyleTagIds.Distinct().Count())
            yield return new ValidationResult("StyleTagIds must not contain duplicates.", [nameof(StyleTagIds)]);

        if (!IsDraft && string.IsNullOrWhiteSpace(Caption))
            yield return new ValidationResult("Vui lòng nhập chú thích chiến dịch trước khi thanh toán.", [nameof(Caption)]);

        if (!IsDraft || !string.IsNullOrWhiteSpace(ImageUrl))
        {
            if (!System.Text.RegularExpressions.Regex.IsMatch(ImageUrl ?? "", @"^/uploads/campaigns/[1-9][0-9]*/[a-f0-9]{32}\.(jpg|jpeg|png|webp)$") &&
                (!Uri.TryCreate(ImageUrl, UriKind.Absolute, out var imageUri) || imageUri.Scheme != Uri.UriSchemeHttps))
            {
                yield return new ValidationResult("Chọn ảnh tải lên hoặc URL HTTPS hợp lệ.", [nameof(ImageUrl)]);
            }
        }
    }
}
