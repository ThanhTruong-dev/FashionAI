const DRAFT_KEY = "fashionai-community-post-draft";
const DRAFT_VERSION = 1;

export function loadCommunityDraft() {
  const serializedDraft = localStorage.getItem(DRAFT_KEY);
  if (!serializedDraft) return null;

  let draft;
  try {
    draft = JSON.parse(serializedDraft);
  } catch {
    throw new Error("Bản nháp bị lỗi định dạng và không thể đọc.");
  }

  if (
    draft?.version !== DRAFT_VERSION ||
    typeof draft.title !== "string" ||
    typeof draft.description !== "string" ||
    !Array.isArray(draft.styles) ||
    !Array.isArray(draft.productIds) ||
    typeof draft.occasion !== "string" ||
    typeof draft.privacy !== "string"
  ) {
    throw new Error("Bản nháp không hợp lệ hoặc không còn tương thích.");
  }

  return draft;
}

export function saveCommunityDraft({ title, description, styles, occasion, productIds, privacy }) {
  localStorage.setItem(
    DRAFT_KEY,
    JSON.stringify({
      version: DRAFT_VERSION,
      title,
      description,
      styles,
      occasion,
      productIds,
      privacy,
      updatedAt: new Date().toISOString(),
    }),
  );
}

export function clearCommunityDraft() {
  localStorage.removeItem(DRAFT_KEY);
}
