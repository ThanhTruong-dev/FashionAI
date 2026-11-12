import formatPrice from "../../utils/formatPrice";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../../hooks/useAuth";
import { emptyImage } from "../../services/communityService";
import {
  ArrowUpRight,
  Check,
  CircleAlert,
  Compass,
  Hash,
  Heart,
  Plus,
  Search,
  Sparkles,
  UsersRound,
} from "lucide-react";
import Badge from "../../components/common/Badge";
import Button from "../../components/common/Button";
import Card from "../../components/common/Card";
import Input from "../../components/common/Input";
import CommunityPostCard from "../../components/community/CommunityPostCard";
import { useCommunity } from "../../contexts/CommunityContext";
import {
  communityStyles,
  communityTabs,
  communityTopics,
  sponsoredProduct,
} from "../../mocks/communityData";

function StatusMessage({ title, children, icon }) {
  return (
    <Card className="py-12 text-center">
      <div className="mx-auto mb-3 grid size-11 place-items-center rounded-full bg-primary-soft text-primary">
        {icon}
      </div>
      <h2 className="font-semibold text-ink">{title}</h2>
      <p className="mx-auto mt-2 max-w-md text-sm text-muted">{children}</p>
    </Card>
  );
}

export default function CommunityPage() {
  const { session } = useAuth();
  const {
    isLive, hasMore, loadMore, busy,
    posts,
    creators,
    followingIds,
    status,
    error,
    toggleFollow,
  } = useCommunity();
  const [activeTab, setActiveTab] = useState("for-you");
  const [selectedStyle, setSelectedStyle] = useState("");
  const [query, setQuery] = useState("");

  const filteredPosts = useMemo(() => {
    const normalizedQuery = query.trim().toLocaleLowerCase("vi");
    let result = [...posts];
    if (activeTab === "following") {
      result = result.filter((post) => followingIds.includes(post.authorId));
    } else if (activeTab === "trending") {
      result.sort((a, b) => b.likeCount - a.likeCount);
    } else if (activeTab === "latest") {
      result.sort(
        (a, b) => new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime(),
      );
    } else {
      result.sort(
        (a, b) => new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime(),
      );
    }
    if (selectedStyle) {
      result = result.filter((post) => post.styles.includes(selectedStyle));
    }
    if (normalizedQuery) {
      result = result.filter((post) => {
        const creator = creators.find((item) => item.id === post.authorId);
        const haystack = [
          post.title,
          post.caption,
          creator?.name,
          creator?.handle,
          ...post.hashtags,
        ]
          .join(" ")
          .toLocaleLowerCase("vi");
        return haystack.includes(normalizedQuery.replace(/^#/, ""));
      });
    }
    return result;
  }, [activeTab, creators, followingIds, posts, query, selectedStyle]);

  if (status === "loading") {
    return (
      <div className="mx-auto max-w-7xl px-5 py-16 text-center text-sm text-muted">
        <span className="inline-flex items-center gap-2">
          <span className="size-4 animate-spin rounded-full border-2 border-primary border-t-transparent" />
          Đang tải bảng tin cộng đồng…
        </span>
      </div>
    );
  }

  if (status === "error") {
    return (
      <div className="mx-auto max-w-3xl px-5 py-12">
        <StatusMessage
          title="Chưa thể tải cộng đồng"
          icon={<CircleAlert size={20} />}
        >
          {error}
        </StatusMessage>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-[1440px] px-4 py-8 sm:px-7 lg:px-10 lg:py-10">
      <div className="mb-7 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="mb-2 inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-[0.16em] text-primary">
            <Sparkles size={14} aria-hidden="true" />
            FashionAI community
          </p>
          <h1 className="font-serif text-3xl font-bold text-ink sm:text-4xl">
            Cảm hứng từ cộng đồng
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-muted">
            Khám phá cách mọi người biến những món đồ quen thuộc thành phong cách
            riêng.
          </p>
        </div>
        <Button to="/community/create" icon={<Plus size={17} aria-hidden="true" />}>
          Tạo bài đăng
        </Button>
      </div>

      <div className="mb-6">
        <div className="relative max-w-2xl">
          <Input
            label="Tìm kiếm cộng đồng"
            className="[&_input]:pl-10"
            placeholder="Tìm bài viết, tác giả hoặc #hashtag"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            aria-label="Tìm kiếm bài viết, tác giả hoặc hashtag"
            autoComplete="off"
          />
          <Search
            size={17}
            className="pointer-events-none absolute top-[38px] left-3 text-muted"
            aria-hidden="true"
          />
        </div>
      </div>

      <div className="grid items-start gap-5 xl:grid-cols-[230px_minmax(0,1fr)_278px]">
        <aside className="order-2 space-y-4 xl:order-none">
          <Card className="p-4">
            <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold">
              <Compass size={16} className="text-primary" aria-hidden="true" />
              Khám phá gu
            </h2>
            <div className="flex flex-wrap gap-2 xl:flex-col">
              {communityStyles.map((style) => {
                const active = selectedStyle === style;
                return (
                  <button
                    key={style}
                    type="button"
                    onClick={() => setSelectedStyle(active ? "" : style)}
                    aria-pressed={active}
                    className={`rounded-full border px-3 py-2 text-left text-xs transition xl:rounded-md ${active ? "border-primary bg-primary-soft font-semibold text-primary" : "border-line text-muted hover:border-primary hover:text-primary"}`}
                  >
                    {style}
                  </button>
                );
              })}
            </div>
          </Card>

          <Card className="p-4">
            <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold">
              <Hash size={16} className="text-primary" aria-hidden="true" />
              Chủ đề hôm nay
            </h2>
            <div className="space-y-3">
              {communityTopics.map((topic) => (
                <button
                  type="button"
                  key={topic.tag}
                  onClick={() => setQuery(`#${topic.tag}`)}
                  className="block w-full text-left hover:text-primary"
                >
                  <span className="block text-xs font-semibold">#{topic.tag}</span>
                  <span className="mt-0.5 block text-[11px] text-muted">
                    {topic.posts} bài đăng
                  </span>
                </button>
              ))}
            </div>
          </Card>

          <Card className="bg-primary-soft/50 p-4">
            <h2 className="mb-2 flex items-center gap-2 text-sm font-semibold">
              <Heart size={16} className="text-primary" aria-hidden="true" />
              Hồ sơ sở thích
            </h2>
            <p className="text-xs leading-5 text-muted">
              Gợi ý dựa trên gu bạn đã chọn và những bài viết bạn tương tác.
            </p>
            <div className="mt-3 flex flex-wrap gap-1.5">
              <Badge variant="primary">Minimalist</Badge>
              <Badge variant="neutral">Classic</Badge>
            </div>
          </Card>
        </aside>

        <main className="order-1 min-w-0 space-y-4 xl:order-none">
          <div className="flex gap-1 overflow-x-auto border-b border-line">
            {communityTabs.map((tab) => (
              <button
                type="button"
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                aria-pressed={activeTab === tab.id}
                className={`shrink-0 border-b-2 px-3 py-3 text-xs font-medium transition sm:px-4 sm:text-sm ${activeTab === tab.id ? "border-primary text-primary" : "border-transparent text-muted hover:text-ink"}`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {filteredPosts.length ? (
            <div className="space-y-5">
              {filteredPosts.map((post, index) => {
                const creator = creators.find(
                  (item) => item.id === post.authorId,
                );
                return creator ? (
                  <CommunityPostCard
                    key={post.id}
                    post={post}
                    creator={creator}
                    compact={post.type === "horizontal" || index > 0}
                  />
                ) : null;
              })}
            </div>
          ) : (
            <StatusMessage
              title={!posts.length ? "Cộng đồng chưa có bài đăng" : "Chưa tìm thấy bài viết phù hợp"}
              icon={<Search size={20} />}
            >
              {!posts.length ? "Hãy chọn Tạo bài đăng để chia sẻ outfit đầu tiên với cộng đồng." : activeTab === "following" && !followingIds.length
                ? "Theo dõi một vài nhà sáng tạo để xem bài đăng của họ tại đây."
                : "Thử từ khóa khác hoặc bỏ bộ lọc phong cách đang chọn."}
            </StatusMessage>
          )}
        </main>

        <aside className="order-3 space-y-4">
          {!isLive && <Card className="overflow-hidden p-0">
            <div className="flex items-center justify-between px-4 pt-4">
              <h2 className="text-sm font-semibold">Được tài trợ</h2>
              <Badge variant="neutral">Ưu tiên</Badge>
            </div>
            <img
              src={sponsoredProduct.image}
              alt={sponsoredProduct.name}
              className="mt-3 aspect-[4/3] w-full object-cover"
              loading="lazy"
            />
            <div className="space-y-2 p-4">
              <p className="text-xs text-muted">{sponsoredProduct.brand}</p>
              <h3 className="text-sm font-semibold">{sponsoredProduct.name}</h3>
              <p className="font-semibold text-primary">
                {formatPrice(sponsoredProduct.price)}
              </p>
              <a
                href={sponsoredProduct.shopUrl}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-xs font-semibold text-primary hover:underline"
              >
                Xem cửa hàng <ArrowUpRight size={14} aria-hidden="true" />
              </a>
            </div>
          </Card>}

          <Card className="p-4">
            <h2 className="mb-4 flex items-center gap-2 text-sm font-semibold">
              <UsersRound size={16} className="text-primary" aria-hidden="true" />
              Nhà sáng tạo gợi ý
            </h2>
            <div className="space-y-4">
              {creators
                .filter((creator) => creator.id !== "current-user" && String(creator.id) !== String(session?.id || session?.userId))
                .slice(0, 3)
                .map((creator) => {
                  const following = followingIds.includes(creator.id);
                  return (
                    <div key={creator.id} className="flex items-center gap-2.5">
                      <img
                        src={creator.avatar || emptyImage}
                        alt=""
                        className="size-9 shrink-0 rounded-full object-cover"
                        loading="lazy"
                        onError={(e) => { e.currentTarget.src = emptyImage; }}
                      />
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-xs font-semibold">
                          {creator.name}
                        </p>
                        <p className="truncate text-[11px] text-muted">
                          {creator.handle}
                        </p>
                      </div>
                      <Button
                        variant={following ? "outline" : "ghost"}
                        size="sm"
                        icon={following ? <Check size={13} /> : <Plus size={13} />}
                        onClick={() => toggleFollow(creator.id)}
                        aria-label={`${following ? "Bỏ theo dõi" : "Theo dõi"} ${creator.name}`}
                      >
                        {following ? "Đang theo dõi" : "Theo dõi"}
                      </Button>
                    </div>
                  );
                })}
            </div>
            <Link
              to="/community?tab=following"
              className="mt-4 block text-center text-xs font-semibold text-primary hover:underline"
              onClick={() => setActiveTab("following")}
            >
              Xem bảng tin đang theo dõi
            </Link>
          </Card>
        </aside>
      </div>
      {hasMore && <Button className="mt-4" onClick={loadMore} loading={busy}>Tải thêm bài viết</Button>}
    </div>
  );
}
