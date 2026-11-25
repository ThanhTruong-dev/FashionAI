import { isRealApi } from "../config/features";
import api from "./api";
import {
  getStorageItem,
  removeStorageItem,
  setStorageItem,
  setStorageItemStrict,
} from "../utils/storage";
import {
  COMMUNITY_STORAGE_KEY,
  readCommunityState,
  writeCommunityState,
} from "./communityStateService";

const STORAGE_KEY = "fashionai-moderation-reports";

function countCommentTree(comments, commentId) {
  for (const comment of comments) {
    if (comment.id === commentId) {
      return 1 + countAllReplies(comment.replies || []);
    }
    const nestedCount = countCommentTree(comment.replies || [], commentId);
    if (nestedCount) return nestedCount;
  }
  return 0;
}

function findCommentIds(comments, targetId) {
  for (const comment of comments) {
    if (comment.id === targetId) {
      return [comment.id, ...getAllReplyIds(comment.replies || [])];
    }
    const nestedIds = findCommentIds(comment.replies || [], targetId);
    if (nestedIds.length) return nestedIds;
  }
  return [];
}

function getAllReplyIds(comments) {
  return comments.flatMap((comment) => [
    comment.id,
    ...getAllReplyIds(comment.replies || []),
  ]);
}

function countAllReplies(comments) {
  return comments.reduce(
    (count, comment) => count + 1 + countAllReplies(comment.replies || []),
    0,
  );
}

function removeCommentTree(comments, commentId) {
  return comments
    .filter((comment) => comment.id !== commentId)
    .map((comment) => ({
      ...comment,
      replies: removeCommentTree(comment.replies || [], commentId),
    }));
}

export function getModerationReports() {
  const storedReports = getStorageItem(STORAGE_KEY);
  if (!storedReports) return [];

  const parsedReports = JSON.parse(storedReports);
  if (!Array.isArray(parsedReports)) {
    throw new Error("Dữ liệu báo cáo kiểm duyệt không đúng định dạng.");
  }
  return parsedReports;
}

export async function submitModerationReport(reportInput) {
  if (isRealApi("COMMUNITY_API")) {
    const response = await api.post("/reports", {
      targetType: reportInput.targetType,
      targetId: Number(reportInput.targetId),
      reason: reportInput.reason,
    });
    return response.data;
  }
  const reports = getModerationReports();
  const report = {
    ...reportInput,
    id: `report-${crypto.randomUUID()}`,
    reporterId: reportInput.reporterId || null,
    reporterName: reportInput.reporterName?.trim() || "Chưa xác định",
    status: "Chờ xử lý",
    createdAt: new Date().toISOString(),
  };
  setStorageItemStrict(
    STORAGE_KEY,
    JSON.stringify([report, ...reports]),
  );
  window.dispatchEvent(new Event("fashionai-moderation-reports-updated"));
  return report;
}

export function getReportReporterName(report) {
  // Older reports may contain the former default name, with no identity source.
  // Keep their stored data intact, but do not present that name as verified.
  if (!Object.hasOwn(report, "reporterId")) return "Chưa xác định (báo cáo cũ)";
  return report.reporterName?.trim() || "Chưa xác định";
}

export function updateModerationReport(reportId, updates) {
  const reports = getModerationReports();
  const index = reports.findIndex((report) => report.id === reportId);
  if (index < 0) throw new Error("Không tìm thấy báo cáo cần cập nhật.");
  const nextReports = [...reports];
  nextReports[index] = { ...reports[index], ...updates };
  setStorageItemStrict(STORAGE_KEY, JSON.stringify(nextReports));
  window.dispatchEvent(new Event("fashionai-moderation-reports-updated"));
  return nextReports[index];
}

export function resolveModerationReport(reportId, decision, notes) {
  const reports = getModerationReports();
  const report = reports.find((item) => item.id === reportId);
  if (!report) throw new Error("Không tìm thấy báo cáo cần xử lý.");

  let community = null;
  const updatedReports = reports.map((item) =>
    item.id === reportId
      ? {
          ...item,
          status: "Đã xử lý",
          decision,
          decisionLabel:
            decision === "removed" ? "Đã gỡ nội dung" : "Bác báo cáo",
          moderatorNotes: notes,
          resolvedAt: new Date().toISOString(),
        }
      : item,
  );

  if (decision === "removed") {
    community = readCommunityState();
    if (!community) {
      throw new Error("Không tìm thấy dữ liệu cộng đồng để kiểm duyệt.");
    }
    const postIndex = community.posts.findIndex(
      (post) => post.id === report.postId,
    );
    if (postIndex < 0) {
      throw new Error("Bài đăng liên quan không còn trong dữ liệu cộng đồng.");
    }

    if (report.targetType === "comment") {
      const post = community.posts[postIndex];
      const removedComments = countCommentTree(
        post.comments || [],
        report.targetId,
      );
      if (!removedComments) {
        throw new Error("Bình luận liên quan không còn trong bài đăng.");
      }
      community.posts[postIndex] = {
        ...post,
        comments: removeCommentTree(post.comments || [], report.targetId),
        commentCount: Math.max(0, post.commentCount - removedComments),
      };
      const removedCommentIds = new Set(
        findCommentIds(post.comments || [], report.targetId),
      );
      community.likedCommentIds = (community.likedCommentIds || []).filter(
        (id) => !removedCommentIds.has(id),
      );
    } else {
      const post = community.posts[postIndex];
      const removedCommentIds = new Set(getAllReplyIds(post.comments || []));
      community.posts = community.posts.filter(
        (post) => post.id !== report.postId,
      );
      community.likedIds = (community.likedIds || []).filter(
        (id) => id !== report.postId,
      );
      community.savedIds = (community.savedIds || []).filter(
        (id) => id !== report.postId,
      );
      community.likedCommentIds = (community.likedCommentIds || []).filter(
        (id) => !removedCommentIds.has(id),
      );
    }
  }

  const previousCommunity = getStorageItem(COMMUNITY_STORAGE_KEY);
  const previousReports = getStorageItem(STORAGE_KEY);
  try {
    if (community) writeCommunityState(community);
    setStorageItemStrict(STORAGE_KEY, JSON.stringify(updatedReports));
  } catch (saveError) {
    if (community && previousCommunity !== null) {
      setStorageItem(COMMUNITY_STORAGE_KEY, previousCommunity);
    }
    if (previousReports === null) {
      removeStorageItem(STORAGE_KEY);
    } else {
      setStorageItem(STORAGE_KEY, previousReports);
    }
    throw saveError;
  }

  window.dispatchEvent(new Event("fashionai-moderation-reports-updated"));
  return updatedReports.find((item) => item.id === reportId);
}
