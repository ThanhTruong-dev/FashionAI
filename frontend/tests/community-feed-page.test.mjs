import assert from "node:assert/strict";
import test from "node:test";
import {
  loadFirstCommunityFeedPage,
  nextCommunityFeedPage,
  readNextFeedPage,
  rememberNextFeedPage,
} from "../src/utils/communityFeedPage.js";

test("a reload starts after the page just shown, and the last page wraps", async () => {
  const values = new Map();
  const original = Object.getOwnPropertyDescriptor(globalThis, "sessionStorage");
  Object.defineProperty(globalThis, "sessionStorage", {
    configurable: true,
    value: {
      getItem: (key) => values.get(key) ?? null,
      setItem: (key, value) => values.set(key, value),
    },
  });
  try {
    const getPosts = async (page) => ({
      page, pageSize: 2, totalCount: 5,
      items: [[1, 2], [3, 4], [5]][page - 1],
    });
    const visited = [];
    for (let i = 0; i < 4; i++) {
      const result = await loadFirstCommunityFeedPage(getPosts, readNextFeedPage("guest-test"));
      visited.push(result.items);
      rememberNextFeedPage("guest-test", nextCommunityFeedPage(result));
    }
    assert.deepEqual(visited, [[1, 2], [3, 4], [5], [1, 2]]);
    assert.equal(readNextFeedPage("another-account"), 1);
    rememberNextFeedPage("another-account", 1_000_001);
    assert.equal(readNextFeedPage("another-account"), 1);
  } finally {
    if (original) Object.defineProperty(globalThis, "sessionStorage", original);
    else delete globalThis.sessionStorage;
  }
});

test("an empty saved page falls back to page one when posts were removed", async () => {
  const requestedPages = [];
  const getPosts = async (page) => {
    requestedPages.push(page);
    return { page, pageSize: 20, totalCount: 1, items: page === 1 ? [42] : [] };
  };
  const result = await loadFirstCommunityFeedPage(getPosts, 4);
  assert.deepEqual(requestedPages, [4, 1]);
  assert.deepEqual(result.items, [42]);
  assert.equal(nextCommunityFeedPage(result), 1);
});
