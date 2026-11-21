import api from "./api";
export async function uploadCampaignImage(file) {
  const form = new FormData();
  form.append("file", file);
  return (await api.post("/campaigns/images", form)).data;
}
export async function createCampaign(form, isDraft) {
  const response = await api.post("/campaigns", { campaignName: form.name.trim(), productIds: form.productIds.map(Number), placementLocation: form.placement.split(" · ")[0], startAt: `${form.startDate}T00:00:00Z`, endAt: `${form.endDate}T23:59:59Z`, maxBudget: Number(form.budget), boostTier: form.boostTier || "Standard", imageUrl: form.imageUrl, caption: form.caption.trim(), styleTagIds: form.tags.map(Number), isDraft });
  return response.data;
}

export async function getMerchantCampaigns() {
  const response = await api.get("/campaigns");
  return response.data;
}

export async function trackCampaignClick(campaignId, productId) {
  return (await api.post("/campaigns/track-click", { campaignId: Number(campaignId), productId: Number(productId) })).data;
}
