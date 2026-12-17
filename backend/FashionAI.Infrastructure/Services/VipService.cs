using FashionAI.Core.DTOs.Vip;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Services;

public sealed class VipService(AppDbContext dbContext) : IVipService
{
    private static readonly List<VipPlanDto> CanonicalPlans =
    [
        new VipPlanDto
        {
            Id = 1,
            Code = "starter",
            Name = "Khởi đầu",
            Credits = 10,
            DurationDays = 30,
            Price = 29000,
            PerCreditNote = "2.900 ₫ / lượt",
            Detail = "Dành cho trải nghiệm AI đầu tiên",
            IsPopular = false
        },
        new VipPlanDto
        {
            Id = 2,
            Code = "inspiration",
            Name = "Cảm hứng",
            Credits = 30,
            DurationDays = 30,
            Price = 59000,
            PerCreditNote = "Tiết kiệm 33% / lượt",
            Detail = "Gói được yêu thích nhất",
            IsPopular = true
        },
        new VipPlanDto
        {
            Id = 3,
            Code = "creator",
            Name = "Tủ đồ sáng tạo",
            Credits = 80,
            DurationDays = 30,
            Price = 129000,
            PerCreditNote = "Chỉ 1.612 ₫ / lượt",
            Detail = "Cho những ngày luôn muốn làm mới",
            IsPopular = false
        }
    ];

    public async Task<IReadOnlyList<VipPlanDto>> GetPlansAsync(CancellationToken cancellationToken)
    {
        var dbPlans = await dbContext.VipPlans.AsNoTracking().ToListAsync(cancellationToken);
        return CanonicalPlans.Select(canonical =>
        {
            var dbPlan = dbPlans.FirstOrDefault(p =>
                p.Name.Equals(canonical.Name, StringComparison.OrdinalIgnoreCase) ||
                p.Name.Contains(canonical.Name, StringComparison.OrdinalIgnoreCase));
            if (dbPlan is not null)
            {
                return new VipPlanDto
                {
                    Id = dbPlan.Id,
                    Code = canonical.Code,
                    Name = dbPlan.Name,
                    Credits = dbPlan.CreditsPerPeriod > 0 ? dbPlan.CreditsPerPeriod : canonical.Credits,
                    DurationDays = dbPlan.DurationDays > 0 ? dbPlan.DurationDays : canonical.DurationDays,
                    Price = dbPlan.DemoPrice > 0 ? dbPlan.DemoPrice : canonical.Price,
                    PerCreditNote = canonical.PerCreditNote,
                    Detail = canonical.Detail,
                    IsPopular = canonical.IsPopular
                };
            }
            return canonical;
        }).ToList();
    }

    internal const string ReservedReason = "Đặt trước lượt AI Stylist";
    private const string UsedReason = "Sử dụng gợi ý AI Stylist";

    public async Task EnsureWelcomeQuotaAsync(int userId, CancellationToken cancellationToken)
    {
        await using var transaction = await dbContext.Database.BeginTransactionAsync(cancellationToken);
        await LockUserQuotaAsync(userId, cancellationToken);
        await EnsureWelcomeQuotaUnderLockAsync(userId, cancellationToken);
        await transaction.CommitAsync(cancellationToken);
    }

    public async Task<int?> TryReserveAiQuotaAsync(int userId, CancellationToken cancellationToken)
    {
        // The database lock spans the welcome grant, balance read and debit only.
        // Committing before returning ensures no transaction remains open during AI work.
        await using var transaction = await dbContext.Database.BeginTransactionAsync(cancellationToken);
        await LockUserQuotaAsync(userId, cancellationToken);
        await EnsureWelcomeQuotaUnderLockAsync(userId, cancellationToken);
        var balance = await dbContext.AiCreditTransactions.AsNoTracking()
            .Where(t => t.UserId == userId)
            .SumAsync(t => (int?)t.CreditChange, cancellationToken) ?? 0;
        if (balance <= 0)
        {
            await transaction.CommitAsync(cancellationToken);
            return null;
        }

        var reservation = new AiCreditTransaction
        {
            UserId = userId,
            CreditChange = -1,
            Reason = ReservedReason
        };
        dbContext.AiCreditTransactions.Add(reservation);
        await dbContext.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return reservation.Id;
    }

