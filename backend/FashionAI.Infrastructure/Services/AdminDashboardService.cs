using System.Globalization;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Services;

public class AdminDashboardService : IAdminDashboardService
{
    private readonly AppDbContext _dbContext;
    private readonly ILogger<AdminDashboardService> _logger;

    public AdminDashboardService(AppDbContext dbContext, ILogger<AdminDashboardService> logger)
    {
        _dbContext = dbContext;
        _logger = logger;
    }

    public async Task<bool> IsAdminUserAsync(int userId, CancellationToken cancellationToken = default)
    {
        if (userId <= 0) return false;

        return await _dbContext.UserRoles
            .AsNoTracking()
            .AnyAsync(ur => ur.UserId == userId && (ur.Role.Code == "admin" || ur.Role.Name == "Admin"), cancellationToken);
    }

    public async Task<AdminDashboardOverviewDto> GetOverviewMetricsAsync(CancellationToken cancellationToken = default)
    {
        var now = DateTime.UtcNow;
        var todayUtc = now.Date;
        var tomorrowUtc = todayUtc.AddDays(1);
        var sevenDaysStartUtc = todayUtc.AddDays(-6);
        var thirtyDaysStartUtc = todayUtc.AddDays(-29);

        _logger.LogInformation("Compiling Admin Dashboard overview metrics at {Time}.", now);

        // 1. User Metrics
        var accounts = _dbContext.CurrentAccounts();
        var totalUsers = await accounts.CountAsync(cancellationToken);
        var activeUsers = await accounts.CountAsync(u => u.Status == "active", cancellationToken);
        var recentAccounts = accounts.Where(u => u.CreatedAt >= thirtyDaysStartUtc && u.CreatedAt < tomorrowUtc);
        var newUsersToday = await recentAccounts.CountAsync(u => u.CreatedAt >= todayUtc, cancellationToken);
        var newUsersLast7Days = await recentAccounts.CountAsync(u => u.CreatedAt >= sevenDaysStartUtc, cancellationToken);
        var newUsersLast30Days = await recentAccounts.CountAsync(cancellationToken);

        // 2. Merchant Metrics
        var totalMerchants = await _dbContext.Merchants.CountAsync(cancellationToken);
        var merchantAccounts = await _dbContext.CountCurrentAccountsWithRoleAsync("Merchant", cancellationToken);
        var activeMerchants = await _dbContext.Merchants.CountAsync(
            m => m.Status == "active" || m.Status == "verified", cancellationToken);
        var pendingMerchants = await _dbContext.MerchantApplicationsAwaitingReview().CountAsync(cancellationToken);
        var suspendedMerchants = await _dbContext.Merchants.CountAsync(m => m.Status == "suspended", cancellationToken);

        // 3. Product Metrics (Internal SQL Server + External Marketplace)
        var internalTotal = await _dbContext.Products.CountAsync(cancellationToken);
        var internalActive = await _dbContext.Products.CountAsync(p => p.Status == "active" && p.IsAvailable, cancellationToken);

        var externalTotal = await _dbContext.ExternalProducts.CountAsync(cancellationToken);
        var externalActive = await _dbContext.ExternalProducts.CountAsync(p => p.Status == "active" && p.IsAvailable, cancellationToken);

        // 4. Community Metrics (Posts & Comments)
        var totalPosts = await _dbContext.Posts.CountAsync(cancellationToken);
        var totalComments = await _dbContext.Comments.CountAsync(cancellationToken);

        // 5. Moderation & Report Metrics
        var totalReports = await _dbContext.Reports.CountAsync(cancellationToken);
        var pendingReports = await _dbContext.Reports.CountAsync(r => r.Status == "pending", cancellationToken);
        var resolvedReports = await _dbContext.Reports.CountAsync(r => r.Status == "resolved", cancellationToken);
        var dismissedReports = await _dbContext.Reports.CountAsync(r => r.Status == "dismissed", cancellationToken);

        // 6. AI Service Metrics
        var totalAnalysisRequests = await _dbContext.AiAnalysisRequests.CountAsync(cancellationToken);
        var completedAnalysisRequests = await _dbContext.AiAnalysisRequests.CountAsync(r => r.Status == "completed", cancellationToken);
        var totalRecommendationRuns = await _dbContext.AiRecommendationRuns.CountAsync(cancellationToken);

        // 7. VIP Subscription Metrics
        var totalVipSubscriptions = await _dbContext.VipSubscriptions.CountAsync(cancellationToken);
        var activeVipSubscriptions = await _dbContext.VipSubscriptions.CountAsync(s => s.Status == "active" && s.EndsAt > now, cancellationToken);

        // 8. AI Credit Transactions
        var totalTransactions = await _dbContext.AiCreditTransactions.CountAsync(cancellationToken);
        var totalCreditsUsed = await _dbContext.AiCreditTransactions
            .Where(t => t.CreditChange < 0 && t.Reason != VipService.ReservedReason)
            .SumAsync(t => -(long)t.CreditChange, cancellationToken);

        // 9. Campaign Metrics
        var campaignCounts = await _dbContext.Campaigns.AsNoTracking()
            .Select(CampaignLifecycle.DisplayStatusAt(now))
            .GroupBy(status => status)
            .Select(group => new { Status = group.Key, Count = group.Count() })
            .ToDictionaryAsync(group => group.Status, group => group.Count, cancellationToken);

        return new AdminDashboardOverviewDto
        {
            Users = new UserMetricsDto
            {
                TotalUsers = totalUsers,
                ActiveUsers = activeUsers,
                NewUsersToday = newUsersToday,
                NewUsersLast7Days = newUsersLast7Days,
                NewUsersLast30Days = newUsersLast30Days
            },
            Merchants = new MerchantMetricsDto
            {
                TotalMerchants = totalMerchants,
                MerchantAccounts = merchantAccounts,
                ActiveMerchants = activeMerchants,
                PendingMerchants = pendingMerchants,
                SuspendedMerchants = suspendedMerchants
            },
            Products = new ProductMetricsDto
            {
                TotalProducts = internalTotal + externalTotal,
                ActiveSellingProducts = internalActive + externalActive,
                InternalProducts = internalTotal,
                InternalActiveSelling = internalActive,
                ExternalProducts = externalTotal,
                ExternalActiveSelling = externalActive
            },
            Community = new CommunityMetricsDto
            {
                TotalPosts = totalPosts,
                TotalComments = totalComments
            },
            Moderation = new ModerationMetricsDto
            {
                TotalReports = totalReports,
                PendingReports = pendingReports,
                ResolvedReports = resolvedReports,
                DismissedReports = dismissedReports
            },
            AiService = new AiMetricsDto
            {
                TotalAnalysisRequests = totalAnalysisRequests,
                CompletedAnalysisRequests = completedAnalysisRequests,
                TotalRecommendationRuns = totalRecommendationRuns
            },
            VipSubscriptions = new VipMetricsDto
            {
                ActiveSubscriptions = activeVipSubscriptions,
                TotalSubscriptions = totalVipSubscriptions
            },
            AiCredits = new AiCreditMetricsDto
            {
                TotalCreditsUsed = totalCreditsUsed,
                TotalTransactions = totalTransactions
            },
            Campaigns = new CampaignMetricsDto
            {
                TotalCampaigns = campaignCounts.Values.Sum(),
                DraftCampaigns = campaignCounts.GetValueOrDefault("draft"),
                PendingPaymentCampaigns = campaignCounts.GetValueOrDefault("pending_payment"),
                ActiveCampaigns = campaignCounts.GetValueOrDefault("active"),
                ScheduledCampaigns = campaignCounts.GetValueOrDefault("scheduled"),
                ExpiredCampaigns = campaignCounts.GetValueOrDefault("expired"),
                CompletedCampaigns = campaignCounts.GetValueOrDefault("completed"),
                CancelledCampaigns = campaignCounts.GetValueOrDefault("cancelled")
            },
            GeneratedAt = now
        };
    }

