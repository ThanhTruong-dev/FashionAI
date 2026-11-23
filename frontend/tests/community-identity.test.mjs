import assert from "node:assert/strict";
import { createServer } from "node:http";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { after, beforeEach, test } from "node:test";
import { pathToFileURL } from "node:url";
import { rolldown } from "../node_modules/rolldown/dist/index.mjs";

const requests = [];
let handler = () => ({
  status: 200,
  body: { success: true, message: "OK", data: [], errors: null },
});

const server = createServer((request, response) => {
  let body = "";
  request.on("data", (chunk) => { body += chunk.toString(); });
  request.on("end", () => {
    requests.push({ method: request.method, url: request.url, body });
    const reply = handler(request, body);
    response.writeHead(reply.status, { "Content-Type": "application/json" });
    response.end(JSON.stringify(reply.body));
  });
});

await new Promise((done) => server.listen(0, "127.0.0.1", done));
const tempDir = await mkdtemp(join(tmpdir(), "fashionai-community-id-"));
const servicePath = resolve(import.meta.dirname, "../src/services/communityService.js").replaceAll("\\", "/");
const outputPath = join(tempDir, "communityService.mjs");

const bundle = await rolldown({
  input: servicePath,
  platform: "node",
  transform: {
    define: {
      "import.meta.env": JSON.stringify({
        VITE_API_BASE_URL: `http://127.0.0.1:${server.address().port}/api/v1`,
      }),
    },
  },
});
await bundle.write({ file: outputPath, format: "esm" });
await bundle.close();

const storage = new Map();
globalThis.localStorage = {
  getItem: (key) => storage.get(key) ?? null,
  setItem: (key, value) => storage.set(key, String(value)),
  removeItem: (key) => storage.delete(key),
};
globalThis.sessionStorage = globalThis.localStorage;
globalThis.window = { dispatchEvent() {} };

const {
  getNumericAccountId,
  getSessionCreatorId,
  isCurrentUserId,
  normalizeImageUrl,
  getFollowers,
  getFollowing,
  getPosts,
} = await import(pathToFileURL(outputPath).href);

beforeEach(() => {
  requests.length = 0;
  storage.clear();
});

after(async () => {
  server.closeAllConnections();
  await new Promise((done) => server.close(done));
  await rm(tempDir, { recursive: true, force: true });
});

test("getNumericAccountId extracts numeric accountId and ignores GUID session.id", () => {
  const session = {
    id: "8f3c1e2a-0000-4000-8000-000000000014",
    userId: "8f3c1e2a-0000-4000-8000-000000000014",
    accountId: 14,
  };
  assert.equal(getNumericAccountId(session), 14);
  assert.equal(getNumericAccountId({ id: "8f3c1e2a-0000-4000-8000-000000000014" }), null);
  assert.equal(getNumericAccountId({ id: "14" }), 14);
});

test("getSessionCreatorId prefers numeric accountId so community creators match post.authorId", () => {
  const session = {
    id: "8f3c1e2a-0000-4000-8000-000000000014",
    accountId: 14,
  };
  assert.equal(getSessionCreatorId(session), "14");
  assert.equal(getSessionCreatorId(null), "current-user");
});

test("isCurrentUserId matches numeric accountId, GUID userId, and mock current-user", () => {
  const session = {
    id: "8f3c1e2a-0000-4000-8000-000000000014",
    accountId: 14,
  };
  assert.equal(isCurrentUserId(session, 14), true);
  assert.equal(isCurrentUserId(session, "14"), true);
  assert.equal(isCurrentUserId(session, "8f3c1e2a-0000-4000-8000-000000000014"), true);
  assert.equal(isCurrentUserId(session, "current-user"), true);
  assert.equal(isCurrentUserId(session, 99), false);
  assert.equal(isCurrentUserId(session, "99"), false);
});

test("getFollowers, getFollowing, and getPosts use numeric accountId for /users/{id:int} and ?authorId=", async () => {
  const session = {
    id: "8f3c1e2a-0000-4000-8000-000000000014",
    accountId: 14,
  };
  const numericId = getNumericAccountId(session);
  assert.equal(numericId, 14);

  handler = (request) => {
    if (request.url.startsWith("/api/v1/posts")) {
      return {
        status: 200,
        body: {
          success: true,
          message: "OK",
          data: {
            items: [{ postId: 101, authorId: 14, authorName: "Test User", caption: "My Outfit", createdAt: "2026-04-20T00:00:00Z" }],
            totalCount: 1,
          },
          errors: null,
        },
      };
    }
    return {
      status: 200,
      body: {
        success: true,
        message: "OK",
        data: [{ userId: 2, displayName: "Follower", avatarUrl: null }],
        errors: null,
      },
    };
  };

  await getFollowers(numericId);
  await getFollowing(numericId);
  const postsRes = await getPosts(1, numericId);

  assert.equal(requests.length, 3);
  assert.equal(requests[0].url, "/api/v1/users/14/followers");
  assert.equal(requests[1].url, "/api/v1/users/14/following");
  assert.equal(requests[2].url, "/api/v1/posts?page=1&pageSize=20&authorId=14");

  const myPosts = postsRes.items.filter((p) => isCurrentUserId(session, p.authorId));
  assert.equal(myPosts.length, 1);
  assert.equal(myPosts[0].postId, 101);
});

test("normalizeImageUrl prefixes relative /uploads/ avatar paths with backend origin", () => {
  const expectedOrigin = `http://127.0.0.1:${server.address().port}`;
  assert.equal(
    normalizeImageUrl("/uploads/avatars/test-avatar.jpg"),
    `${expectedOrigin}/uploads/avatars/test-avatar.jpg`,
  );
  assert.equal(
    normalizeImageUrl("https://cdn.example.com/avatar.png"),
    "https://cdn.example.com/avatar.png",
  );
});

