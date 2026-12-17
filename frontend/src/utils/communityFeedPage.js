const feedPageKey = (sessionKey) => `fashionai.community.next-page.${sessionKey || "guest"}`;

export function readNextFeedPage(sessionKey) {
  try {
    const page = Number(sessionStorage.getItem(feedPageKey(sessionKey)));
    return Number.isInteger(page) && page >= 1 && page <= 1_000_000 ? page : 1;
  } catch {
    return 1;
  }
}

export function rememberNextFeedPage(sessionKey, page) {
  try {
    sessionStorage.setItem(feedPageKey(sessionKey), String(page));
  } catch {
    // Storage can be disabled in the browser.
  }
}

export function nextCommunityFeedPage({ page, pageSize, totalCount }) {
  return page * pageSize < totalCount ? page + 1 : 1;
}

export async function loadFirstCommunityFeedPage(getPosts, page) {
  const result = await getPosts(page);
  return page > 1 && result.items.length === 0 ? getPosts(1) : result;
}
