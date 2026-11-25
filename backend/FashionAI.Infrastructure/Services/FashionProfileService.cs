using FashionAI.Core.DTOs;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;

namespace FashionAI.Infrastructure.Services;

public sealed class FashionProfileService(IFashionProfileRepository repository) : IFashionProfileService
{
    public async Task<FashionProfileResult<FashionProfileDto>> GetAsync(Guid userId, CancellationToken cancellationToken)
    {
        var user = await repository.FindUserByPublicIdAsync(userId, cancellationToken);
        if (user is null)
        {
            return Failure<FashionProfileDto>(404, "Không tìm thấy tài khoản.");
        }

        var profile = await repository.FindByUserIdAsync(user.Id, cancellationToken);
        return profile is null
            ? new FashionProfileResult<FashionProfileDto>(200, null, "Bạn chưa thiết lập hồ sơ thời trang.")
            : Success(ToDto(profile, user.PublicId), "Đã tải hồ sơ thời trang.");
    }

    public async Task<FashionProfileResult<FashionProfileDto>> UpdateAsync(Guid userId, UpdateFashionProfileDto request, CancellationToken cancellationToken)
    {
        var styleNames = NormalizeChoices(request.FavoriteStyles, out var styleError);
        if (styleError is not null)
        {
            return Failure<FashionProfileDto>(400, "Danh sách phong cách không hợp lệ.", nameof(request.FavoriteStyles), styleError);
        }
        if (styleNames.Count > 3)
        {
            return Failure<FashionProfileDto>(400, "Chỉ được chọn tối đa 3 phong cách.", nameof(request.FavoriteStyles), "Hãy bỏ bớt lựa chọn.");
        }

        var occasionValues = NormalizeChoices(request.PreferredOccasions, out var occasionError);
        if (occasionError is not null)
        {
            return Failure<FashionProfileDto>(400, "Danh sách mục đích sử dụng không hợp lệ.", nameof(request.PreferredOccasions), occasionError);
        }
        if (occasionValues.Count == 0)
        {
            return Failure<FashionProfileDto>(400, "Hãy chọn ít nhất một mục đích sử dụng.", nameof(request.PreferredOccasions), "Danh sách không được để trống.");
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
            return Failure<FashionProfileDto>(400, "Có phong cách không tồn tại hoặc đã ngừng sử dụng.", nameof(request.FavoriteStyles), "Chỉ chọn phong cách đang hoạt động.");
        }
        var occasions = await repository.GetActiveOccasionsAsync(occasionValues, cancellationToken);
        if (occasions.Count != occasionValues.Count)
        {
            return Failure<FashionProfileDto>(400, "Có dịp sử dụng không tồn tại hoặc đã ngừng sử dụng.", nameof(request.PreferredOccasions), "Chỉ chọn dịp đang hoạt động.");
        }

        var profile = await repository.FindByUserIdAsync(user.Id, cancellationToken) ?? new FashionProfile { UserId = user.Id };
        profile.Height = request.Height;
        profile.Weight = request.Weight;
        profile.BudgetMin = request.MinBudget;
        profile.BudgetMax = request.MaxBudget;
        profile.Occasion = string.Join(',', occasions.OrderBy(occasion => occasion.DisplayOrder).Select(occasion => occasion.Code));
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
            .OrderBy(link => link.Style.DisplayOrder)
            .ThenBy(link => link.Style.Name, StringComparer.OrdinalIgnoreCase)
            .Select(link => link.Style.Name)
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
                .Distinct(StringComparer.OrdinalIgnoreCase)
                .ToArray();

    private static IReadOnlyList<string> NormalizeChoices(IReadOnlyCollection<string>? values, out string? error)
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
            var normalizedValue = value?.Trim();
            if (string.IsNullOrWhiteSpace(normalizedValue))
            {
                error = "Lựa chọn không được để trống.";
                return [];
            }

            if (normalized.Contains(normalizedValue, StringComparer.OrdinalIgnoreCase))
            {
                error = "Danh sách không được chứa lựa chọn trùng lặp.";
                return [];
            }

            normalized.Add(normalizedValue);
        }

        return normalized;
    }

    private static FashionProfileResult<T> Success<T>(T data, string message) => new(200, data, message);

    private static FashionProfileResult<T> Failure<T>(int statusCode, string message, string? field = null, string? error = null) =>
        new(statusCode, default, message, field is null || error is null ? null : new Dictionary<string, string[]> { [field] = [error] });
}
