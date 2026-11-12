using FashionAI.Core.DTOs;
using FashionAI.Core.Interfaces;

namespace FashionAI.Infrastructure.Services;

public sealed class MasterDataService(IMasterDataRepository repository) : IMasterDataService
{
    private static readonly string[] GroupTypes = ["StyleTag", "Occasion", "ProductCategory"];
    private const int StyleDisplayNameMaxLength = 100;

    public async Task<MasterDataOperationResult<MasterDataListDto>> GetListAsync(MasterDataQueryDto query, CancellationToken cancellationToken)
    {
        var groupType = string.IsNullOrWhiteSpace(query.GroupType) ? null : NormalizeGroupType(query.GroupType);
        if (!string.IsNullOrWhiteSpace(query.GroupType) && groupType is null)
        {
            return Failure<MasterDataListDto>(400, "Nhóm dữ liệu không hợp lệ.", nameof(query.GroupType), "Chọn StyleTag, Occasion hoặc ProductCategory.");
        }

        var records = await repository.GetAllAsync(cancellationToken);
        IEnumerable<MasterDataDto> filtered = records;
        if (groupType is not null)
        {
            filtered = filtered.Where(item => item.GroupType == groupType);
        }

        if (!string.IsNullOrWhiteSpace(query.Keyword))
        {
            var keyword = query.Keyword.Trim();
            filtered = filtered.Where(item =>
                item.DisplayName.Contains(keyword, StringComparison.OrdinalIgnoreCase) ||
                item.Code.Contains(keyword, StringComparison.OrdinalIgnoreCase));
        }

        if (query.IsActive.HasValue)
        {
            filtered = filtered.Where(item => item.IsActive == query.IsActive.Value);
        }

        var ordered = filtered
            .OrderBy(item => item.GroupType)
            .ThenBy(item => item.DisplayOrder)
            .ThenBy(item => item.DisplayName, StringComparer.OrdinalIgnoreCase)
            .ToArray();
        var totalCount = ordered.Length;
        var totalPages = (int)Math.Ceiling(totalCount / (double)query.PageSize);
        var items = ordered.Skip((query.PageNumber - 1) * query.PageSize).Take(query.PageSize).ToArray();
        return Success(new MasterDataListDto
        {
            Items = items,
            TotalCount = totalCount,
            PageNumber = query.PageNumber,
            PageSize = query.PageSize,
            TotalPages = totalPages
        }, "Đã tải danh sách dữ liệu nền.");
    }

    public async Task<MasterDataOperationResult<MasterDataSummaryDto>> GetSummaryAsync(CancellationToken cancellationToken)
    {
        var records = await repository.GetAllAsync(cancellationToken);
        return Success(new MasterDataSummaryDto
        {
            StyleTags = BuildSummary("StyleTag", records),
            Occasions = BuildSummary("Occasion", records),
            ProductCategories = BuildSummary("ProductCategory", records)
        }, "Đã tải tổng quan dữ liệu nền.");
    }

    public async Task<MasterDataOperationResult<MasterDataDto>> GetByIdAsync(string groupType, int id, CancellationToken cancellationToken)
    {
        var normalizedGroupType = NormalizeGroupType(groupType);
        if (normalizedGroupType is null)
        {
            return Failure<MasterDataDto>(400, "Nhóm dữ liệu không hợp lệ.", nameof(groupType), "Chọn StyleTag, Occasion hoặc ProductCategory.");
        }

        var item = await repository.FindAsync(normalizedGroupType, id, cancellationToken);
        return item is null
            ? Failure<MasterDataDto>(404, "Không tìm thấy dữ liệu nền.")
            : Success(item, "Đã tải chi tiết dữ liệu nền.");
    }

