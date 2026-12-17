using FashionAI.Core.DTOs.Admin.Financial;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Repositories;

public sealed class AdminFinancialAnalyticsRepository(AppDbContext dbContext) : IAdminFinancialAnalyticsRepository
{
    public async Task<List<AdminFinancialDailyMetrics>> GetDailyMetricsAsync(
        DateTime fromUtc,
        DateTime toUtc,
        CancellationToken cancellationToken)
    {
        var impressions = await dbContext.CampaignImpressions.AsNoTracking()
            .Where(item => item.OccurredAt >= fromUtc && item.OccurredAt < toUtc)
            .GroupBy(item => new { item.OccurredAt.Year, item.OccurredAt.Month, item.OccurredAt.Day })
            .Select(group => new { group.Key.Year, group.Key.Month, group.Key.Day, Count = group.LongCount() })
            .ToListAsync(cancellationToken);

        var clicks = await dbContext.CampaignClicks.AsNoTracking()
            .Where(item => item.OccurredAt >= fromUtc && item.OccurredAt < toUtc)
            .Select(item => new
            {
                item.OccurredAt.Year,
                item.OccurredAt.Month,
                item.OccurredAt.Day
            })
            .ToListAsync(cancellationToken);

        var paidOrders = await dbContext.PaymentOrders.AsNoTracking()
            .Where(order => order.Status == "Paid" && (order.PaidAt ?? order.CreatedAt) >= fromUtc && (order.PaidAt ?? order.CreatedAt) < toUtc)
            .Select(order => new
            {
                Timestamp = order.PaidAt ?? order.CreatedAt,
                order.Amount,
                order.PackageCode
            })
            .ToListAsync(cancellationToken);

        var daily = new Dictionary<DateTime, AdminFinancialDailyMetrics>();
        foreach (var item in impressions)
        {
            var date = new DateTime(item.Year, item.Month, item.Day, 0, 0, 0, DateTimeKind.Utc);
            daily[date] = new AdminFinancialDailyMetrics { PeriodStartUtc = date, ImpressionsCount = item.Count };
        }

        foreach (var group in clicks.GroupBy(c => new DateTime(c.Year, c.Month, c.Day, 0, 0, 0, DateTimeKind.Utc)))
        {
            var date = group.Key;
            daily.TryGetValue(date, out var previous);
            var clickCount = group.LongCount();
            daily[date] = new AdminFinancialDailyMetrics
            {
                PeriodStartUtc = date,
                ImpressionsCount = previous?.ImpressionsCount ?? 0,
                PpcClicksCount = clickCount,
                AdvertisingRevenueVnd = previous?.AdvertisingRevenueVnd ?? 0m,
                VipRevenueVnd = previous?.VipRevenueVnd ?? 0m,
                PaidVipOrderCount = previous?.PaidVipOrderCount ?? 0
            };
        }

        foreach (var group in paidOrders.GroupBy(o => new DateTime(o.Timestamp.Year, o.Timestamp.Month, o.Timestamp.Day, 0, 0, 0, DateTimeKind.Utc)))
        {
            var date = group.Key;
            daily.TryGetValue(date, out var previous);
            var vipRevenue = 0m;
            var advertisingRevenue = 0m;
            var paidVipOrderCount = 0L;
            foreach (var order in group)
            {
                if (order.PackageCode.StartsWith("campaign:", StringComparison.OrdinalIgnoreCase))
                {
                    advertisingRevenue += order.Amount;
                }
                else
                {
                    vipRevenue += order.Amount;
                    paidVipOrderCount++;
                }
            }

            daily[date] = new AdminFinancialDailyMetrics
            {
                PeriodStartUtc = date,
                ImpressionsCount = previous?.ImpressionsCount ?? 0,
                PpcClicksCount = previous?.PpcClicksCount ?? 0,
                AdvertisingRevenueVnd = advertisingRevenue,
                VipRevenueVnd = vipRevenue,
                PaidVipOrderCount = paidVipOrderCount
            };
        }

        return daily.Values.OrderBy(item => item.PeriodStartUtc).ToList();
    }

    public async Task<PagedResult<RevenueTransactionRowDto>> GetTransactionsAsync(
        DateTime fromUtc,
        DateTime toUtc,
        string revenueType,
        string? search,
        int page,
        int pageSize,
        CancellationToken cancellationToken)
    {
        var safePage = Math.Max(1, page);
        var safePageSize = Math.Clamp(pageSize, 1, 100);

        var orders = FilterTransactions(fromUtc, toUtc, revenueType, search);
        var total = await orders.CountAsync(cancellationToken);
        var offset = (safePage - 1L) * safePageSize;
        var rows = offset < total
            ? await LoadTransactionsAsync(orders.Skip((int)offset).Take(safePageSize), cancellationToken)
            : [];

        return new PagedResult<RevenueTransactionRowDto>
        {
            Page = safePage,
            PageSize = safePageSize,
            TotalCount = total,
            Items = rows
        };
    }

