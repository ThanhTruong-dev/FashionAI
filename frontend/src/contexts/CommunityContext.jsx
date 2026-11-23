import {
  communityIsLive,
  getPosts,
  getPost,
  getComments,
  getLikeStatus,
  getSaveStatus,
  getSavedPostIds,
  getFollowStatus,
  setFollow,
  setLike,
  setSave,
  postComment,
  removeComment,
  getCommentLikeStatus,
  setCommentLike,
  publishPost,
  updatePost,
  deletePost,
  postView,
  creatorView,
  normalizeImageUrl,
  getSessionCreatorId,
  isCurrentUserId,
} from "../services/communityService";
import { errorMessage } from "../services/apiErrors";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useLocation } from "react-router-dom";
import { getCommunityData } from "../services/communityService";
import {
  readCommunityState,
  writeCommunityState,
} from "../services/communityStateService";
import { useAuth } from "../hooks/useAuth";
const CommunityContext = createContext(null);

function updateCommentTree(comments, commentId, isLiked) {
  return comments.map((comment) => {
    if (comment.id === commentId) {
      return {
        ...comment,
        likeCount: Math.max(0, (comment.likeCount || 0) + (isLiked ? -1 : 1)),
      };
    }
    return {
      ...comment,
      replies: comment.replies
        ? updateCommentTree(comment.replies, commentId, isLiked)
        : comment.replies,
    };
  });
}

