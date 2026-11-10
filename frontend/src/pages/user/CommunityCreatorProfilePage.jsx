import { ArrowLeft, FileText, UserRoundPlus } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, Navigate, useParams } from "react-router-dom";
import Button from "../../components/common/Button";
import Card from "../../components/common/Card";
import CommunityPostCard from "../../components/community/CommunityPostCard";
import { useCommunity } from "../../contexts/CommunityContext";
import { useAuth } from "../../hooks/useAuth";
import { creatorView, emptyImage, getPosts, postView } from "../../services/communityService";

export default function CommunityCreatorProfilePage() {
  const { creatorId } = useParams();
  return <CreatorProfile key={creatorId} creatorId={creatorId} />;
}

function CreatorProfile({ creatorId }) {
  const { session } = useAuth();
  const { creators, posts, followingIds, toggleFollow, refreshFollowStatus, status, error, isLive } = useCommunity();
  const validLiveId = /^\d+$/.test(creatorId || "") && Number(creatorId) > 0;
  const [authorPage, setAuthorPage] = useState({ items: [], page: 0, totalCount: 0, loading: isLive && validLiveId, error: "" });
  const [followPending, setFollowPending] = useState(false);
  const [followChecking, setFollowChecking] = useState(isLive && validLiveId);
  const [followError, setFollowError] = useState("");
  const creator = creators.find((item) => String(item.id) === creatorId)
    || (isLive && authorPage.items[0] ? creatorView(creatorId, authorPage.items[0].authorName) : null);
  const creatorPosts = isLive ? authorPage.items.map(postView) : posts.filter((post) => String(post.authorId) === creatorId);
  const isSelf = creatorId === "current-user" || creatorId === String(session?.id || session?.userId);
  const isFollowing = followingIds.includes(creatorId);

  useEffect(() => {
    if (!isLive || !validLiveId || isSelf) return;
    let active = true;
    getPosts(1, Number(creatorId))
      .then((result) => {
        if (active) setAuthorPage({ items: result.items, page: 1, totalCount: result.totalCount, loading: false, error: "" });
      })
      .catch((failure) => {
        if (active) setAuthorPage((current) => ({ ...current, loading: false, error: failure.message }));
      });
    return () => { active = false; };
  }, [creatorId, isLive, isSelf, validLiveId]);

  useEffect(() => {
    if (!isLive || !validLiveId || isSelf || status === "loading") return;
    let active = true;
    refreshFollowStatus(creatorId)
      .catch(() => { if (active) setFollowError("Không thể kiểm tra trạng thái theo dõi."); })
      .finally(() => { if (active) setFollowChecking(false); });
    return () => { active = false; };
  }, [creatorId, isLive, isSelf, validLiveId, status, refreshFollowStatus]);

  async function loadMorePosts() {
    setAuthorPage((current) => ({ ...current, loading: true, error: "" }));
    try {
      const result = await getPosts(authorPage.page + 1, Number(creatorId));
      setAuthorPage((current) => ({
        items: [...current.items, ...result.items],
        page: result.page,
        totalCount: result.totalCount,
        loading: false,
        error: "",
      }));
    } catch (failure) {
      setAuthorPage((current) => ({ ...current, loading: false, error: failure.message }));
    }
  }

  async function handleFollow() {
    setFollowPending(true);
    setFollowError("");
    try {
      const result = await toggleFollow(creatorId);
      if (isLive && !result) setFollowError("Không thể cập nhật trạng thái theo dõi. Vui lòng thử lại.");
    } finally {
      setFollowPending(false);
    }
  }

  if (isSelf) return <Navigate to="/profile" replace />;

  if (status === "loading" || (isLive && authorPage.loading && authorPage.page === 0)) {
    return <p className="mx-auto max-w-5xl px-5 py-12 text-sm text-muted">Đang tải trang cá nhân…</p>;
  }

  if ((!isLive && status === "error") || (isLive && authorPage.error && authorPage.page === 0)) {
    return <p role="alert" className="mx-auto max-w-5xl px-5 py-12 text-sm text-danger">{authorPage.error || error}</p>;
  }

  if (!creator) {
    return (
      <div className="mx-auto max-w-5xl px-5 py-12">
        <Link to="/community" className="inline-flex items-center gap-2 text-sm text-primary hover:underline">
          <ArrowLeft size={16} aria-hidden="true" />
          Quay lại cộng đồng
        </Link>
        <Card className="mt-6 text-center">
          <h1 className="font-serif text-2xl font-bold text-ink">Không tìm thấy trang cá nhân</h1>
          <p className="mt-2 text-sm text-muted">Người dùng này có thể không còn hoạt động hoặc chưa được tải vào bảng tin.</p>
        </Card>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl px-5 py-10">
      <Link to="/community" className="inline-flex items-center gap-2 text-sm text-primary hover:underline">
        <ArrowLeft size={16} aria-hidden="true" />
        Quay lại cộng đồng
      </Link>

      <Card className="mt-6">
        <div className="flex flex-col items-start gap-5 sm:flex-row sm:items-center">
          <img
            src={creator.avatar || emptyImage}
            alt={creator.name}
            className="size-20 rounded-full object-cover"
            onError={(event) => { event.currentTarget.src = emptyImage; }}
          />
          <div className="min-w-0 flex-1">
            <h1 className="font-serif text-3xl font-bold text-ink">{creator.name}</h1>
            <p className="mt-1 text-sm text-muted">{creator.handle}</p>
            {creator.bio && <p className="mt-3 max-w-2xl text-sm leading-6 text-muted">{creator.bio}</p>}
          </div>
          {!isSelf && (
            <Button
              variant={isFollowing ? "outline" : "primary"}
              size="sm"
              icon={<UserRoundPlus size={14} aria-hidden="true" />}
              onClick={handleFollow}
              disabled={followPending || followChecking}
            >
              {isFollowing ? "Đang theo dõi" : "Theo dõi"}
            </Button>
          )}
        </div>
        {followError && <p role="alert" className="mt-3 text-xs text-danger">{followError}</p>}
      </Card>

      <div className="mt-8 flex items-center gap-2">
        <FileText size={18} className="text-primary" aria-hidden="true" />
        <h2 className="font-serif text-2xl font-bold text-ink">Bài đăng của {creator.name}</h2>
      </div>

      {creatorPosts.length > 0 ? (
        <div className="mt-4 grid gap-6 lg:grid-cols-2">
          {creatorPosts.map((post) => (
            <CommunityPostCard key={post.id} post={post} creator={creator} />
          ))}
        </div>
      ) : (
        <Card className="mt-4 text-center">
          <p className="text-sm text-muted">Người dùng này chưa có bài đăng nào.</p>
        </Card>
      )}
      {isLive && authorPage.page > 0 && authorPage.items.length < authorPage.totalCount && (
        <div className="mt-6 text-center">
          <Button variant="outline" onClick={loadMorePosts} disabled={authorPage.loading}>
            {authorPage.loading ? "Đang tải…" : "Xem thêm bài đăng"}
          </Button>
        </div>
      )}
      {isLive && authorPage.page > 0 && authorPage.error && (
        <p role="alert" className="mt-3 text-center text-xs text-danger">{authorPage.error}</p>
      )}
    </div>
  );
}
