import api from "./api";
import { resolveUploadUrl } from "./sessionStore";
export const getAccount = async () => (await api.get("/users/me")).data;
export const getFashionAccount = async () => {
  try {
    return (await api.get("/users/me/fashion-profile")).data;
  } catch (error) {
    if (error.response?.status === 404) return null;
    throw error;
  }
};
export const getSecurity = async () => (await api.get("/users/me/security")).data;
export const getSessions = async () => (await api.get("/users/me/sessions")).data;
export const changeEmail = async (email, password) => (await api.put("/users/me/email", { newEmail: email, password })).data;
export const changePassword = async (values) => (await api.put("/users/me/password", values)).data;
export const uploadAvatar = async (file) => {
  const formData = new FormData();
  formData.append("file", file);
  const response = await api.post("/users/me/avatar", formData, {
    headers: { "Content-Type": "multipart/form-data" }
  });
  return accountView(response.data);
};
export const logoutOtherSessions = async () => (await api.post("/users/me/sessions/logout-others")).data;
export const requestExport = async (values) => (await api.post("/users/me/data-export", values)).data;
export const requestDeletion = async (values) => (await api.post("/users/me/deletion-request", values)).data;
export function accountView(data) {
  if (!data) return {};
  return { id: data.userId, accountId: data.accountId, name: data.displayName, username: data.username, email: data.email, avatar: resolveUploadUrl(data.avatarUrl), bio: data.bio || "", emailVerified: data.isEmailVerified, publicProfile: data.isProfilePublic, weeklyStyleEmail: data.receiveWeeklyStyleEmails };
}
export function fashionView(data) {
  if (!data) {
    return {
      height: "",
      weight: "",
      styles: [],
      style: "",
      budgetMin: 0,
      budgetMax: 0,
      occasions: [],
      updatedAt: null,
    };
  }
  return { height: data.height, weight: data.weight, styles: data.favoriteStyles || [], style: data.favoriteStyles?.[0] || "", budgetMin: data.minBudget, budgetMax: data.maxBudget, occasions: data.preferredOccasions || [], updatedAt: data.lastUpdatedAt };
}
export async function saveAccount(updates) {
  await api.put("/users/me/profile", { displayName: updates.name, username: updates.username, bio: updates.bio || null, avatarUrl: updates.avatar || null });
  const result = await api.put("/users/me/privacy", { isProfilePublic: updates.publicProfile, receiveWeeklyStyleEmails: updates.weeklyStyleEmail });
  return accountView(result.data);
}
export async function saveFashion(data) {
  return fashionView((await api.put("/users/me/fashion-profile", { height: Number(data.height), weight: Number(data.weight), favoriteStyles: data.styles, minBudget: Number(data.budgetMin), maxBudget: Number(data.budgetMax), preferredOccasions: data.occasions })).data);
}