    public async Task<AdminChartSeriesDto> GetChartSeriesAsync(
        int? days = null,
        string? startDate = null,
        string? endDate = null,
        CancellationToken cancellationToken = default)
    {
        DateTime startDateUtc;
        DateTime endDateInclusiveUtc;

        if (!string.IsNullOrWhiteSpace(startDate) || !string.IsNullOrWhiteSpace(endDate))
        {
            if (string.IsNullOrWhiteSpace(startDate) || string.IsNullOrWhiteSpace(endDate))
            {
                throw new ArgumentException("Both start_date and end_date must be provided together.");
            }

            if (!DateTime.TryParseExact(startDate.Trim(), "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.AdjustToUniversal | DateTimeStyles.AssumeUniversal, out var parsedStart))
            {
                throw new ArgumentException("Invalid start_date format. Expected yyyy-MM-dd.");
            }

            if (!DateTime.TryParseExact(endDate.Trim(), "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.AdjustToUniversal | DateTimeStyles.AssumeUniversal, out var parsedEnd))
            {
                throw new ArgumentException("Invalid end_date format. Expected yyyy-MM-dd.");
            }

            if (parsedStart > parsedEnd)
            {
                throw new ArgumentException("start_date cannot be greater than end_date.");
            }

            if ((parsedEnd - parsedStart).TotalDays > 90)
            {
                throw new ArgumentException("Date range cannot exceed 90 days.");
            }

            startDateUtc = parsedStart.Date;
            endDateInclusiveUtc = parsedEnd.Date;
        }
        else
        {
            var periodDays = days.GetValueOrDefault(7);
            if (periodDays is < 1 or > 90)
            {
                throw new ArgumentOutOfRangeException(nameof(days), "Days period must be between 1 and 90.");
            }

            var today = DateTime.UtcNow.Date;
            startDateUtc = today.AddDays(-(periodDays - 1));
            endDateInclusiveUtc = today;
        }

        var endDateExclusiveUtc = endDateInclusiveUtc.AddDays(1);

        _logger.LogInformation("Querying Admin Dashboard chart series from {Start} to {End}.",
            startDateUtc.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture),
            endDateInclusiveUtc.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture));

        // Group counts by calendar date (T-SQL CONVERT(date, ...))
        var userCounts = await _dbContext.CurrentAccounts()
            .Where(u => u.CreatedAt >= startDateUtc && u.CreatedAt < endDateExclusiveUtc)
            .GroupBy(u => u.CreatedAt.Date)
            .Select(g => new { Date = g.Key, Count = g.Count() })
            .ToDictionaryAsync(x => x.Date, x => x.Count, cancellationToken);

        var postCounts = await _dbContext.Posts.AsNoTracking()
            .Where(p => p.CreatedAt >= startDateUtc && p.CreatedAt < endDateExclusiveUtc)
            .GroupBy(p => p.CreatedAt.Date)
            .Select(g => new { Date = g.Key, Count = g.Count() })
            .ToDictionaryAsync(x => x.Date, x => x.Count, cancellationToken);

        var aiCounts = await _dbContext.AiAnalysisRequests.AsNoTracking()
            .Where(a => a.CreatedAt >= startDateUtc && a.CreatedAt < endDateExclusiveUtc)
            .GroupBy(a => a.CreatedAt.Date)
            .Select(g => new { Date = g.Key, Count = g.Count() })
            .ToDictionaryAsync(x => x.Date, x => x.Count, cancellationToken);

        var runCounts = await _dbContext.AiRecommendationRuns.AsNoTracking()
            .Where(r => r.CreatedAt >= startDateUtc && r.CreatedAt < endDateExclusiveUtc)
            .GroupBy(r => r.CreatedAt.Date)
            .Select(g => new { Date = g.Key, Count = g.Count() })
            .ToDictionaryAsync(x => x.Date, x => x.Count, cancellationToken);

        var campCounts = await _dbContext.Campaigns.AsNoTracking()
            .Where(c => c.StartAt >= startDateUtc && c.StartAt < endDateExclusiveUtc)
            .GroupBy(c => c.StartAt.Date)
            .Select(g => new { Date = g.Key, Count = g.Count() })
            .ToDictionaryAsync(x => x.Date, x => x.Count, cancellationToken);

        // Build continuous daily sequence filling 0 for days without data
        var dailyList = new List<DailyMetricPointDto>();
        int totalUsers = 0;
        int totalPosts = 0;
        int totalAi = 0;
        int totalRuns = 0;
        int totalCampaigns = 0;

        for (var cur = startDateUtc; cur <= endDateInclusiveUtc; cur = cur.AddDays(1))
        {
            var dateKey = cur.Date;
            var dateString = cur.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture);

            var u = userCounts.TryGetValue(dateKey, out var uc) ? uc : 0;
            var p = postCounts.TryGetValue(dateKey, out var pc) ? pc : 0;
            var a = aiCounts.TryGetValue(dateKey, out var ac) ? ac : 0;
            var r = runCounts.TryGetValue(dateKey, out var rc) ? rc : 0;
            var c = campCounts.TryGetValue(dateKey, out var cc) ? cc : 0;

            totalUsers += u;
            totalPosts += p;
            totalAi += a;
            totalRuns += r;
            totalCampaigns += c;

            dailyList.Add(new DailyMetricPointDto
            {
                Date = dateString,
                NewUsers = u,
                NewPosts = p,
                AiAnalyses = a,
                RecommendationRuns = r,
                NewCampaigns = c
            });
        }

        return new AdminChartSeriesDto
        {
            PeriodDays = dailyList.Count,
            StartDate = startDateUtc.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture),
            EndDate = endDateInclusiveUtc.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture),
            DailySeries = dailyList,
            Totals = new ChartTotalsDto
            {
                TotalNewUsers = totalUsers,
                TotalNewPosts = totalPosts,
                TotalAiAnalyses = totalAi,
                TotalRecommendationRuns = totalRuns,
                TotalNewCampaigns = totalCampaigns
            }
        };
    }
}

