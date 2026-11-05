using FashionAI.Core.DTOs;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;

namespace FashionAI.Infrastructure.Services;

public sealed class FashionProfileService(IFashionProfileRepository repository) : IFashionProfileService
{
    private static readonly string[] SupportedStyles =
    ["Minimalist", "Smart Casual", "Streetwear", "Vintage", "Feminine", "Sporty", "Classic"];

    private static readonly string[] SupportedOccasions = ["Work", "Casual", "Event", "Travel"];

    public async Task<FashionProfileResult<FashionProfileDto>> GetAsync(Guid userId, CancellationToken cancellationToken)
    {
        var user = await repository.FindUserByPublicIdAsync(userId, cancellationToken);
        if (user is null)
        {
            return Failure<FashionProfileDto>(404, "Không tìm thấy tài khoản.");
        }

        var profile = await repository.FindByUserIdAsync(user.Id, cancellationToken);
        return profile is null
            ? Failure<FashionProfileDto>(404, "Bạn chưa thiết lập hồ sơ thời trang.")
            : Success(ToDto(profile, user.PublicId), "Đã tải hồ sơ thời trang.");
    }

    public async Task<FashionProfileResult<FashionProfileDto>> UpdateAsync(Guid userId, UpdateFashionProfileDto request, CancellationToken cancellationToken)
    {
        var styleNames = NormalizeChoices(request.FavoriteStyles, SupportedStyles, nameof(request.FavoriteStyles), out var styleError);
        if (styleError is not null)
        {
            return Failure<FashionProfileDto>(400, "Danh sách phong cách không hợp lệ.", nameof(request.FavoriteStyles), styleError);
        }

        var occasions = NormalizeChoices(request.PreferredOccasions, SupportedOccasions, nameof(request.PreferredOccasions), out var occasionError);
        if (occasionError is not null)
        {
            return Failure<FashionProfileDto>(400, "Danh sách mục đích sử dụng không hợp lệ.", nameof(request.PreferredOccasions), occasionError);
        }

        if (request.MaxBudget < request.MinBudget)
        {
            return Failure<FashionProfileDto>(400, "Ngân sách tối đa phải lớn hơn hoặc bằng ngân sách tối thiểu.", nameof(request.MaxBudget), "MaxBudget phải lớn hơn hoặc bằng MinBudget.");
        }

        var user = await repository.FindUserByPublicIdAsync(userId, cancellationToken);
        if (user is null)
        {
            return Failure<FashionProfileDto>(404, "Không tìm thấy tài khoản.");
        }

        var styles = await repository.GetActiveStylesByNamesAsync(styleNames, cancellationToken);
        if (styles.Count != styleNames.Count)
        {
            return Failure<FashionProfileDto>(500, "Danh mục phong cách chưa được cấu hình đầy đủ.");
        }

        var profile = await repository.FindByUserIdAsync(user.Id, cancellationToken) ?? new FashionProfile { UserId = user.Id };
        profile.Height = request.Height;
        profile.Weight = request.Weight;
        profile.BudgetMin = request.MinBudget;
        profile.BudgetMax = request.MaxBudget;
        profile.Occasion = string.Join(',', occasions);
        profile.LastUpdatedAt = DateTime.UtcNow;

        var savedProfile = await repository.SaveAsync(profile, styles, cancellationToken);
        return Success(ToDto(savedProfile, user.PublicId), "Đã lưu hồ sơ thời trang.");
    }

