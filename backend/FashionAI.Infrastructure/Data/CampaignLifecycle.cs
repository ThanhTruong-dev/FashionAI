using System.Linq.Expressions;
using FashionAI.Core.Entities;

namespace FashionAI.Infrastructure.Data;

internal static class CampaignLifecycle
{
    public static Expression<Func<Campaign, string>> DisplayStatusAt(DateTime utcNow) => campaign =>
        campaign.Status != "active" ? campaign.Status :
        campaign.EndAt <= utcNow ? "expired" :
        campaign.StartAt > utcNow ? "scheduled" :
        "active";
}
