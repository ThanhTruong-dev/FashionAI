using FashionAI.Core.DTOs.Admin.Financial;

namespace FashionAI.Core.Interfaces;

public interface IAdminFinancialAnalyticsRepository
{
    Task<List<AdminFinancialDailyMetrics>> GetDailyMetricsAsync(DateTime fromUtc, DateTime toUtc, CancellationToken cancellationToken);
    Task<List<AdminMerchantAdMetrics>> GetTopMerchantMetricsAsync(DateTime fromUtc, DateTime toUtc, int limit, CancellationToken cancellationToken);
    Task<PagedResult<RevenueTransactionRowDto>> GetTransactionsAsync(
        DateTime fromUtc, DateTime toUtc, string revenueType, string? search, int page, int pageSize, CancellationToken cancellationToken);
    Task<List<RevenueTransactionRowDto>> GetAllTransactionsAsync(
        DateTime fromUtc, DateTime toUtc, string revenueType, string? search, CancellationToken cancellationToken);
}
