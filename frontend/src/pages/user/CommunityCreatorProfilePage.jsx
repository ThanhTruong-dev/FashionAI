import { ArrowLeft, FileText, UserRoundPlus } from "lucide-react";
import { Link, Navigate, useParams } from "react-router-dom";
import Button from "../../components/common/Button";
import Card from "../../components/common/Card";
import CommunityPostCard from "../../components/community/CommunityPostCard";
import { useCommunity } from "../../contexts/CommunityContext";
import { useAuth } from "../../hooks/useAuth";
import { emptyImage } from "../../services/communityService";

export default function CommunityCreatorProfilePage() {
  const { creatorId } = useParams();
  const { session } = useAuth();
  const { creators, posts, followingIds, toggleFollow, status, error } = useCommunity();
  const creator = creators.find((item) => String(item.id) === creatorId);
  const creatorPosts = posts.filter((post) => String(post.authorId) === creatorId);
  const isSelf = creatorId === "current-user" || creatorId === String(session?.id || session?.userId);
  const isFollowing = creator ? followingIds.includes(creator.id) : false;

  if (isSelf) return <Navigate to="/profile" replace />;

  if (status === "loading") {
    return <p className="mx-auto max-w-5xl px-5 py-12 text-sm text-muted">Đang tải trang cá nhân…</p>;
  }

  if (status === "error") {
    return <p role="alert" className="mx-auto max-w-5xl px-5 py-12 text-sm text-danger">{error}</p>;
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
              onClick={() => toggleFollow(creator.id)}
            >
              {isFollowing ? "Đang theo dõi" : "Theo dõi"}
            </Button>
          )}
        </div>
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
    </div>
  );
}
