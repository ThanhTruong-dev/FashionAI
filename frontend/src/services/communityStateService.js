import { getStorageItem, setStorageItemStrict } from "../utils/storage";

export const COMMUNITY_STORAGE_KEY = "fashionai-community-state";

export function readCommunityState() {
  const storedState = getStorageItem(COMMUNITY_STORAGE_KEY);
  if (!storedState) return null;

  const parsed = JSON.parse(storedState);
  if (
    !parsed ||
    !Array.isArray(parsed.posts) ||
    !Array.isArray(parsed.followingIds) ||
    !Array.isArray(parsed.likedIds) ||
    !Array.isArray(parsed.savedIds)
  ) {
    throw new Error("Dữ liệu cộng đồng đã lưu không đúng định dạng.");
  }
  return parsed;
}

export function writeCommunityState(state) {
  setStorageItemStrict(
    COMMUNITY_STORAGE_KEY,
    JSON.stringify({
      posts: state.posts,
      followingIds: state.followingIds || [],
      likedIds: state.likedIds || [],
      savedIds: state.savedIds || [],
      likedCommentIds: state.likedCommentIds || [],
      draft: state.draft || null,
    }),
  );
  window.dispatchEvent(new Event("fashionai-community-state-updated"));
}