export function CommunityProvider({ children }) {
  return communityIsLive() ? <LiveCommunityProvider>{children}</LiveCommunityProvider> : <MockCommunityProvider>{children}</MockCommunityProvider>;
}
function LiveCommunityProvider({ children }) {
  const { session } = useAuth();
  const location = useLocation();
  const [data, setData] = useState({ posts: [], creators: [], likedIds: [], followingIds: [], savedIds: [], likedCommentIds: [], draft: null });
  const [status, setStatus] = useState("loading");
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const [busy, setBusy] = useState(false);
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const inFlight = useRef(false);

  useEffect(() => {
    setActionError("");
  }, [location.pathname]);

  const merge = useCallback((posts, creators = []) => setData((current) => ({ ...current, posts: [...new Map([...current.posts, ...posts].map((post) => [post.id, post])).values()], creators: [...new Map([...current.creators, ...creators].map((person) => [person.id, person])).values()] })), []);
  useEffect(() => {
    let active = true;
    getPosts().then(async (result) => {
      if (!active) return;
      let userSavedIds = [];
      if (session) {
        try {
          const ids = await getSavedPostIds();
          userSavedIds = (ids || []).map(String);
        } catch {
          userSavedIds = [];
        }
      }
      if (!active) return;
      setData({ posts: result.items.map(postView), creators: [...new Map(result.items.map((post) => [String(post.authorId), creatorView(post.authorId, post.authorName)])).values()], likedIds: [], followingIds: [], savedIds: userSavedIds, likedCommentIds: [], draft: null });
      setPage(1); setTotal(result.totalCount); setStatus("ready");
    }).catch((failure) => { if (active) { setError(errorMessage(failure)); setStatus("error"); } });
    return () => { active = false; };
  }, [session?.id]);
  const perform = useCallback(async (task, rethrow = false) => {
    if (inFlight.current) return null;
    inFlight.current = true; setBusy(true); setActionError("");
    try { return await task(); }
    catch (failure) { setActionError(errorMessage(failure)); if (rethrow) throw failure; return null; }
    finally { inFlight.current = false; setBusy(false); }
  }, []);
  const loadPost = useCallback(async (id) => {
    try {
      const post = await getPost(id);
      const mapped = postView(post);
      const people = [creatorView(post.authorId, post.authorName)];
      if (session) {
        // Comment reads are authenticated; never substitute demo comments.
        const comments = await getComments(id);
        const rawItems = comments.items || [];
        const commentMap = new Map();
        const rootComments = [];

        rawItems.forEach((c) => {
          commentMap.set(String(c.commentId), {
            id: String(c.commentId),
            authorId: String(c.userId),
            authorName: c.userName,
            authorAvatar: normalizeImageUrl(c.userAvatar),
            text: c.content,
            createdAt: c.createdAt,
            likeCount: c.totalLikes || 0,
            replies: [],
          });
        });

        rawItems.forEach((c) => {
          const node = commentMap.get(String(c.commentId));
          if (c.parentCommentId && commentMap.has(String(c.parentCommentId))) {
            commentMap.get(String(c.parentCommentId)).replies.push(node);
          } else {
            rootComments.push(node);
          }
        });

        mapped.comments = rootComments;
        const likeStates = await Promise.all(rawItems.map((c) => getCommentLikeStatus(id, c.commentId)));
        setData((current) => ({ ...current, likedCommentIds: [
          ...current.likedCommentIds.filter((key) => !commentMap.has(key)),
          ...likeStates.filter((s) => s.isLiked).map((s) => String(s.commentId)),
        ] }));
        people.push(...rawItems.map((comment) => creatorView(comment.userId, comment.userName, comment.userAvatar)));
        const liked = await getLikeStatus(id);
        const followed = isCurrentUserId(session, post.authorId)
          ? { isFollowing: false }
          : await getFollowStatus(post.authorId);
        let postIsSaved = false;
        try {
          const saveStatus = await getSaveStatus(id);
          postIsSaved = !!saveStatus.isSaved;
        } catch {
          postIsSaved = false;
        }
        setData((current) => ({
          ...current,
          likedIds: liked.isLiked ? [...new Set([...current.likedIds, String(id)])] : current.likedIds.filter((key) => key !== String(id)),
          followingIds: followed.isFollowing ? [...new Set([...current.followingIds, String(post.authorId)])] : current.followingIds.filter((key) => key !== String(post.authorId)),
          savedIds: postIsSaved ? [...new Set([...current.savedIds, String(id)])] : current.savedIds.filter((key) => key !== String(id))
        }));
      }
      merge([mapped], people);
    } catch (failure) { setActionError(errorMessage(failure)); }
  }, [session, merge]);
  const refreshFollowStatus = useCallback(async (id) => {
    const result = await getFollowStatus(id);
    setData((current) => ({
      ...current,
      followingIds: result.isFollowing
        ? [...new Set([...current.followingIds, String(id)])]
        : current.followingIds.filter((key) => key !== String(id)),
    }));
  }, []);
  const value = {
    ...data, status, error, busy, isLive: true,
    actionError,
    clearActionError: () => setActionError(""),
    creators: [
      ...new Map(
        [
          ...data.creators,
          {
            id: getSessionCreatorId(session),
            name: session?.name || "",
            avatar: normalizeImageUrl(session?.avatar),
            handle: session?.username ? `@${session.username}` : "",
          },
        ].map((person) => [String(person.id), person]),
      ).values(),
    ],
    loadPost,
    refreshFollowStatus,
    hasMore: data.posts.length < total,
    loadMore: () => perform(async () => { const next = await getPosts(page + 1); merge(next.items.map(postView), next.items.map((post) => creatorView(post.authorId, post.authorName))); setPage(page + 1); setTotal(next.totalCount); }),
    toggleFollow: (id) => perform(async () => {
      if (isCurrentUserId(session, id)) {
        setActionError("Bạn không thể tự theo dõi chính mình.");
        return;
      }
      const current = await getFollowStatus(id);
      const result = await setFollow(id, !current.isFollowing);
      setData((state) => ({ ...state, followingIds: result.isFollowing ? [...new Set([...state.followingIds, String(id)])] : state.followingIds.filter((key) => key !== String(id)) }));
      return result;
    }),
    toggleLike: (id) => perform(async () => { const current = await getLikeStatus(id); const result = await setLike(id, !current.isLiked); setData((state) => ({ ...state, likedIds: result.isLiked ? [...new Set([...state.likedIds, String(id)])] : state.likedIds.filter((key) => key !== String(id)), posts: state.posts.map((post) => post.id === String(id) ? { ...post, likeCount: result.totalLikes } : post) })); }),
    addPost: (input) => perform(async () => { const post = await publishPost(input); merge([postView(post)], [creatorView(post.authorId, post.authorName)]); return String(post.postId); }, true),
    editPost: (id, payload) => perform(async () => {
      const updated = await updatePost(id, payload);
      const mapped = postView(updated);
      setData((state) => ({
        ...state,
        posts: state.posts.map((p) => (p.id === String(id) ? { ...p, ...mapped, comments: p.comments } : p)),
      }));
      return mapped;
    }, true),
    removePost: (id) => perform(async () => {
      await deletePost(id);
      setData((state) => ({
        ...state,
        posts: state.posts.filter((p) => p.id !== String(id)),
        savedIds: state.savedIds.filter((key) => key !== String(id)),
        likedIds: state.likedIds.filter((key) => key !== String(id)),
      }));
      setTotal((count) => Math.max(0, count - 1));
      return true;
    }, true),
    addComment: (id, text) => perform(async () => { await postComment(id, text); await loadPost(id); return true; }),
    deleteComment: (postId, id) => perform(async () => { await removeComment(postId, id); await loadPost(postId); }),
    addReply: (postId, commentId, text) => perform(async () => { await postComment(postId, text, Number(commentId)); await loadPost(postId); return true; }),
    toggleCommentLike: (commentId) => perform(async () => {
      const containsComment = (comments) => comments.some((c) => c.id === String(commentId) || containsComment(c.replies || []));
      const post = data.posts.find((p) => containsComment(p.comments || []));
      if (!post) throw new Error("Không tìm thấy bình luận.");
      const state = await getCommentLikeStatus(post.id, commentId);
      await setCommentLike(post.id, commentId, !state.isLiked);
      await loadPost(post.id);
    }),
    toggleSave: (id) => perform(async () => {
      if (!session) {
        setActionError("Vui lòng đăng nhập để lưu bài viết.");
        return;
      }
      const isCurrentlySaved = data.savedIds.includes(String(id));
      const result = await setSave(id, !isCurrentlySaved);
      setData((state) => ({
        ...state,
        savedIds: result.isSaved
          ? [...new Set([...state.savedIds, String(id)])]
          : state.savedIds.filter((key) => key !== String(id))
      }));
    }),
    saveDraft: (draft) => { setData((current) => ({ ...current, draft })); },
    clearDraft: () => setData((current) => ({ ...current, draft: null })),
  };
  return (
    <CommunityContext.Provider value={value}>
      {busy && <p role="status" className="px-5 py-2 text-xs text-muted">Đang cập nhật máy chủ…</p>}
      {actionError && location.pathname.startsWith("/community") && (
        <div className="mx-auto my-2 flex max-w-7xl items-center justify-between rounded-md bg-danger-soft px-4 py-2 text-xs text-danger">
          <span>{actionError}</span>
          <button type="button" onClick={() => setActionError("")} className="font-bold">✕</button>
        </div>
      )}
      {children}
    </CommunityContext.Provider>
  );
}