    public async Task<MasterDataOperationResult<MasterDataDto>> CreateAsync(CreateMasterDataDto request, CancellationToken cancellationToken)
    {
        var groupType = NormalizeGroupType(request.GroupType);
        if (groupType is null)
        {
            return Failure<MasterDataDto>(400, "Nhóm dữ liệu không hợp lệ.", nameof(request.GroupType), "Chọn StyleTag, Occasion hoặc ProductCategory.");
        }

        var displayNameValidation = ValidateDisplayName(groupType, request.DisplayName, nameof(request.DisplayName));
        if (displayNameValidation is not null)
        {
            return displayNameValidation;
        }

        var code = request.Code.Trim().ToLowerInvariant();
        if (groupType == "Occasion" && code.Length > 24)
        {
            return Failure<MasterDataDto>(400, "Mã dịp quá dài.", nameof(request.Code), "Mã dịp tối đa 24 ký tự để lưu được trong hồ sơ thời trang.");
        }
        if (await repository.CodeExistsAsync(groupType, code, null, cancellationToken))
        {
            return Failure<MasterDataDto>(409, "Mã định danh đã tồn tại trong nhóm dữ liệu.", nameof(request.Code), "Hãy chọn Code khác.");
        }

        var writeResult = await repository.CreateAsync(request, code, DateTime.UtcNow, cancellationToken);
        if (writeResult == MasterDataWriteResult.Duplicate)
        {
            return Failure<MasterDataDto>(409, "Mã hoặc tên hiển thị đã tồn tại trong nhóm dữ liệu.", nameof(request.Code), "Hãy kiểm tra Code và tên hiển thị.");
        }

        var created = await repository.FindByCodeAsync(groupType, code, cancellationToken);
        return created is null
            ? Failure<MasterDataDto>(500, "Không thể tải dữ liệu vừa tạo.")
            : new MasterDataOperationResult<MasterDataDto>(201, created, "Đã tạo dữ liệu nền.");
    }

    public async Task<MasterDataOperationResult<MasterDataDto>> UpdateAsync(string groupType, int id, UpdateMasterDataDto request, CancellationToken cancellationToken)
    {
        var normalizedGroupType = NormalizeGroupType(groupType);
        if (normalizedGroupType is null)
        {
            return Failure<MasterDataDto>(400, "Nhóm dữ liệu không hợp lệ.", nameof(groupType), "Chọn StyleTag, Occasion hoặc ProductCategory.");
        }

        var displayNameValidation = ValidateDisplayName(normalizedGroupType, request.DisplayName, nameof(request.DisplayName));
        if (displayNameValidation is not null)
        {
            return displayNameValidation;
        }

        var existing = await repository.FindAsync(normalizedGroupType, id, cancellationToken);
        if (existing is null)
        {
            return Failure<MasterDataDto>(404, "Không tìm thấy dữ liệu nền.");
        }

        var code = request.Code.Trim().ToLowerInvariant();
        if (normalizedGroupType == "Occasion" && code.Length > 24)
        {
            return Failure<MasterDataDto>(400, "Mã dịp quá dài.", nameof(request.Code), "Mã dịp tối đa 24 ký tự để lưu được trong hồ sơ thời trang.");
        }
        if (!string.Equals(code, existing.Code, StringComparison.OrdinalIgnoreCase) &&
            normalizedGroupType == "Occasion" &&
            await repository.IsOccasionCodeInUseAsync(existing.Code, cancellationToken))
        {
            return Failure<MasterDataDto>(409, "Không thể đổi mã dịp đang được lưu trong hồ sơ thời trang.", nameof(request.Code), "Ngừng sử dụng mã cũ và tạo mã mới nếu cần.");
        }

        if (await repository.CodeExistsAsync(normalizedGroupType, code, id, cancellationToken))
        {
            return Failure<MasterDataDto>(409, "Mã định danh đã tồn tại trong nhóm dữ liệu.", nameof(request.Code), "Hãy chọn Code khác.");
        }

        var writeResult = await repository.UpdateAsync(normalizedGroupType, id, request, code, DateTime.UtcNow, cancellationToken);
        if (writeResult == MasterDataWriteResult.NotFound)
        {
            return Failure<MasterDataDto>(404, "Không tìm thấy dữ liệu nền.");
        }

        if (writeResult == MasterDataWriteResult.Duplicate)
        {
            return Failure<MasterDataDto>(409, "Mã hoặc tên hiển thị đã tồn tại trong nhóm dữ liệu.", nameof(request.Code), "Hãy kiểm tra Code và tên hiển thị.");
        }

        var updated = await repository.FindAsync(normalizedGroupType, id, cancellationToken);
        return updated is null ? Failure<MasterDataDto>(404, "Không tìm thấy dữ liệu nền.") : Success(updated, "Đã cập nhật dữ liệu nền.");
    }

