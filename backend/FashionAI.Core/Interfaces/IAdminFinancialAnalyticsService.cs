using FashionAI.Core.DTOs.Admin.Financial;

namespace FashionAI.Core.Interfaces;

public interface IAdminFinancialAnalyticsService
{
    Task<AdminFinancialAnalyticsResponse> GetAsync(GetAdminFinancialAnalyticsRequest request, CancellationToken cancellationToken);
    Task<ExportAdminFinancialReportResponse> ExportAsync(ExportAdminFinancialReportRequest request, CancellationToken cancellationToken);
}
