`import { useMemo, useState } from "react";
import {
  ArrowRight,
  Heart,
  Search,
  Sparkles,
  X,
} from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import Button from "../../components/common/Button";
import Card from "../../components/common/Card";
import Select from "../../components/common/Select";
import CommunityPostCard from "../../components/community/CommunityPostCard";
import CommunityImage from "../../components/community/CommunityImage";
import communityPosts, {
  communityOccasions,
  communityStyles,
} from "../../mocks/community";

const sortOptions = [
  { value: "latest", label: "Mới nhất" },
  { value: "popular", label: "Nổi bật" },
];

export default function Community() {
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [style, setStyle] = useState("");
  const [occasion, setOccasion] = useState("");
  const [sort, setSort] = useState("latest");
  const [liked, setLiked] = useState({});
  const [saved, setSaved] = useState({});
  const [notice, setNotice] = useState("");

  const filteredPosts = useMemo(() => {
    const normalizedQuery = query.trim().toLocaleLowerCase("vi");
    const posts = communityPosts.filter((post) => {
      const matchesStyle = !style || post.style === style;
      const matchesOccasion = !occasion || post.occasion === occasion;
      const searchableText = [
        post.author,
        post.description,
        post.style,
        post.occasion,
        ...post.products.map((product) => product.name),
      ]
        .join(" ")
        .toLocaleLowerCase("vi");
      return (
        matchesStyle &&
        matchesOccasion &&
        (!normalizedQuery || searchableText.includes(normalizedQuery))
      );
    });
    return posts.sort((first, second) =>
      sort === "popular"
        ? second.likes - first.likes
        : first.postedMinutes - second.postedMinutes,
    );
  }, [occasion, query, sort, style]);

  const trendingPosts = useMemo(
    () => [...communityPosts].sort((a, b) => b.likes - a.likes).slice(0, 3),
    [],
  );

  async function sharePost(post) {
    const shareUrl = `${window.location.origin}/community/${post.id}`;
    try {
      if (navigator.share) {
        await navigator.share({
          title: `Outfit ${post.style} từ cộng đồng FashionAI`,
          text: post.description,
          url: shareUrl,
        });
        setNotice("Đã mở tùy chọn chia sẻ.");
      } else if (navigator.clipboard) {
        await navigator.clipboard.writeText(shareUrl);
        setNotice("Đã sao chép liên kết outfit.");
      } else {
        setNotice("Trình duyệt này chưa hỗ trợ chia sẻ liên kết.");
      }
    } catch (error) {
      if (error.name !== "AbortError")
        setNotice("Không thể chia sẻ lúc này. Vui lòng thử lại.");
    }
  }

  return (
    <div className="mx-auto w-full max-w-[1440px] px-4 py-8 sm:px-6 lg:px-8">
      <section className="mb-7 flex flex-col gap-5 border-b border-line pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="mb-2 text-xs font-semibold tracking-[0.16em] text-primary">
            THỂ HIỆN GU CỦA BẠN
          </p>
          <h1 className="font-serif text-3xl font-bold sm:text-4xl">
            Cảm hứng từ cộng đồng
          </h1>
          <p className="mt-3 max-w-2xl text-sm leading-6 text-muted">
            Khám phá cách mọi người phối đồ mỗi ngày, lưu lại ý tưởng bạn yêu
            thích và tìm cảm hứng cho phong cách riêng.
          </p>
        </div>
        <Button
          icon={<Sparkles size={16} aria-hidden="true" />}
          to="/ai-stylist"
          className="shrink-0"
        >
          Phối đồ cùng AI Stylist
        </Button>
      </section>

      <div className="mb-6 grid gap-3 md:grid-cols-[minmax(0,1fr)_180px]">
        <label className="relative block">
          <span className="sr-only">Tìm bài đăng, phong cách hoặc sản phẩm</span>
          <Search
            size={17}
            aria-hidden="true"
            className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted"
          />
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Tìm outfit, phong cách, sản phẩm..."
            className="w-full rounded-md border border-line bg-white py-3 pl-10 pr-3 text-sm outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft"
          />
        </label>
        <Select
          label="Sắp xếp"
          className="hidden md:block"
          options={sortOptions}
          value={sort}
          onChange={(event) => setSort(event.target.value)}
        />
      </div>

      {notice && (
        <div
          className="mb-5 flex items-center justify-between gap-3 rounded-md border border-line bg-white px-4 py-3 text-sm"
          role="status"
        >
          <span>{notice}</span>
          <button
            type="button"
            onClick={() => setNotice("")}
            className="grid size-8 place-items-center rounded text-muted hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary"
            aria-label="Đóng thông báo"
          >
            <X size={16} aria-hidden="true" />
          </button>
        </div>
      )}

      <div className="grid items-start gap-6 lg:grid-cols-[220px_minmax(0,1fr)] xl:grid-cols-[220px_minmax(0,640px)_280px]">
        <aside className="hidden lg:block">
          <Card className="sticky top-5 p-4">
            <h2 className="text-sm font-semibold">Phong cách</h2>
            <div className="mt-3 flex flex-wrap gap-2 lg:flex-col">
              <button
                type="button"
                onClick={() => setStyle("")}
                aria-pressed={!style}
                className={`rounded-md px-3 py-2 text-left text-xs focus-visible:outline-2 focus-visible:outline-primary ${!style ? "bg-primary-soft font-semibold text-primary" : "text-neutral hover:bg-neutral-soft"}`}
              >
                Tất cả phong cách
              </button>
              {communityStyles.map((item) => (
                <button
                  type="button"
                  key={item}
                  onClick={() => setStyle(style === item ? "" : item)}
                  aria-pressed={style === item}
                  className={`rounded-md px-3 py-2 text-left text-xs focus-visible:outline-2 focus-visible:outline-primary ${style === item ? "bg-primary-soft font-semibold text-primary" : "text-neutral hover:bg-neutral-soft"}`}
                >
                  {item}
                </button>
              ))}
            </div>
            <div className="mt-5 border-t border-divider pt-4">
              <Select
                label="Dịp mặc"
                options={[
                  { value: "", label: "Tất cả dịp" },
                  ...communityOccasions.map((item) => ({
                    value: item,
                    label: item,
                  })),
                ]}
                value={occasion}
                onChange={(event) => setOccasion(event.target.value)}
              />
            </div>
          </Card>
        </aside>

        <main className="min-w-0">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold">Bảng tin cộng đồng</h2>
              <p className="mt-1 text-xs text-muted">
                {filteredPosts.length} outfit · Dữ liệu minh họa
              </p>
            </div>
            <div className="flex items-center gap-2 lg:hidden">
              <label>
                <span className="sr-only">Lọc theo phong cách</span>
                <select
                  value={style}
                  onChange={(event) => setStyle(event.target.value)}
                  className="max-w-36 rounded-md border border-line bg-white px-2.5 py-2 text-xs focus-visible:outline-2 focus-visible:outline-primary"
                >
                  <option value="">Mọi phong cách</option>
                  {communityStyles.map((item) => (
                    <option value={item} key={item}>
                      {item}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                <span className="sr-only">Lọc theo dịp</span>
                <select
                  value={occasion}
                  onChange={(event) => setOccasion(event.target.value)}
                  className="max-w-32 rounded-md border border-line bg-white px-2.5 py-2 text-xs focus-visible:outline-2 focus-visible:outline-primary"
                >
                  <option value="">Mọi dịp</option>
                  {communityOccasions.map((item) => (
                    <option value={item} key={item}>
                      {item}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          </div>
          <label className="mb-4 block md:hidden">
            <span className="sr-only">Sắp xếp bài đăng</span>
            <select
              value={sort}
              onChange={(event) => setSort(event.target.value)}
              className="w-full rounded-md border border-line bg-white px-3 py-2.5 text-sm focus-visible:outline-2 focus-visible:outline-primary"
            >
              {sortOptions.map((option) => (
                <option value={option.value} key={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>

          {filteredPosts.length ? (
            <div className="space-y-5">
              {filteredPosts.map((post) => (
                <CommunityPostCard
                  key={post.id}
                  post={post}
                  liked={Boolean(liked[post.id])}
                  saved={Boolean(saved[post.id])}
                  onLike={() =>
                    setLiked((previous) => ({
                      ...previous,
                      [post.id]: !previous[post.id],
                    }))
                  }
                  onSave={() =>
                    setSaved((previous) => ({
                      ...previous,
                      [post.id]: !previous[post.id],
                    }))
                  }
                  onComment={() => navigate(`/community/${post.id}#comments`)}
                  onOpen={() => navigate(`/community/${post.id}`)}
                  onShare={() => sharePost(post)}
                />
              ))}
            </div>
          ) : (
            <Card className="py-12 text-center">
              <p className="font-medium">Chưa tìm thấy outfit phù hợp</p>
              <p className="mt-2 text-sm text-muted">
                Thử đổi từ khóa hoặc bỏ bớt bộ lọc nhé.
              </p>
              <button
                type="button"
                onClick={() => {
                  setQuery("");
                  setStyle("");
                  setOccasion("");
                }}
                className="mt-4 text-sm font-medium text-primary underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-primary"
              >
                Xóa bộ lọc
              </button>
            </Card>
          )}
        </main>

        <aside className="hidden space-y-5 xl:block">
          <Card className="p-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold">Outfit nổi bật</h2>
              <Heart size={16} className="text-primary" aria-hidden="true" />
            </div>
            <div className="mt-3 divide-y divide-divider">
              {trendingPosts.map((post) => (
                <button
                  type="button"
                  key={post.id}
                  onClick={() => navigate(`/community/${post.id}`)}
                  className="flex w-full items-center gap-3 py-3 text-left focus-visible:outline-2 focus-visible:outline-primary"
                >
                  <CommunityImage
                    post={post}
                    alt=""
                    className="size-14 shrink-0 rounded-md bg-neutral-soft object-cover"
                  />
                  <span className="min-w-0">
                    <span className="block truncate text-xs font-semibold">
                      {post.style} · {post.occasion}
                    </span>
                    <span className="mt-1 block truncate text-xs text-muted">
                      {post.author} · {post.likes} lượt thích
                    </span>
                  </span>
                </button>
              ))}
            </div>
          </Card>
          <Card className="bg-primary-soft p-4">
            <Sparkles
              size={18}
              className="text-primary"
              aria-hidden="true"
            />
            <h2 className="mt-3 text-sm font-semibold">
              Tìm phong cách phù hợp với bạn
            </h2>
            <p className="mt-2 text-xs leading-5 text-muted">
              Thử trang AI Stylist để xem luồng gợi ý phối đồ mẫu theo sở thích
              và ngân sách.
            </p>
            <Link
              to="/ai-stylist"
              className="mt-4 inline-flex items-center gap-2 text-xs font-semibold text-primary focus-visible:outline-2 focus-visible:outline-primary"
            >
              Khám phá AI Stylist <ArrowRight size={14} aria-hidden="true" />
            </Link>
          </Card>
          <p className="px-1 text-[11px] leading-5 text-muted">
            Bài đăng, lượt thích và giá sản phẩm trên trang này là dữ liệu demo
            lưu tạm trong phiên sử dụng.
          </p>
        </aside>
      </div>

      <div className="mt-8 flex flex-col items-start gap-3 rounded-lg border border-line bg-white p-5 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-sm font-semibold">Bạn có outfit muốn chia sẻ?</h2>
          <p className="mt-1 text-xs leading-5 text-muted">
            Tính năng đăng bài lên cộng đồng chưa được kết nối tài khoản hoặc
            máy chủ.
          </p>
        </div>
        <Button
          variant="outline"
          size="sm"
          icon={<ArrowRight size={15} aria-hidden="true" />}
          to="/community/create"
        >
          Tạo bài đăng
        </Button>
      </div>

    </div>
  );
}
