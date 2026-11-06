using FashionAI.Core.DTOs.Admin;

namespace FashionAI.Core.Interfaces;

public interface IAdminReportService
{
    Task<PagedAdminReportsResponse> GetReportsAsync(
        int adminId,
        int page,
        int pageSize,
        string? status,
        CancellationToken cancellationToken);

    Task<AdminReportDto?> GetReportByIdAsync(int adminId, int reportId, CancellationToken cancellationToken);

    Task<AdminReportDto?> ResolveReportAsync(int adminId, int reportId, ResolveReportRequest request, CancellationToken cancellationToken);

    Task<AdminReportDto> CreateReportAsync(int userId, CreateReportRequest request, CancellationToken cancellationToken);
}

