using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using FashionAI.Core.DTOs.Campaigns;
using FashionAI.Core.DTOs.Vip;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;

namespace FashionAI.Infrastructure.Services;

public sealed partial class SePayPaymentService(AppDbContext db, IVipService vip, IOptions<SePayOptions> options) : IPaymentService
{
    private const string CampaignConflictOutcome = "CampaignConflict";
    private SePayOptions Settings => options.Value;

    public bool AuthenticateWebhook(string authorization)
    {
        var key = Settings.WebhookApiKey;
        if (string.IsNullOrWhiteSpace(key) || key.Length < 32) return false;
        var expected = SHA256.HashData(Encoding.UTF8.GetBytes("Apikey " + key));
        var actual = SHA256.HashData(Encoding.UTF8.GetBytes(authorization));
        return CryptographicOperations.FixedTimeEquals(expected, actual);
    }

    private void RequireConfiguration()
    {
        if (string.IsNullOrWhiteSpace(Settings.BankCode) ||
            string.IsNullOrWhiteSpace(Settings.AccountNumber) ||
            string.IsNullOrWhiteSpace(Settings.AccountName) ||
            Settings.WebhookApiKey.Length < 32 || Settings.Mode is not ("test" or "live"))
            throw new PaymentException(503, "Thanh toán chưa được cấu hình. Vui lòng liên hệ quản trị viên.");
    }

    public async Task<PaymentOrderDto> CreateAsync(int userId, CreatePaymentRequest request, CancellationToken ct)
    {
        RequireConfiguration();
        if (request.RequestId == Guid.Empty)
            throw new PaymentException(400, "Mã yêu cầu thanh toán không hợp lệ.");
        await using var transaction = await db.Database.BeginTransactionAsync(ct);
        await AcquireLockAsync("FashionAI:payment-create", ct);
        var existing = await db.PaymentOrders.SingleOrDefaultAsync(x => x.Id == request.RequestId, ct);
        if (existing is not null)
        {
            if (existing.UserId != userId || existing.PackageCode != request.PackageCode || existing.Mode != Settings.Mode)
                throw new PaymentException(409, "Mã yêu cầu đã được sử dụng. Vui lòng tạo đơn mới.");
            await transaction.CommitAsync(ct);
            return ToDto(existing);
        }
        var selected = (await vip.GetPlansAsync(ct)).SingleOrDefault(x => x.Code == request.PackageCode)
            ?? throw new PaymentException(400, "Gói lượt AI không hợp lệ.");
        if (selected.Price <= 0 || selected.Price != decimal.Truncate(selected.Price) || selected.Credits <= 0 || selected.DurationDays <= 0)
            throw new PaymentException(503, "Gói lượt AI chưa được cấu hình hợp lệ.");
        var plan = await db.VipPlans.SingleOrDefaultAsync(x => x.Name == selected.Name, ct);
        if (plan is null)
        {
            plan = new VipPlan { Name = selected.Name, CreditsPerPeriod = selected.Credits,
                DurationDays = selected.DurationDays, DemoPrice = selected.Price };
            db.VipPlans.Add(plan);
            await db.SaveChangesAsync(ct);
        }
        var now = DateTime.UtcNow;
        var order = new PaymentOrder
        {
            Id = request.RequestId, Code = "FA" + request.RequestId.ToString("N").ToUpperInvariant(),
            UserId = userId, PlanId = plan.Id, PackageCode = selected.Code, PlanName = selected.Name,
            Amount = selected.Price, Credits = selected.Credits, DurationDays = selected.DurationDays,
            Mode = Settings.Mode, BankCode = Settings.BankCode, AccountNumber = Settings.AccountNumber,
            AccountName = Settings.AccountName, CreatedAt = now, ExpiresAt = now.AddMinutes(30)
        };
        db.PaymentOrders.Add(order);
        await db.SaveChangesAsync(ct);
        await transaction.CommitAsync(ct);
        return ToDto(order);
    }

