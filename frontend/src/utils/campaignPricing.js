export const CAMPAIGN_BOOST_TIERS = {
  Standard: {
    id: "Standard",
    dailyRate: 10000,
    aiBonus: "+10",
    label: "Standard — 10.000 ₫/ngày (+10 điểm AI & ưu tiên Cộng đồng)",
    shortLabel: "10.000 ₫/ngày",
  },
  Pro: {
    id: "Pro",
    dailyRate: 20000,
    aiBonus: "+15",
    label: "Pro — 20.000 ₫/ngày (+15 điểm AI & ưu tiên cao)",
    shortLabel: "20.000 ₫/ngày",
  },
  Premium: {
    id: "Premium",
    dailyRate: 30000,
    aiBonus: "+20",
    label: "Premium — 30.000 ₫/ngày (+20 điểm AI & ưu tiên cao nhất)",
    shortLabel: "30.000 ₫/ngày",
  },
};

export function normalizeBoostTier(tier) {
  if (typeof tier === "string") {
    const lower = tier.toLowerCase();
    if (lower === "premium") return "Premium";
    if (lower === "pro") return "Pro";
  }
  return "Standard";
}

export function calculateCampaignPrice(startDate, endDate, boostTier) {
  const tierKey = normalizeBoostTier(boostTier);
  const tier = CAMPAIGN_BOOST_TIERS[tierKey];
  if (!startDate || !endDate) {
    return { days: 0, dailyRate: tier.dailyRate, totalAmount: 0, tier: tierKey };
  }
  const start = new Date(`${startDate}T00:00:00Z`);
  const end = new Date(`${endDate}T00:00:00Z`);
  if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime()) || end < start) {
    return { days: 0, dailyRate: tier.dailyRate, totalAmount: 0, tier: tierKey };
  }
  const diffDays = Math.round((end.getTime() - start.getTime()) / (24 * 60 * 60 * 1000)) + 1;
  const days = Math.max(1, diffDays);
  return {
    days,
    dailyRate: tier.dailyRate,
    totalAmount: days * tier.dailyRate,
    tier: tierKey,
  };
}
