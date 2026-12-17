using FashionAI.Core.DTOs.Campaigns;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;

namespace FashionAI.Infrastructure.Services;

public sealed class CampaignService(ICampaignRepository campaignRepository) : ICampaignService
{
    public Task<TrackCampaignClickResponse?> TrackClickAsync(int? userId, TrackCampaignClickRequest request, CancellationToken cancellationToken) =>
        campaignRepository.TrackClickAsync(userId, request, cancellationToken);

    public Task<TrackCampaignImpressionResponse?> TrackImpressionAsync(int? userId, TrackCampaignImpressionRequest request, CancellationToken cancellationToken) =>
        campaignRepository.TrackImpressionAsync(userId, request, cancellationToken);

    public async Task<CampaignCreationResult> CreateAsync(
        int userId,
        CreateCampaignRequest request,
        CancellationToken cancellationToken)
    {
        if (request.ProductIds is null || request.ProductIds.Count == 0)
            return new CampaignCreationResult(null, "Select at least one product.");
        if (request.StyleTagIds is null)
            return new CampaignCreationResult(null, "StyleTagIds cannot be null.");
        if (request.StartAt == default || request.EndAt <= request.StartAt)
            return new CampaignCreationResult(null, "EndAt must be later than a valid StartAt.");
        if (!request.IsDraft && request.EndAt <= DateTime.UtcNow)
            return new CampaignCreationResult(null, "Ngày kết thúc chiến dịch phải ở trong tương lai.");
        if (string.IsNullOrWhiteSpace(request.BoostTier) || !new[] { "Standard", "Pro", "Premium" }.Contains(request.BoostTier, StringComparer.OrdinalIgnoreCase))
            return new CampaignCreationResult(null, "BoostTier must be Standard, Pro, or Premium.");
        if (!request.IsDraft && string.IsNullOrWhiteSpace(request.Caption))
            return new CampaignCreationResult(null, "Vui lòng nhập chú thích chiến dịch trước khi thanh toán.");

        if (!request.IsDraft || !string.IsNullOrWhiteSpace(request.ImageUrl))
        {
            var ownUpload = System.Text.RegularExpressions.Regex.IsMatch(request.ImageUrl ?? "",
                $@"^/uploads/campaigns/{userId}/[a-f0-9]{{32}}\.(jpg|jpeg|png|webp)$");
            if (!ownUpload && (!Uri.TryCreate(request.ImageUrl, UriKind.Absolute, out var imageUri) || imageUri.Scheme != Uri.UriSchemeHttps))
                return new CampaignCreationResult(null, "Chọn ảnh đã tải lên hoặc nhập URL HTTPS hợp lệ.");
        }

        var merchantId = await campaignRepository.FindMerchantIdByOwnerAsync(userId, cancellationToken);
        if (merchantId is null)
            return new CampaignCreationResult(null, "No merchant profile is associated with the authenticated user.", true);

        var approvedMerchantId = await campaignRepository.FindApprovedMerchantIdByOwnerAsync(userId, cancellationToken);
        if (approvedMerchantId is null)
            return new CampaignCreationResult(null, "Hồ sơ nhà bán hàng của bạn đang chờ Admin xét duyệt. Bạn chưa thể tạo chiến dịch quảng cáo cho đến khi được phê duyệt.", true);

        if (!await campaignRepository.MerchantOwnsProductsAsync(merchantId.Value, request.ProductIds, cancellationToken))
            return new CampaignCreationResult(null, "One or more selected products do not belong to this merchant.");

        if (!await campaignRepository.StylesExistAsync(request.StyleTagIds, cancellationToken))
            return new CampaignCreationResult(null, "One or more selected style tags are missing or inactive.");

        var campaign = await campaignRepository.CreateAsync(request, merchantId.Value, cancellationToken);
        return campaign is null
            ? new CampaignCreationResult(null, CampaignProductAvailability.ConflictMessage, IsConflict: true)
            : new CampaignCreationResult(campaign, null);
    }

    public async Task<IReadOnlyList<CampaignResponse>> GetMerchantCampaignsAsync(
        int userId,
        CancellationToken cancellationToken)
    {
        var merchantId = await campaignRepository.FindMerchantIdByOwnerAsync(userId, cancellationToken);
        if (merchantId is null) return [];
        return await campaignRepository.GetMerchantCampaignsAsync(merchantId.Value, cancellationToken);
    }

    public async Task<CampaignResponse?> GetCampaignByIdAsync(
        int userId,
        int campaignId,
        CancellationToken cancellationToken)
    {
        var merchantId = await campaignRepository.FindMerchantIdByOwnerAsync(userId, cancellationToken);
        if (merchantId is null) return null;
        return await campaignRepository.GetCampaignByIdAsync(merchantId.Value, campaignId, cancellationToken);
    }
}
