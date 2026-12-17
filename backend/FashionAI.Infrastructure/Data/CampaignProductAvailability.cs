using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Data;

internal static class CampaignProductAvailability
{
    public const int PaymentWindowMinutes = 30;
    public const string ConflictMessage =
        "Một hoặc nhiều sản phẩm đang có chiến dịch chạy, đã lên lịch hoặc đang chờ thanh toán. Vui lòng hoàn tất thanh toán của chiến dịch hiện có hoặc đợi chiến dịch kết thúc.";

    public static Task<int> LockMerchantAsync(AppDbContext db, int merchantId, CancellationToken ct)
    {
        var resource = $"FashionAI:campaign-products:{merchantId}";
        return db.Database.ExecuteSqlInterpolatedAsync($@"
            DECLARE @result int;
            EXEC @result = sys.sp_getapplock @Resource={resource}, @LockMode='Exclusive', @LockOwner='Transaction', @LockTimeout=10000;
            IF @result < 0 THROW 51000, 'Campaign product lock unavailable', 1;", ct);
    }

    public static Task<bool> HasConflictAsync(
        AppDbContext db,
        int[] productIds,
        int? excludedCampaignId,
        DateTime utcNow,
        CancellationToken ct,
        bool includePaymentReservations = false,
        bool includeRecentSubmissions = false)
    {
        var submissionCutoff = utcNow.AddMinutes(-PaymentWindowMinutes);
        return db.CampaignProducts.AnyAsync(link =>
            link.CampaignId != excludedCampaignId &&
            productIds.Contains(link.ProductId) &&
            link.Campaign.EndAt > utcNow &&
            (link.Campaign.Status == "active" || link.Campaign.Status == "scheduled" ||
                includePaymentReservations &&
                (link.Campaign.Status == "pending_payment" || link.Campaign.Status == "pending_review") &&
                (includeRecentSubmissions && link.Campaign.CreatedAt > submissionCutoff ||
                    db.PaymentOrders.Any(order => order.PackageCode == "campaign:" + link.CampaignId &&
                        order.Status == "Pending" && order.ExpiresAt > utcNow))), ct);
    }
}
