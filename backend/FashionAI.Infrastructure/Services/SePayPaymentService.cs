using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using FashionAI.Core.DTOs.Vip;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;

namespace FashionAI.Infrastructure.Services;

public sealed partial class SePayPaymentService(AppDbContext db, IVipService vip, IOptions<SePayOptions> options) : IPaymentService
{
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

    public async Task<PaymentOrderDto> GetAsync(int userId, Guid id, CancellationToken ct)
    {
        var order = await db.PaymentOrders.AsNoTracking().SingleOrDefaultAsync(x => x.Id == id && x.UserId == userId, ct)
            ?? throw new PaymentException(404, "Không tìm thấy đơn thanh toán.");
        return ToDto(order);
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
        await db.SaveChangesAsync(ct);
        await transaction.CommitAsync(ct);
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