    public async Task FinalizeAiQuotaAsync(
        int userId, int reservationId, int requestId, CancellationToken cancellationToken)
    {
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(requestId);
        var updated = await dbContext.AiCreditTransactions
            .Where(t => t.Id == reservationId && t.UserId == userId &&
                        t.CreditChange == -1 && t.Reason == ReservedReason &&
                        dbContext.AiAnalysisRequests.Any(r => r.Id == requestId && r.UserId == userId))
            .ExecuteUpdateAsync(setters => setters
                .SetProperty(t => t.RequestId, requestId)
                .SetProperty(t => t.Reason, UsedReason), cancellationToken);
        if (updated == 0 && !await dbContext.AiCreditTransactions.AsNoTracking().AnyAsync(
                t => t.Id == reservationId && t.UserId == userId && t.CreditChange == -1 &&
                     t.Reason == UsedReason && t.RequestId == requestId, cancellationToken))
        {
            throw new InvalidOperationException("AI quota reservation or its analysis request is invalid.");
        }
    }

    public Task RefundAiQuotaAsync(int userId, int reservationId, CancellationToken cancellationToken) =>
        // Only the exact pending debit may be undone; repeats cannot create extra credits.
        dbContext.AiCreditTransactions
            .Where(t => t.Id == reservationId && t.UserId == userId &&
                        t.CreditChange == -1 && t.Reason == ReservedReason)
            .ExecuteDeleteAsync(cancellationToken);

    private Task LockUserQuotaAsync(int userId, CancellationToken cancellationToken)
    {
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(userId);
        var resource = $"FashionAI:AiQuota:{userId}";
        return dbContext.Database.ExecuteSqlInterpolatedAsync($"""
            DECLARE @result int;
            EXEC @result = sys.sp_getapplock
                @Resource = {resource}, @LockMode = 'Exclusive',
                @LockOwner = 'Transaction', @LockTimeout = 10000;
            IF @result < 0
                THROW 51000, 'Unable to acquire AI quota lock.', 1;
            """, cancellationToken);
    }

    private async Task EnsureWelcomeQuotaUnderLockAsync(int userId, CancellationToken cancellationToken)
    {
        var hasWelcomeBonus = await dbContext.AiCreditTransactions.AsNoTracking()
            .AnyAsync(t => t.UserId == userId &&
                (t.Reason.StartsWith("Tặng 2 lượt AI") || t.Reason.Contains("miễn phí")), cancellationToken);
        if (hasWelcomeBonus) return;

        dbContext.AiCreditTransactions.Add(new AiCreditTransaction
        {
            UserId = userId,
            CreditChange = 2,
            Reason = "Tặng 2 lượt AI miễn phí khi tạo tài khoản"
        });
        await dbContext.SaveChangesAsync(cancellationToken);
    }

    public async Task<UserAiQuotaDto> GetUserQuotaAsync(int userId, CancellationToken cancellationToken)
    {
        await EnsureWelcomeQuotaAsync(userId, cancellationToken);

        var now = DateTime.UtcNow;

        var activeSubscription = await dbContext.VipSubscriptions
            .AsNoTracking()
            .Include(s => s.Plan)
            .Where(s => s.UserId == userId && s.Status == "active" && s.EndsAt > now)
            .OrderByDescending(s => s.EndsAt)
            .FirstOrDefaultAsync(cancellationToken);

        var transactions = await dbContext.AiCreditTransactions
            .AsNoTracking()
            .Where(t => t.UserId == userId)
            .OrderByDescending(t => t.Id)
            .Take(10)
            .ToListAsync(cancellationToken);

        var creditSum = await dbContext.AiCreditTransactions
            .AsNoTracking()
            .Where(t => t.UserId == userId)
            .SumAsync(t => (int?)t.CreditChange, cancellationToken) ?? 0;

        var currentQuota = Math.Max(0, creditSum);

        return new UserAiQuotaDto
        {
            UserId = userId,
            QuotaBalance = currentQuota,
            IsVipActive = activeSubscription is not null,
            VipPlanName = activeSubscription?.Plan?.Name,
            VipEndsAt = activeSubscription?.EndsAt,
            RecentTransactions = transactions.Select(t => new AiCreditTransactionDto
            {
                Id = t.Id,
                CreditChange = t.CreditChange,
                Reason = t.Reason,
                CreatedAt = DateTime.UtcNow
            }).ToList()
        };
    }

