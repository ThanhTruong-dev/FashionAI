import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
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
          avatar: session.avatar || creator.avatar,
          bio: session.bio || creator.bio,
        }
      : creator
  )), [community.creators, session]);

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