function MockCommunityProvider({ children }) {
  const { session } = useAuth();
  const [community, setCommunity] = useState({
    posts: [],
    creators: [],
    followingIds: [],
    likedIds: [],
    savedIds: [],
    likedCommentIds: [],
    draft: null,
  });
  const [status, setStatus] = useState("loading");
  const [error, setError] = useState("");
  const persistedCommunity = useRef(null);

  useEffect(() => {
    let active = true;
    async function loadCommunity() {
      try {
        const data = await getCommunityData();
        const stored = readCommunityState();
        if (!active) return;
        setCommunity({
          ...data,
          posts: stored?.posts || data.posts,
          followingIds: stored?.followingIds || [],
          likedIds: stored?.likedIds || [],
          savedIds: stored?.savedIds || [],
          likedCommentIds: stored?.likedCommentIds || [],
          draft: stored?.draft || null,
        });
        setStatus("ready");
      } catch (loadError) {
        if (!active) return;
        setError(
          loadError instanceof Error
            ? loadError.message
            : "Không thể tải dữ liệu cộng đồng.",
        );
        setStatus("error");
      }
    }
    loadCommunity();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (status !== "ready" || persistedCommunity.current === community) return;
    try {
      writeCommunityState(community);
      persistedCommunity.current = community;
    } catch (storageError) {
      // Persistence failures must be surfaced to the user from this synchronization effect.
      // oxlint-disable-next-line react/set-state-in-effect
      setError(
        storageError instanceof Error
          ? storageError.message
          : "Không thể lưu thay đổi cộng đồng.",
      );
      setStatus("error");
    }
  }, [community, status]);

  const toggleFollow = useCallback((creatorId) => {
    setCommunity((current) => ({
      ...current,
      followingIds: current.followingIds.includes(creatorId)
        ? current.followingIds.filter((id) => id !== creatorId)
        : [...current.followingIds, creatorId],
    }));
  }, []);

  const toggleLike = useCallback((postId) => {
    setCommunity((current) => {
      const liked = current.likedIds.includes(postId);
      return {
        ...current,
        likedIds: liked
          ? current.likedIds.filter((id) => id !== postId)
          : [...current.likedIds, postId],
        posts: current.posts.map((post) =>
          post.id === postId
            ? {
                ...post,
                likeCount: Math.max(0, post.likeCount + (liked ? -1 : 1)),
              }
            : post,
        ),
      };
    });
  }, []);

  const toggleSave = useCallback((postId) => {
    setCommunity((current) => ({
      ...current,
      savedIds: current.savedIds.includes(postId)
        ? current.savedIds.filter((id) => id !== postId)
        : [...current.savedIds, postId],
    }));
  }, []);

  const saveDraft = useCallback((draftInput) => {
    const nextCommunity = {
      ...community,
      draft: {
        ...draftInput,
        id: community.draft?.id || `draft-${crypto.randomUUID()}`,
        updatedAt: new Date().toISOString(),
      },
    };
    // Commit storage before accepting the draft or letting the form report success.
    // A failed write leaves the previous draft and the editor available for retry.
    writeCommunityState(nextCommunity);
    persistedCommunity.current = nextCommunity;
    setCommunity(nextCommunity);
  }, [community]);

  const clearDraft = useCallback(() => {
    setCommunity((current) => ({ ...current, draft: null }));
  }, []);

  const addPost = useCallback((postInput) => {
    const newPost = {
      ...postInput,
      id: `post-${crypto.randomUUID()}`,
      authorId: "current-user",
      createdAt: new Date().toISOString(),
      likeCount: 0,
      commentCount: 0,
      products: postInput.products || [],
      comments: [],
      type: postInput.type || "featured",
    };
    setCommunity((current) => ({
      ...current,
      posts: [newPost, ...current.posts],
    }));
    return newPost.id;
  }, []);

  const addComment = useCallback((postId, text) => {
    const newComment = {
      id: `comment-${crypto.randomUUID()}`,
      authorId: "current-user",
      text,
      createdAt: new Date().toISOString(),
    };
    setCommunity((current) => ({
      ...current,
      posts: current.posts.map((post) =>
        post.id === postId
          ? {
              ...post,
              comments: [...post.comments, newComment],
              commentCount: post.commentCount + 1,
            }
          : post,
      ),
    }));
  }, []);

  const addReply = useCallback((postId, commentId, text) => {
    const reply = {
      id: `comment-${crypto.randomUUID()}`,
      authorId: "current-user",
      text,
      createdAt: new Date().toISOString(),
      replies: [],
    };
    setCommunity((current) => ({
      ...current,
      posts: current.posts.map((post) =>
        post.id === postId
          ? {
              ...post,
              comments: post.comments.map((comment) =>
                comment.id === commentId
                  ? {
                      ...comment,
                      replies: [...(comment.replies || []), reply],
                    }
                  : comment,
              ),
              commentCount: post.commentCount + 1,
            }
          : post,
      ),
    }));
  }, []);

  const toggleCommentLike = useCallback((commentId) => {
    setCommunity((current) => {
      const liked = current.likedCommentIds.includes(commentId);
      return {
        ...current,
        likedCommentIds: liked
          ? current.likedCommentIds.filter((id) => id !== commentId)
          : [...current.likedCommentIds, commentId],
        posts: current.posts.map((post) => ({
          ...post,
          comments: updateCommentTree(post.comments, commentId, liked),
        })),
      };
    });
  }, []);

  const creators = useMemo(() => community.creators.map((creator) => (
    creator.id === "current-user" && session
      ? {
          ...creator,
          name: session.name || creator.name,
          handle: session.username ? `@${session.username}` : creator.handle,
          avatar: session.avatar ? normalizeImageUrl(session.avatar) : creator.avatar,
          bio: session.bio || creator.bio,
        }
      : creator
  )), [community.creators, session]);

  const editPost = useCallback((id, payload) => {
    setCommunity((current) => ({
      ...current,
      posts: current.posts.map((p) =>
        p.id === String(id)
          ? {
              ...p,
              caption: payload.caption ?? p.caption,
              title: (payload.caption ?? p.caption).slice(0, 80),
              image: payload.imageUrls?.[0] || p.image,
            }
          : p,
      ),
    }));
  }, []);

  const removePost = useCallback((id) => {
    setCommunity((current) => ({
      ...current,
      posts: current.posts.filter((p) => p.id !== String(id)),
      savedIds: current.savedIds.filter((key) => key !== String(id)),
      likedIds: current.likedIds.filter((key) => key !== String(id)),
    }));
  }, []);

  const value = useMemo(
    () => ({
      ...community,
      creators,
      status,
      error,
      toggleFollow,
      toggleLike,
      toggleSave,
      addPost,
      editPost,
      removePost,
      addComment,
      addReply,
      toggleCommentLike,
      saveDraft,
      clearDraft,
    }),
    [
      community,
      creators,
      status,
      error,
      toggleFollow,
      toggleLike,
      toggleSave,
      addPost,
      editPost,
      removePost,
      addComment,
      addReply,
      toggleCommentLike,
      saveDraft,
      clearDraft,
    ],
  );

  return (
    <CommunityContext.Provider value={value}>
      {children}
    </CommunityContext.Provider>
  );
}

// oxlint-disable-next-line react/only-export-components
export function useCommunity() {
  const context = useContext(CommunityContext);
  if (!context) throw new Error("useCommunity requires CommunityProvider");
  return context;
}