    public async Task<ConfirmDemoPaymentResponse> ConfirmDemoPaymentAsync(
        int userId,
        ConfirmDemoPaymentRequest request,
        CancellationToken cancellationToken)
    {
        if (request.PaymentId == Guid.Empty)
            throw new ArgumentException("PaymentId is required.");
        await using var paymentTransaction = await dbContext.Database.BeginTransactionAsync(
            System.Data.IsolationLevel.Serializable, cancellationToken);
        var reference = $"[demo:{request.PaymentId:D}]";
        var existing = await dbContext.AiCreditTransactions.AsNoTracking()
            .Include(t => t.Subscription)
            .FirstOrDefaultAsync(t => t.UserId == userId && t.Reason.EndsWith(reference), cancellationToken);
        if (existing is not null)
        {
            var previousQuota = await GetUserQuotaAsync(userId, cancellationToken);
            await paymentTransaction.CommitAsync(cancellationToken);
            return new ConfirmDemoPaymentResponse
            {
                Message = "Giao dịch demo đã được xác nhận trước đó; không cộng lượt lần nữa.",
                AddedCredits = existing.CreditChange,
                NewQuotaBalance = previousQuota.QuotaBalance,
                SubscriptionId = existing.SubscriptionId ?? 0,
                VipEndsAt = existing.Subscription?.EndsAt ?? DateTime.UtcNow
            };
        }
        var packageId = request.PackageId.Trim().ToLowerInvariant();
        var canonical = CanonicalPlans.FirstOrDefault(p => p.Code.Equals(packageId, StringComparison.OrdinalIgnoreCase))
            ?? throw new ArgumentException("Invalid package.");

        // Find or create VipPlan entity in database
        var plan = await dbContext.VipPlans
            .FirstOrDefaultAsync(p => p.Name == canonical.Name, cancellationToken);

        if (plan is null)
        {
            plan = new VipPlan
            {
                Name = canonical.Name,
                CreditsPerPeriod = canonical.Credits,
                DurationDays = canonical.DurationDays,
                DemoPrice = canonical.Price
            };
            dbContext.VipPlans.Add(plan);
            await dbContext.SaveChangesAsync(cancellationToken);
        }

        var now = DateTime.UtcNow;
        var subscription = new VipSubscription
        {
            UserId = userId,
            PlanId = plan.Id,
            StartsAt = now,
            EndsAt = now.AddDays(plan.DurationDays),
            Status = "active"
        };
        dbContext.VipSubscriptions.Add(subscription);
        await dbContext.SaveChangesAsync(cancellationToken);

        var methodLabel = request.PaymentMethod switch
        {
            "momo" => "Ví MoMo",
            "zalopay" => "Ví ZaloPay",
            _ => "Mã QR"
        };

        var transaction = new AiCreditTransaction
        {
            UserId = userId,
            SubscriptionId = subscription.Id,
            CreditChange = canonical.Credits,
            Reason = $"Thanh toán Demo gói {canonical.Name} qua {methodLabel} {reference}"
        };
        dbContext.AiCreditTransactions.Add(transaction);
        await dbContext.SaveChangesAsync(cancellationToken);

        var updatedQuota = await GetUserQuotaAsync(userId, cancellationToken);
        await paymentTransaction.CommitAsync(cancellationToken);

        return new ConfirmDemoPaymentResponse
        {
            Success = true,
            Message = $"Thanh toán demo thành công. {canonical.Credits} lượt AI đã được cộng vào số dư tài khoản.",
            AddedCredits = canonical.Credits,
            NewQuotaBalance = updatedQuota.QuotaBalance,
            SubscriptionId = subscription.Id,
            VipEndsAt = subscription.EndsAt
        };
    }
}

