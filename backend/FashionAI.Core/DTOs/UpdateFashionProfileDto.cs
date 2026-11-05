using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs;

public sealed class UpdateFashionProfileDto
{
    [Range(typeof(decimal), "50", "250")]
    public required decimal Height { get; init; }

    [Range(typeof(decimal), "10", "500")]
    public required decimal Weight { get; init; }

    [Required]
    [MaxLength(3)]
    public required List<string> FavoriteStyles { get; init; }

    [Range(typeof(decimal), "0", "1000000000")]
    public required decimal MinBudget { get; init; }

    [Range(typeof(decimal), "0", "1000000000")]
    public required decimal MaxBudget { get; init; }

    [Required]
    [MinLength(1)]
    [MaxLength(4)]
    public required List<string> PreferredOccasions { get; init; }
}
