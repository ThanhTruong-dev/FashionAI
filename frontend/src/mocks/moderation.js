import communityPosts, { communityComments } from "./community";

const moderationMeta = [
  {
    status: "pending",
    type: "outfit",
    reportReason: "Thông tin sai lệch",
    reportCount: 1,
    submittedAt: "22/10 · 09:42",
    reportTime: "",
    reportResolved: false,
  },
  {
    status: "review",
    type: "outfit",
    reportReason: "Spam",
    reportCount: 2,
    submittedAt: "22/10 · 09:18",
    reportTime: "22/10 · 09:36",
    reportResolved: false,
  },
  {
    status: "pending",
    type: "outfit",
    reportReason: "Khác",
    reportCount: 1,
    submittedAt: "22/10 · 08:54",
    reportTime: "",
    reportResolved: false,
  },
  {
    status: "approved",
    type: "outfit",
    reportReason: "",
    reportCount: 0,
    submittedAt: "22/10 · 08:31",
    reportTime: "",
    reportResolved: false,
    moderator: "Quản trị viên",
    moderationNote: "Nội dung phù hợp với quy tắc cộng đồng.",
    actionTime: "22/10 · 08:45",
  },
  {
    status: "review",
    type: "outfit",
    reportReason: "Hình ảnh vi phạm",
    reportCount: 3,
    submittedAt: "22/10 · 08:12",
    reportTime: "22/10 · 08:28",
    reportResolved: false,
  },
  {
    status: "rejected",
    type: "outfit",
    reportReason: "Nội dung không phù hợp",
    reportCount: 1,
    submittedAt: "22/10 · 07:46",
    reportTime: "22/10 · 08:02",
    reportResolved: true,
    moderator: "Quản trị viên",
    moderationNote: "Thiếu thông tin cần thiết theo quy tắc cộng đồng.",
    actionTime: "22/10 · 08:16",
  },
  {
    status: "pending",
    type: "outfit",
    reportReason: "",
    reportCount: 0,
    submittedAt: "22/10 · 07:20",
    reportTime: "",
    reportResolved: false,
  },
  {
    status: "approved",
    type: "outfit",
    reportReason: "",
    reportCount: 0,
    submittedAt: "21/10 · 18:35",
    reportTime: "",
    reportResolved: false,
    moderator: "Quản trị viên",
    moderationNote: "Đã kiểm tra nội dung và hình ảnh.",
    actionTime: "21/10 · 19:05",
  },
];

const commentReports = Object.entries(communityComments)
  .flatMap(([postId, comments]) =>
    comments.map((comment, index) => ({
      id: `R-C-${String(index + 1).padStart(2, "0")}`,
      sourcePostId: postId,
      type: "comment",
      title: `Bình luận của ${comment.author}`,
      description: comment.text,
      author: comment.author,
      initials: comment.initials,
      image: "",
      imageAlt: "",
      styles: [],
      occasion: "",
      products: [],
      status: index === 0 ? "pending" : "review",
      reportReason: index === 0 ? "" : "Spam",
      reportCount: index === 0 ? 0 : 1,
      submittedAt: comment.postedLabel,
      reportTime: index === 0 ? "" : "22/10 · 08:20",
      reportResolved: false,
      moderationHistory: [],
    })),
  );

export const initialModerationItems = [
  ...communityPosts.map((post, index) => ({
    ...post,
    id: `R-${102 + index}`,
    sourcePostId: post.id,
    type: moderationMeta[index].type,
    title: post.title || `Outfit ${post.style}`,
    description:
      index === 2 ? "" : post.description,
    styles: [post.style],
    status: moderationMeta[index].status,
    reportReason: moderationMeta[index].reportReason,
    reportCount: moderationMeta[index].reportCount,
    submittedAt: moderationMeta[index].submittedAt,
    reportTime: moderationMeta[index].reportTime,
    reportResolved: moderationMeta[index].reportResolved,
    moderator: moderationMeta[index].moderator || "",
    moderationNote: moderationMeta[index].moderationNote || "",
    actionTime: moderationMeta[index].actionTime || "",
    moderationHistory: moderationMeta[index].moderator
      ? [
          {
            action:
              moderationMeta[index].status === "approved"
                ? "Đã duyệt"
                : "Đã từ chối",
            moderator: moderationMeta[index].moderator,
            time: moderationMeta[index].actionTime,
            note: moderationMeta[index].moderationNote,
          },
        ]
      : [],
  })),
  ...commentReports,
];