    public async Task<FashionProfileResult<FashionProfileSummaryDto>> GetSummaryAsync(Guid userId, CancellationToken cancellationToken)
    {
        var user = await repository.FindUserByPublicIdAsync(userId, cancellationToken);
        if (user is null)
        {
            return Failure<FashionProfileSummaryDto>(404, "Không tìm thấy tài khoản.");
        }

        var profile = await repository.FindByUserIdAsync(user.Id, cancellationToken);
        if (profile is null)
        {
            return Failure<FashionProfileSummaryDto>(404, "Bạn chưa thiết lập hồ sơ thời trang.");
        }

        var dto = ToDto(profile, user.PublicId);
        var completedSections = 0;
        if (dto.Height > 0 && dto.Weight > 0) completedSections++;
        if (dto.FavoriteStyles.Count > 0) completedSections++;
        if (dto.MaxBudget > 0 && dto.MaxBudget >= dto.MinBudget) completedSections++;
        if (dto.PreferredOccasions.Count > 0) completedSections++;

        return Success(new FashionProfileSummaryDto
        {
            Height = dto.Height,
            Weight = dto.Weight,
            FavoriteStyles = dto.FavoriteStyles,
            MinBudget = dto.MinBudget,
            MaxBudget = dto.MaxBudget,
            PreferredOccasions = dto.PreferredOccasions,
            ProfileCompletionPercentage = completedSections * 25
        }, "Đã tải tóm tắt hồ sơ thời trang.");
    }

    private static FashionProfileDto ToDto(FashionProfile profile, Guid publicUserId) => new()
    {
        FashionProfileId = profile.Id,
        UserId = publicUserId,
        Height = profile.Height,
        Weight = profile.Weight,
        FavoriteStyles = profile.Styles
            .Where(link => link.Style is not null)
            .Select(link => link.Style.Name)
            .OrderBy(name => Array.IndexOf(SupportedStyles, name))
            .ToArray(),
        MinBudget = profile.BudgetMin,
        MaxBudget = profile.BudgetMax,
        PreferredOccasions = ParseOccasions(profile.Occasion),
        LastUpdatedAt = profile.LastUpdatedAt
    };

    private static IReadOnlyList<string> ParseOccasions(string? value) =>
        string.IsNullOrWhiteSpace(value)
            ? []
            : value.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
                .Where(occasion => SupportedOccasions.Contains(occasion, StringComparer.OrdinalIgnoreCase))
                .Select(occasion => SupportedOccasions.First(item => string.Equals(item, occasion, StringComparison.OrdinalIgnoreCase)))
                .Distinct(StringComparer.OrdinalIgnoreCase)
                .OrderBy(occasion => Array.IndexOf(SupportedOccasions, occasion))
                .ToArray();

    private static IReadOnlyList<string> NormalizeChoices(
        IReadOnlyCollection<string>? values,
        IReadOnlyList<string> supportedValues,
        string fieldName,
        out string? error)
    {
        error = null;
        if (values is null)
        {
            error = "Trường này không được để trống.";
            return [];
        }

        var normalized = new List<string>();
        foreach (var value in values)
        {
            var canonical = supportedValues.FirstOrDefault(item => string.Equals(item, value?.Trim(), StringComparison.OrdinalIgnoreCase));
            if (canonical is null)
            {
                error = $"Có lựa chọn không được hỗ trợ trong {fieldName}.";
                return [];
            }

            if (normalized.Contains(canonical, StringComparer.OrdinalIgnoreCase))
            {
                error = "Danh sách không được chứa lựa chọn trùng lặp.";
                return [];
            }

            normalized.Add(canonical);
        }

        if (fieldName == nameof(UpdateFashionProfileDto.FavoriteStyles) && normalized.Count > 3)
        {
            error = "Chỉ được chọn tối đa 3 phong cách.";
        }

        if (fieldName == nameof(UpdateFashionProfileDto.PreferredOccasions) && normalized.Count == 0)
        {
            error = "Hãy chọn ít nhất một mục đích sử dụng.";
        }

        return normalized;
    }

    private static FashionProfileResult<T> Success<T>(T data, string message) => new(200, data, message);

    private static FashionProfileResult<T> Failure<T>(int statusCode, string message, string? field = null, string? error = null) =>
        new(statusCode, default, message, field is null || error is null ? null : new Dictionary<string, string[]> { [field] = [error] });
}
