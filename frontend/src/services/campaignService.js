import api from "./api";
import { readSession } from "./sessionStore";

const trackedImpressions = new Set();

async function sendCampaignTrackingEvent(endpoint, campaignId, productId) {
  const numericProductId = Number(productId);
  if (!Number.isInteger(numericProductId) || numericProductId <= 0) return null;

  const numericCampaignId = Number(campaignId);
  const hasCampaignId = Number.isInteger(numericCampaignId) && numericCampaignId > 0;
  const payload = {
    productId: numericProductId,
    ...(hasCampaignId ? { campaignId: numericCampaignId } : {}),
  };

  const baseUrl = String(api.defaults.baseURL || "/api/v1").replace(/\/+$/, "");
  const token = readSession()?.accessToken;
  const response = await fetch(`${baseUrl}/campaigns/${endpoint}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify(payload),
    keepalive: true,
  });

  if (response.status === 204 || !response.ok) return null;
  try {
    return await response.json();
  } catch {
    return null;
  }
}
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
  return sendCampaignTrackingEvent("track-click", campaignId, productId);
}

export async function trackCampaignImpression(campaignId, productId) {
  const numericProductId = Number(productId);
  if (!Number.isInteger(numericProductId) || numericProductId <= 0) return null;
  const numericCampaignId = Number(campaignId);
  const key = `${Number.isInteger(numericCampaignId) && numericCampaignId > 0 ? numericCampaignId : "auto"}:${numericProductId}`;
  if (trackedImpressions.has(key)) return null;
  trackedImpressions.add(key);
  return sendCampaignTrackingEvent("track-impression", campaignId, numericProductId);
}