    public async Task<MasterDataOperationResult<MasterDataDto>> UpdateStatusAsync(string groupType, int id, UpdateMasterDataStatusDto request, CancellationToken cancellationToken)
    {
        var normalizedGroupType = NormalizeGroupType(groupType);
        if (normalizedGroupType is null)
        {
            return Failure<MasterDataDto>(400, "Nhóm dữ liệu không hợp lệ.", nameof(groupType), "Chọn StyleTag, Occasion hoặc ProductCategory.");
        }

        var writeResult = await repository.SetStatusAsync(normalizedGroupType, id, request.IsActive, DateTime.UtcNow, cancellationToken);
        if (writeResult == MasterDataWriteResult.NotFound)
        {
            return Failure<MasterDataDto>(404, "Không tìm thấy dữ liệu nền.");
        }

        var item = await repository.FindAsync(normalizedGroupType, id, cancellationToken);
        return item is null ? Failure<MasterDataDto>(404, "Không tìm thấy dữ liệu nền.") : Success(item, request.IsActive ? "Đã kích hoạt dữ liệu nền." : "Đã ngừng sử dụng dữ liệu nền.");
    }

    public async Task<MasterDataOperationResult<IReadOnlyList<MasterDataOptionDto>>> GetActiveOptionsAsync(string groupType, CancellationToken cancellationToken)
    {
        var normalizedGroupType = NormalizeGroupType(groupType);
        if (normalizedGroupType is null)
        {
            return Failure<IReadOnlyList<MasterDataOptionDto>>(400, "Nhóm dữ liệu không hợp lệ.", nameof(groupType), "Chọn StyleTag, Occasion hoặc ProductCategory.");
        }

        var options = await repository.GetActiveOptionsAsync(normalizedGroupType, cancellationToken);
        return Success(options, "Đã tải các lựa chọn đang hoạt động.");
    }

    private static MasterDataGroupSummaryDto BuildSummary(string groupType, IReadOnlyCollection<MasterDataDto> records)
    {
        var group = records.Where(item => item.GroupType == groupType).ToArray();
        var activeCount = group.Count(item => item.IsActive);
        return new MasterDataGroupSummaryDto
        {
            GroupType = groupType,
            TotalCount = group.Length,
            ActiveCount = activeCount,
            InactiveCount = group.Length - activeCount
        };
    }

    private static string? NormalizeGroupType(string? groupType) =>
        GroupTypes.FirstOrDefault(group => string.Equals(group, groupType?.Trim(), StringComparison.OrdinalIgnoreCase));

    private static MasterDataOperationResult<MasterDataDto>? ValidateDisplayName(string groupType, string? displayName, string fieldName)
    {
        if (groupType == "StyleTag" && displayName?.Length > StyleDisplayNameMaxLength)
        {
            return Failure<MasterDataDto>(400, "Tên Style quá dài.", fieldName, "Tên Style tối đa 100 ký tự.");
        }

        return null;
    }

    private static MasterDataOperationResult<T> Success<T>(T data, string message) => new(200, data, message);

    private static MasterDataOperationResult<T> Failure<T>(int statusCode, string message, string? field = null, string? error = null) =>
        new(statusCode, default, message, field is null || error is null ? null : new Dictionary<string, string[]> { [field] = [error] });
}
