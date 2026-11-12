namespace FashionAI.Core.Contracts.Admin;

public interface IAdminDashboardService
{
    Task<AdminDashboardOverviewDto> GetOverviewMetricsAsync(CancellationToken cancellationToken = default);

    Task<AdminChartSeriesDto> GetChartSeriesAsync(
        int? days = null,
        string? startDate = null,
        string? endDate = null,
        CancellationToken cancellationToken = default);

    Task<bool> IsAdminUserAsync(int userId, CancellationToken cancellationToken = default);
}

