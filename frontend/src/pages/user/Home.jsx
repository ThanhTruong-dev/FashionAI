import { Link } from 'react-router-dom';
import { useCommunity } from '../../contexts/CommunityContext';

export default function Home() {
  const { posts, creators, status, error } = useCommunity();
  const featuredPosts = [...posts].sort((a, b) => (b.likeCount || 0) - (a.likeCount || 0) || new Date(b.createdAt) - new Date(a.createdAt)).slice(0, 6);
  return (
    <div className="min-h-screen bg-slate-50 font-sans text-gray-800">
      {/* Hero Section */}
      <section className="relative bg-gradient-to-br from-pink-50 via-white to-purple-50 py-20 px-4 sm:px-6 lg:px-8 text-center">
        <div className="max-w-4xl mx-auto space-y-6">
          <span className="inline-block bg-pink-100 text-pink-700 text-xs font-semibold px-3 py-1 rounded-full uppercase tracking-wider">
            Phong cách cá nhân hóa cùng AI
          </span>
          <h1 className="text-4xl sm:text-6xl font-extrabold text-gray-900 tracking-tight leading-tight">
            Khám phá phong cách của bạn với <span className="text-pink-600">FashionAI</span>
          </h1>
          <p className="text-lg text-gray-600 max-w-2xl mx-auto">
            Trợ lý thời trang cá nhân hóa kết hợp cùng cộng đồng phối đồ sáng tạo. Tìm ngay outfit hoàn hảo dựa trên vóc dáng và gu thẩm mỹ của bạn.
          </p>
          <div className="flex justify-center gap-4 pt-4">
            <Link to="/ai-stylist" className="px-6 py-3 bg-pink-600 hover:bg-pink-700 text-white font-semibold rounded-xl shadow-lg hover:shadow-pink-200 transition">
              Tư vấn AI Stylist ngay ➔
            </Link>
            <Link to="/community" className="px-6 py-3 bg-white hover:bg-gray-50 text-gray-700 font-semibold border border-gray-200 rounded-xl transition">
              Xem Bảng tin Cộng đồng
            </Link>
          </div>
        </div>
      </section>

      {/* Gợi ý Sản phẩm / Outfit */}
      <section className="max-w-7xl mx-auto px-4 py-16">
        <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
          <div><h2 className="text-2xl font-bold text-gray-900">Cảm hứng phối đồ từ cộng đồng</h2><p className="mt-2 text-sm text-gray-500">Khám phá những outfit được chia sẻ và yêu thích trong cộng đồng.</p></div>
          <Link to="/community" className="text-sm font-semibold text-primary hover:underline">Xem cộng đồng →</Link>
        </div>
        {status === 'loading' ? <p role="status" className="py-12 text-center text-gray-500">Đang tải cảm hứng phối đồ…</p>
          : status === 'error' ? <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-6 text-red-700">{error}<Link to="/community" className="ml-3 underline">Mở cộng đồng</Link></div>
          : featuredPosts.length ? <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">{featuredPosts.map(post => (
            <Link key={post.id} to={`/community/${post.id}`} className="overflow-hidden rounded-xl border border-gray-200 bg-white transition hover:shadow-md">
              <img src={post.image} alt={post.title || 'Outfit từ cộng đồng'} loading="lazy" className="aspect-[4/5] w-full object-cover" />
              <div className="space-y-2 p-5"><h3 className="font-semibold">{post.title || 'Cảm hứng phối đồ'}</h3><p className="text-sm text-gray-500">{creators.find(person => person.id === post.authorId)?.name || 'Thành viên cộng đồng'}</p><p className="text-xs text-gray-500">{post.likeCount || 0} lượt thích · {post.commentCount || 0} bình luận</p></div>
            </Link>
          ))}</div> : <div className="rounded-xl border border-gray-200 bg-white p-8 text-center"><h3 className="font-semibold">Chưa có outfit được chia sẻ</h3><p className="mt-2 text-sm text-gray-500">Hãy chia sẻ outfit đầu tiên hoặc tạo gợi ý riêng bằng AI Stylist.</p><div className="mt-5 flex flex-wrap justify-center gap-4"><Link to="/community/create" className="rounded-lg bg-primary px-4 py-2 text-white">Chia sẻ outfit</Link><Link to="/ai-stylist" className="rounded-lg border border-gray-200 px-4 py-2 text-primary">Tạo gợi ý AI</Link></div></div>}
      </section>
    </div>
  );
}
