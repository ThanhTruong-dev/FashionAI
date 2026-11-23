import api from "./api";
export async function uploadCampaignImage(file) {
  const form = new FormData();
  form.append("file", file);
  return (await api.post("/campaigns/images", form)).data;
}
export async function createCampaign(form, isDraft) {
  const startAt = new Date(`${form.startDate}T00:00:00`).toISOString();
  const endAt = new Date(`${form.endDate}T23:59:59`).toISOString();
  const response = await api.post("/campaigns", { campaignName: form.name.trim(), productIds: form.productIds.map(Number), placementLocation: form.placement.split(" · ")[0], startAt, endAt, maxBudget: Number(form.budget || 0), boostTier: form.boostTier || "Standard", imageUrl: form.imageUrl, caption: form.caption.trim(), styleTagIds: form.tags.map(Number), isDraft });
  return response.data;
}

export async function createCampaignPayment(campaignId, requestId) {
  const response = await api.post(`/campaigns/${Number(campaignId)}/payment`, { requestId });
  return response.data;
}

export async function getMerchantCampaigns() {
  const response = await api.get("/campaigns");
  return response.data;
}

export async function trackCampaignClick(campaignId, productId) {
  return (await api.post("/campaigns/track-click", { campaignId: Number(campaignId), productId: Number(productId) })).data;
}
