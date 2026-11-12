using FashionAI.Core.DTOs.Analytics;

namespace FashionAI.Core.Interfaces;

public interface IMerchantMarketingAnalyticsService
{
    Task<MerchantMarketingAnalyticsResponse?> GetAsync(int userId, GetMerchantMarketingAnalyticsRequest request, CancellationToken cancellationToken);
    Task<ExportMerchantMarketingReportResponse?> ExportAsync(int userId, ExportMerchantMarketingReportRequest request, CancellationToken cancellationToken);
}
