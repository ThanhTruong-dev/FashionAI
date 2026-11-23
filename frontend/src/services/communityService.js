import { mockCommunityPosts, communityCreators } from "../mocks/communityData";
import api from "./api";
import { isRealApi } from "../config/features";

export const communityIsLive = () => isRealApi("COMMUNITY_API");
export const emptyImage = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='100' height='100'%3E%3Crect width='100' height='100' fill='%23eee8df'/%3E%3C/svg%3E";

export function getNumericAccountId(session) {
  for (const candidate of [session?.accountId, session?.id, session?.userId]) {
    if (candidate === undefined || candidate === null || candidate === "") continue;
    const text = String(candidate).trim();
    if (/^\d+$/.test(text)) {
      const parsed = Number(text);
      if (Number.isSafeInteger(parsed) && parsed > 0) return parsed;
    }
  }
  return null;
}

export function getSessionCreatorId(session) {
  const numericId = getNumericAccountId(session);
  if (numericId !== null) return String(numericId);
  return String(session?.id || session?.userId || "current-user");
}

export function isCurrentUserId(session, candidateId) {
  if (candidateId === undefined || candidateId === null || candidateId === "") return false;
  const target = String(candidateId).trim();
  if (!target) return false;
  if (target === "current-user") return true;
  for (const own of [session?.accountId, session?.id, session?.userId]) {
    if (own !== undefined && own !== null && own !== "" && String(own).trim() === target) {
      return true;
    }
  }
  return false;
}

export function normalizeImageUrl(url) {
  if (!url || typeof url !== "string") return emptyImage;
  if (url.includes(".invalid")) return emptyImage;
  if (url.startsWith("/uploads/")) {
    try {
      const base = new URL(api.defaults.baseURL);
      return `${base.origin}${url}`;
    } catch {
      return url;
    }
  }
  return url;
}

export function postView(post) {
  const images = (post.images || []).map((image) => ({
    id: String(image.imageId),
    dataUrl: normalizeImageUrl(image.imageUrl)
  }));
  const firstImage = images[0]?.dataUrl || emptyImage;
  return {
    id: String(post.postId),
    authorId: String(post.authorId),
    title: post.caption?.slice(0, 80) || "",
    caption: post.caption || "",
    createdAt: post.createdAt,
    image: firstImage,
    images: images,
    coverPhotoId: String(post.images?.[0]?.imageId || ""),
    likeCount: post.likeCount ?? 0,
    commentCount: post.commentCount ?? 0,
    styles: [],
    hashtags: [],
    comments: [],
    type: post.isSponsored ? "sponsored" : "featured",
    isSponsored: Boolean(post.isSponsored),
    campaignId: post.campaignId ?? null,
    boostTier: post.boostTier || null,
    status: post.status || "active",
    nsfwScore: post.nsfwScore ?? 0,
    toxicScore: post.toxicScore ?? 0,
    aiModerationFlags: post.aiModerationFlags || [],
    products: (post.tags || []).map((tag) => ({
      id: String(tag.productId),
      name: tag.productName,
      image: normalizeImageUrl(tag.productImageUrl),
      price: tag.productPrice ?? null,
      shopName: tag.shopName || "",
      shopUrl: tag.productUrl || "",
      positionX: tag.positionX,
      positionY: tag.positionY,
      imageId: String(tag.imageId)
    }))
  };
}

export const creatorView = (id, name, avatar = null) => ({
  id: String(id),
  name: name || `Người dùng #${id}`,
  handle: `@user${id}`,
  avatar: normalizeImageUrl(avatar),
  bio: ""
});

export const getPosts = async (page = 1, authorId = null) => (await api.get("/posts", { params: { page, pageSize: 20, ...(authorId == null ? {} : { authorId }) } })).data;
export const getPost = async (id) => (await api.get(`/posts/${id}`)).data;
export const updatePost = async (id, payload) => (await api.put(`/posts/${id}`, payload)).data;
export const deletePost = async (id) => (await api.delete(`/posts/${id}`)).data;
export const getComments = async (id, page = 1) => (await api.get(`/posts/${id}/comments`, { params: { page, pageSize: 100 } })).data;
export const getLikeStatus = async (id) => (await api.get(`/posts/${id}/likes/status`)).data;
export const getSaveStatus = async (id) => (await api.get(`/posts/${id}/save/status`)).data;
export const getSavedPostIds = async () => (await api.get("/posts/saved/ids")).data;
export const getSavedPosts = async (page = 1) => (await api.get("/posts/saved", { params: { page, pageSize: 20 } })).data;
export const getFollowStatus = async (id) => (await api.get(`/users/${id}/follow/status`)).data;
export const getFollowers = async (id) => (await api.get(`/users/${id}/followers`)).data;
export const getFollowing = async (id) => (await api.get(`/users/${id}/following`)).data;
export const getPublicProfile = async (id) => (await api.get(`/users/${id}/public-profile`)).data;
export const getMyNotifications = async (limit = 25, signal) => (await api.get("/users/me/notifications", { params: { limit }, signal })).data;
export const setFollow = async (id, following) => (await api[following ? "post" : "delete"](`/users/${id}/follow`)).data;
export const setLike = async (id, liked) => (await api[liked ? "post" : "delete"](`/posts/${id}/likes`)).data;
export const setSave = async (id, saved) => (await api[saved ? "post" : "delete"](`/posts/${id}/save`)).data;
export const postComment = async (id, content, parentCommentId = null) =>
  (await api.post(`/posts/${id}/comments`, { content, parentCommentId })).data;
export const removeComment = async (postId, id) => (await api.delete(`/posts/${postId}/comments/${id}`)).data;
export const getCommentLikeStatus = async (postId, id) => (await api.get(`/posts/${postId}/comments/${id}/likes/status`)).data;
export const setCommentLike = async (postId, id, liked) => (await api[liked ? "post" : "delete"](`/posts/${postId}/comments/${id}/likes`)).data;

export async function publishPost(input) {
  const photos = [...input.images];
  photos.sort((a, b) => Number(b.id === input.coverPhotoId) - Number(a.id === input.coverPhotoId));
  const result = await api.post("/posts", {
    caption: [input.caption, ...(input.hashtags || []).map((tag) => `#${tag}`)].join(" "),
    imageUrls: photos.map((photo) => photo.dataUrl),
    tags: (input.products || []).map((product) => ({
      productId: Number(product.id),
      imageIndex: 0,
      positionX: product.positionX ?? 0.5,
      positionY: product.positionY ?? 0.5
    }))
  });
  return result.data;
}

const mockDataSource = {
  async getCommunityData() {
    await new Promise((resolve) => setTimeout(resolve, 180));
    return {
      posts: mockCommunityPosts,
      creators: communityCreators,
    };
  },
};

export async function getCommunityData() {
  if (communityIsLive()) {
    const page = await getPosts();
    return {
      posts: page.items.map(postView),
      creators: [...new Map(page.items.map((post) => [String(post.authorId), creatorView(post.authorId, post.authorName)])).values()],
      totalCount: page.totalCount
    };
  }
  const dataSource = import.meta.env.VITE_COMMUNITY_DATA_SOURCE || "mock";
  if (dataSource !== "mock") {
    throw new Error(
      `Nguồn dữ liệu cộng đồng "${dataSource}" chưa được cấu hình.`,
    );
  }
  return mockDataSource.getCommunityData();
}