    public async Task<PaymentOrderDto> CreateCampaignPaymentAsync(int userId, int campaignId, Guid requestId, CancellationToken ct)
    {
        RequireConfiguration();
        if (requestId == Guid.Empty)
            throw new PaymentException(400, "Mã yêu cầu thanh toán không hợp lệ.");

        var packageCode = $"campaign:{campaignId}";
        await using var transaction = await db.Database.BeginTransactionAsync(ct);
        await AcquireLockAsync("FashionAI:payment-create", ct);

        var merchant = await db.Merchants.AsNoTracking()
            .Where(m => m.OwnerUserId == userId)
            .Select(m => new { m.Id, m.Status })
            .SingleOrDefaultAsync(ct);
        if (merchant is null)
            throw new PaymentException(403, "Tài khoản không có hồ sơ nhà bán hàng hợp lệ.");
        if (!string.Equals(merchant.Status, "verified", StringComparison.OrdinalIgnoreCase) &&
            !string.Equals(merchant.Status, "active", StringComparison.OrdinalIgnoreCase))
            throw new PaymentException(403, "Hồ sơ nhà bán hàng của bạn đang chờ Admin xét duyệt. Bạn chưa thể thanh toán chiến dịch cho đến khi được phê duyệt.");
        await CampaignProductAvailability.LockMerchantAsync(db, merchant.Id, ct);

        var now = DateTime.UtcNow;
        var existing = await db.PaymentOrders.SingleOrDefaultAsync(x => x.Id == requestId, ct);
        if (existing is not null)
        {
            if (existing.UserId != userId || existing.PackageCode != packageCode || existing.Mode != Settings.Mode)
                throw new PaymentException(409, "Mã yêu cầu đã được sử dụng. Vui lòng tạo đơn mới.");
            if (existing.Status != "Pending" || existing.ExpiresAt <= now)
            {
                await ThrowIfCampaignActivationConflictedAsync(existing, ct);
                await transaction.CommitAsync(ct);
                return ToDto(existing);
            }
        }

        var campaign = await db.Campaigns.SingleOrDefaultAsync(c => c.Id == campaignId && c.MerchantId == merchant.Id, ct)
            ?? throw new PaymentException(404, "Không tìm thấy chiến dịch hoặc bạn không có quyền thanh toán.");

        if (string.Equals(campaign.Status, "active", StringComparison.OrdinalIgnoreCase))
            throw new PaymentException(409, "Chiến dịch này đã được thanh toán và đang chạy.");

        if (campaign.Status is not ("draft" or "pending_payment" or "pending_review"))
            throw new PaymentException(409, "Trạng thái chiến dịch hiện không thể thanh toán.");
        if (campaign.EndAt <= now)
            throw new PaymentException(409, "Chiến dịch đã hết hạn. Vui lòng tạo chiến dịch với thời gian chạy mới.");
        if (await HasCampaignProductConflictAsync(campaign, now, includePaymentReservations: true, ct))
            throw new PaymentException(409, CampaignProductAvailability.ConflictMessage);

        if (existing is not null)
        {
            await transaction.CommitAsync(ct);
            return ToDto(existing);
        }

        if (string.IsNullOrWhiteSpace(campaign.Caption) || string.IsNullOrWhiteSpace(campaign.ImageUrl))
            throw new PaymentException(400, "Chiến dịch cần có ảnh và chú thích trước khi thanh toán.");

        var pricing = CampaignPricing.Calculate(campaign.StartAt, campaign.EndAt, campaign.BoostTier);
        campaign.MaxBudget = pricing.TotalAmountVnd;
        campaign.BoostTier = pricing.NormalizedTier;
        campaign.Status = "pending_payment";

        const string systemPlanName = "Merchant Campaign Boost";
        var plan = await db.VipPlans.SingleOrDefaultAsync(x => x.Name == systemPlanName, ct);
        if (plan is null)
        {
            plan = new VipPlan
            {
                Name = systemPlanName,
                CreditsPerPeriod = 0,
                DurationDays = 1,
                DemoPrice = CampaignPricing.StandardDailyRateVnd
            };
            db.VipPlans.Add(plan);
            await db.SaveChangesAsync(ct);
        }

        var planLabel = $"Quảng cáo: {campaign.Name} ({pricing.NormalizedTier} · {pricing.Days} ngày)";
        if (planLabel.Length > 100) planLabel = planLabel[..100];

        var order = new PaymentOrder
        {
            Id = requestId,
            Code = "FA" + requestId.ToString("N").ToUpperInvariant(),
            UserId = userId,
            PlanId = plan.Id,
            PackageCode = packageCode,
            PlanName = planLabel,
            Amount = pricing.TotalAmountVnd,
            Credits = 0,
            DurationDays = pricing.Days,
            Mode = Settings.Mode,
            BankCode = Settings.BankCode,
            AccountNumber = Settings.AccountNumber,
            AccountName = Settings.AccountName,
            CreatedAt = now,
            ExpiresAt = now.AddMinutes(CampaignProductAvailability.PaymentWindowMinutes)
        };
        db.PaymentOrders.Add(order);
        await db.SaveChangesAsync(ct);
        await transaction.CommitAsync(ct);
        return ToDto(order);
    }