    public Task<List<RevenueTransactionRowDto>> GetAllTransactionsAsync(
        DateTime fromUtc,
        DateTime toUtc,
        string revenueType,
        string? search,
        CancellationToken cancellationToken) =>
        LoadTransactionsAsync(FilterTransactions(fromUtc, toUtc, revenueType, search), cancellationToken);

    private IOrderedQueryable<PaymentOrder> FilterTransactions(DateTime fromUtc, DateTime toUtc, string revenueType, string? search)
    {
        var orders = dbContext.PaymentOrders.AsNoTracking()
            .Where(order => (order.PaidAt ?? order.CreatedAt) >= fromUtc && (order.PaidAt ?? order.CreatedAt) < toUtc);

        orders = revenueType.ToLowerInvariant() switch
        {
            "advertising" => orders.Where(order => order.PackageCode.ToLower().StartsWith("campaign:")),
            "vip" => orders.Where(order => !order.PackageCode.ToLower().StartsWith("campaign:")),
            _ => orders
        };

        var term = search?.Trim().ToLowerInvariant();
        if (!string.IsNullOrEmpty(term))
        {
            orders = orders.Where(order => order.Code.ToLower().Contains(term)
                || order.User.Username.ToLower().Contains(term)
                || order.User.Email.ToLower().Contains(term)
                || dbContext.UserProfiles.Any(profile =>
                    profile.UserId == order.UserId && profile.DisplayName.ToLower().Contains(term)));
        }

        return orders.OrderByDescending(order => order.PaidAt ?? order.CreatedAt).ThenByDescending(order => order.Code);
    }

    private async Task<List<RevenueTransactionRowDto>> LoadTransactionsAsync(
        IQueryable<PaymentOrder> orders,
        CancellationToken cancellationToken)
    {
        var rawOrders = await orders
            .Select(order => new
            {
                order.Code,
                order.PackageCode,
                PayerName = dbContext.UserProfiles.Where(p => p.UserId == order.UserId).Select(p => p.DisplayName).FirstOrDefault()
                    ?? order.User.Username,
                order.Amount,
                order.BankCode,
                order.Status,
                Timestamp = order.PaidAt ?? order.CreatedAt
            })
            .ToListAsync(cancellationToken);

        return rawOrders.Select(order =>
        {
            var isCampaign = order.PackageCode.StartsWith("campaign:", StringComparison.OrdinalIgnoreCase);
            int? parsedCampaignId = isCampaign && int.TryParse(order.PackageCode["campaign:".Length..], out var cid) ? cid : null;
            return new RevenueTransactionRowDto
            {
                TransactionCode = order.Code,
                RevenueType = isCampaign ? "advertising" : "vip",
                PayerName = order.PayerName,
                PayerRole = isCampaign ? "Merchant" : "Shopper",
                AmountVnd = order.Amount,
                PaymentMethod = $"SePay VietQR ({order.BankCode})",
                Status = order.Status.ToLowerInvariant(),
                CreatedAtUtc = new DateTimeOffset(DateTime.SpecifyKind(order.Timestamp, DateTimeKind.Utc)),
                CampaignId = parsedCampaignId
            };
        }).ToList();
    }

    public async Task<List<AdminMerchantAdMetrics>> GetTopMerchantMetricsAsync(
        DateTime fromUtc,
        DateTime toUtc,
        int limit,
        CancellationToken cancellationToken)
    {
        var campaignTotals = await dbContext.Campaigns.AsNoTracking()
            .Where(campaign => campaign.StartAt < toUtc && campaign.EndAt >= fromUtc)
            .GroupBy(campaign => new { campaign.MerchantId, campaign.Merchant.ShopName })
            .Select(group => new
            {
                group.Key.MerchantId,
                MerchantName = group.Key.ShopName,
                CampaignBudgetTotalVnd = group.Sum(campaign => campaign.MaxBudget),
                CampaignCount = group.Count()
            })
            .ToListAsync(cancellationToken);

        var clickTotals = await dbContext.CampaignClicks.AsNoTracking()
            .Where(click => click.OccurredAt >= fromUtc && click.OccurredAt < toUtc)
            .GroupBy(click => click.Campaign.MerchantId)
            .Select(group => new { MerchantId = group.Key, Count = group.LongCount() })
            .ToDictionaryAsync(item => item.MerchantId, item => item.Count, cancellationToken);

        return campaignTotals
            .Select(item => new AdminMerchantAdMetrics
            {
                MerchantId = item.MerchantId,
                MerchantName = item.MerchantName,
                CampaignBudgetTotalVnd = item.CampaignBudgetTotalVnd,
                CampaignCount = item.CampaignCount,
                PpcClicksCount = clickTotals.GetValueOrDefault(item.MerchantId)
            })
            .OrderByDescending(item => item.CampaignBudgetTotalVnd)
            .ThenByDescending(item => item.PpcClicksCount)
            .Take(limit)
            .ToList();
    }
}