    public async Task<PaymentOrderDto> GetAsync(int userId, Guid id, CancellationToken ct)
    {
        var order = await db.PaymentOrders.AsNoTracking().SingleOrDefaultAsync(x => x.Id == id && x.UserId == userId, ct)
            ?? throw new PaymentException(404, "Không tìm thấy đơn thanh toán.");
        await ThrowIfCampaignActivationConflictedAsync(order, ct);
        return ToDto(order);
    }

    private async Task ThrowIfCampaignActivationConflictedAsync(PaymentOrder order, CancellationToken ct)
    {
        if (order.Status == "Paid" && order.PackageCode.StartsWith("campaign:", StringComparison.OrdinalIgnoreCase) &&
            await db.SePayTransactions.AnyAsync(tx => tx.OrderId == order.Id && tx.Outcome == CampaignConflictOutcome, ct))
            throw new PaymentException(409, "Đã nhận tiền nhưng chiến dịch bị hủy vì sản phẩm có chiến dịch khác chưa kết thúc. Vui lòng liên hệ quản trị viên để đối soát và không chuyển khoản lại.");
    }

    public async Task HandleWebhookAsync(SePayWebhookRequest request, CancellationToken ct)
    {
        // Dashboard test-send uses id=0. The controller still authenticates it,
        // but a connectivity probe must never enter payment processing or the ledger.
        if (request.Id == 0) return;
        RequireConfiguration();
        await using var transaction = await db.Database.BeginTransactionAsync(ct);
        // A database-scoped transaction lock also protects against simultaneous delivery to multiple API instances.
        await AcquireLockAsync("FashionAI:sepay:" + Settings.Mode, ct);
        if (await db.SePayTransactions.AnyAsync(x => x.Mode == Settings.Mode && x.Id == request.Id, ct))
        {
            await transaction.CommitAsync(ct);
            return;
        }
        var code = ExtractOrderCode(request.Code, request.Content);
        var order = code is null ? null : await db.PaymentOrders.SingleOrDefaultAsync(x => x.Code == code && x.Mode == Settings.Mode, ct);
        var receipt = new SePayTransaction
        {
            Id = request.Id, Mode = Settings.Mode, OrderId = order?.Id,
            Amount = request.TransferAmount, ReceivedAt = DateTime.UtcNow,
            Outcome = GetOutcome(request, order)
        };
        db.SePayTransactions.Add(receipt);
        if (receipt.Outcome == "Paid" && order is not null)
        {
            var now = DateTime.UtcNow;
            if (order.PackageCode.StartsWith("campaign:", StringComparison.OrdinalIgnoreCase) &&
                int.TryParse(order.PackageCode["campaign:".Length..], out var campaignId))
            {
                var merchantId = await db.Campaigns.Where(c => c.Id == campaignId)
                    .Select(c => (int?)c.MerchantId).SingleOrDefaultAsync(ct);
                if (merchantId is not null)
                    await CampaignProductAvailability.LockMerchantAsync(db, merchantId.Value, ct);

                now = DateTime.UtcNow;
                var campaign = await db.Campaigns.SingleOrDefaultAsync(c => c.Id == campaignId, ct);
                if (campaign is not null && campaign.Status is "draft" or "pending_payment" or "pending_review")
                {
                    if (campaign.EndAt <= now)
                        campaign.Status = "expired";
                    else if (await HasCampaignProductConflictAsync(campaign, now, includePaymentReservations: false, ct))
                    {
                        receipt.Outcome = CampaignConflictOutcome;
                        campaign.Status = "cancelled";
                    }
                    else
                        campaign.Status = "active";
                }
                else if (campaign?.Status == "cancelled" &&
                    await db.SePayTransactions.AnyAsync(tx => tx.Outcome == CampaignConflictOutcome &&
                        tx.Order != null && tx.Order.PackageCode == order.PackageCode, ct))
                {
                    receipt.Outcome = CampaignConflictOutcome;
                }
                order.Status = "Paid";
                order.PaidAt = now;
            }
            else
            {
                var subscription = new VipSubscription
                {
                    UserId = order.UserId, PlanId = order.PlanId,
                    StartsAt = now, EndsAt = now.AddDays(order.DurationDays), Status = "active"
                };
                var credit = new AiCreditTransaction
                {
                    UserId = order.UserId, Subscription = subscription, CreditChange = order.Credits,
                    Reason = $"SePay {order.Mode}: {order.Code} / {request.Id}"
                };
                db.AiCreditTransactions.Add(credit);
                order.CreditTransaction = credit;
                order.Status = "Paid";
                order.PaidAt = now;
            }
        }
        await db.SaveChangesAsync(ct);
        await transaction.CommitAsync(ct);
    }

    private async Task<bool> HasCampaignProductConflictAsync(
        Campaign campaign, DateTime utcNow, bool includePaymentReservations, CancellationToken ct)
    {
        var productIds = await db.CampaignProducts.Where(link => link.CampaignId == campaign.Id)
            .Select(link => link.ProductId).ToArrayAsync(ct);
        return await CampaignProductAvailability.HasConflictAsync(
            db, productIds, campaign.Id, utcNow, ct, includePaymentReservations);
    }

    public static string GetOutcome(SePayWebhookRequest request, PaymentOrder? order)
    {
        if (!string.Equals(request.TransferType, "in", StringComparison.OrdinalIgnoreCase)) return "NotIncoming";
        if (order is null) return "UnknownOrder";
        if (request.AccountNumber != order.AccountNumber && request.SubAccount != order.AccountNumber) return "WrongAccount";
        if (order.Status == "Paid") return "AlreadyPaid";
        if (order.Status != "Pending") return "ExpiredOrder";
        // SePay's bank timestamp is UTC+7. A delayed webhook must not reject an on-time transfer.
        var transferredAt = DateTime.UtcNow;
        if (!string.IsNullOrWhiteSpace(request.TransactionDate))
        {
            if (!DateTime.TryParseExact(request.TransactionDate, "yyyy-MM-dd HH:mm:ss", CultureInfo.InvariantCulture,
                DateTimeStyles.None, out var bankTime)) return "InvalidTransactionDate";
            transferredAt = new DateTimeOffset(DateTime.SpecifyKind(bankTime, DateTimeKind.Unspecified), TimeSpan.FromHours(7)).UtcDateTime;
            if (transferredAt > DateTime.UtcNow.AddMinutes(5) || transferredAt < order.CreatedAt.AddMinutes(-1))
                return "InvalidTransactionDate";
        }
        if (transferredAt >= order.ExpiresAt) return "ExpiredOrder";
        if (request.TransferAmount != order.Amount) return "AmountMismatch";
        return "Paid";
    }

    public static string? ExtractOrderCode(string? code, string? content)
    {
        var matches = OrderCodePattern().Matches((code ?? "") + " " + (content ?? ""))
            .Select(x => x.Value.ToUpperInvariant()).Distinct().ToArray();
        return matches.Length == 1 ? matches[0] : null;
    }

    [GeneratedRegex(@"(?<![A-Z0-9])FA[A-F0-9]{32}(?![A-Z0-9])", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant)]
    private static partial Regex OrderCodePattern();

    private Task<int> AcquireLockAsync(string resource, CancellationToken ct) => db.Database.ExecuteSqlInterpolatedAsync($@"
        DECLARE @result int;
        EXEC @result = sys.sp_getapplock @Resource={resource}, @LockMode='Exclusive', @LockOwner='Transaction', @LockTimeout=10000;
        IF @result < 0 THROW 51000, 'Payment lock unavailable', 1;", ct);

    private static PaymentOrderDto ToDto(PaymentOrder order) => new()
    {
        Id = order.Id, Code = order.Code, PlanName = order.PlanName, Amount = order.Amount,
        Credits = order.Credits, Mode = order.Mode,
        Status = order.Status == "Pending" && order.ExpiresAt <= DateTime.UtcNow ? "Expired" : order.Status,
        BankCode = order.BankCode, AccountNumber = order.AccountNumber, AccountName = order.AccountName,
        ExpiresAt = DateTime.SpecifyKind(order.ExpiresAt, DateTimeKind.Utc),
        PaidAt = order.PaidAt is { } paid ? DateTime.SpecifyKind(paid, DateTimeKind.Utc) : null,
        QrUrl = "https://vietqr.app/img?acc=" + Uri.EscapeDataString(order.AccountNumber)
            + "&bank=" + Uri.EscapeDataString(order.BankCode)
            + "&amount=" + order.Amount.ToString("0", CultureInfo.InvariantCulture)
            + "&des=" + Uri.EscapeDataString(order.Code) + "&template=compact&showinfo=true&holder=" + Uri.EscapeDataString(order.AccountName)
    };
}
