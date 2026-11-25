import { Link } from "react-router-dom";
import { ArrowRight, ArrowUpRight, Box, Check, Layers, Sparkles, Wand2 } from "lucide-react";
import { guestOccasions, guestStyles, howItWorks } from "../../mocks/guestLanding";
import { bodyShapeGuides } from "./bodyShapeGuides";

export default function HomeStudioAndTryOnSections({
  selectedShapeId,
  selectedShape,
  setSelectedShapeId,
  style,
  setStyle,
  occasion,
  setOccasion,
  quizItems,
  session,
  onOpenQuizOutfit,
}) {
  return (
    <>
      {/* 3. INTERACTIVE 5 BODY SHAPES + 10-SECOND STYLE STUDIO */}
      <section className="border-y border-[#ebe1db] bg-white py-16 sm:py-20" aria-labelledby="quiz-title">
        <div className="mx-auto max-w-[1440px] px-5 sm:px-8 lg:px-14">
          <div className="rounded-3xl border border-[#ebdfd8] bg-gradient-to-br from-[#faf7f2] via-white to-[#f6ecef] p-6 shadow-xs sm:p-9">
            <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
              <div>
                <p className="inline-flex items-center gap-1.5 text-[10px] font-bold tracking-[0.2em] text-primary uppercase">
                  <Sparkles size={12} /> Cẩm nang 5 dáng người AI
                </p>
                <h2 className="mt-2 font-serif text-2xl font-bold text-ink sm:text-3xl">
                  Chọn dáng người để xem bí quyết phối đồ tôn dáng
                </h2>
              </div>
              <Link
                to="/ai-stylist"
                className="inline-flex w-fit items-center gap-1.5 text-xs font-bold text-primary hover:underline"
              >
                Chưa biết dáng mình? Để AI quét ảnh ngay <ArrowRight size={14} />
              </Link>
            </div>

            <div className="mt-6 flex flex-wrap gap-2.5">
              {bodyShapeGuides.map((shape) => (
                <button
                  key={shape.id}
                  type="button"
                  aria-pressed={selectedShapeId === shape.id}
                  onClick={() => setSelectedShapeId(shape.id)}
                  className={`rounded-full border px-4 py-2 text-xs font-semibold transition ${
                    selectedShapeId === shape.id
                      ? "border-[#64172b] bg-[#64172b] text-[#faf7f2] shadow-sm"
                      : "border-[#e5d9d2] bg-white text-ink hover:border-[#64172b]/45 hover:text-primary"
                  }`}
                >
                  {shape.name}
                </button>
              ))}
            </div>

            <div className="mt-6 grid items-center gap-6 rounded-2xl border border-[#eee2dc] bg-white p-5 sm:p-6 lg:grid-cols-[1.4fr_auto]">
              <div>
                <div className="flex flex-wrap items-center gap-2.5">
                  <h3 className="font-serif text-xl font-bold text-[#64172b]">{selectedShape.name}</h3>
                  <span className="rounded-full bg-[#f5ebed] px-3 py-1 text-[11px] font-semibold text-primary">
                    {selectedShape.ratio}
                  </span>
                </div>
                <p className="mt-2.5 text-sm leading-6 text-muted">{selectedShape.tip}</p>
                <div className="mt-3.5 flex flex-wrap gap-2">
                  {selectedShape.tags.map((tag) => (
                    <span key={tag} className="rounded-full border border-[#e7d7dd] bg-[#faf7f2] px-3 py-1 text-[11px] font-medium text-ink">
                      ✦ {tag}
                    </span>
                  ))}
                </div>
              </div>
              <Link
                to="/ai-stylist"
                className="btn-fashion-shimmer inline-flex items-center justify-center gap-2 rounded-full bg-[#64172b] px-5 py-3 text-xs font-bold text-[#faf7f2] transition hover:bg-[#4e1020]"
              >
                <Wand2 size={14} /> Gợi ý riêng cho dáng này
              </Link>
            </div>
          </div>

          <div className="mt-14">
            <div className="mx-auto max-w-3xl text-center">
              <p className="text-[10px] font-bold tracking-[0.22em] text-primary uppercase">A little inspiration</p>
              <h2 className="mt-2.5 font-serif text-3xl font-bold text-ink sm:text-4xl" id="quiz-title">
                Trải nghiệm gợi ý nhanh trong 10 giây
              </h2>
              <p className="mt-2.5 text-sm leading-6 text-muted">
                Chọn phong cách và dịp sử dụng để xem nhanh những bản phối tương ứng.
              </p>
            </div>
            <div className="mt-8 grid gap-6 rounded-2xl border border-[#eae0da] bg-[#faf7f2] p-5 sm:p-7 lg:grid-cols-[1fr_1fr_auto] lg:items-end">
              <fieldset>
                <legend className="mb-3 text-xs font-bold text-ink">Phong cách bạn yêu thích</legend>
                <div className="flex flex-wrap gap-2">
                  {guestStyles.map((value) => (
                    <button
                      aria-pressed={style === value}
                      className={`rounded-full border px-3.5 py-2 text-xs font-medium transition focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2 ${
                        style === value
                          ? "border-primary bg-primary text-white shadow-xs"
                          : "border-line bg-white text-muted hover:border-primary/40 hover:text-primary"
                      }`}
                      key={value}
                      onClick={() => setStyle(value)}
                      type="button"
                    >
                      {value}
                    </button>
                  ))}
                </div>
              </fieldset>
              <fieldset>
                <legend className="mb-3 text-xs font-bold text-ink">Bạn muốn mặc đẹp khi</legend>
                <div className="flex flex-wrap gap-2">
                  {guestOccasions.map((value) => (
                    <button
                      aria-pressed={occasion === value}
                      className={`rounded-full border px-3.5 py-2 text-xs font-medium transition focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2 ${
                        occasion === value
                          ? "border-primary bg-primary text-white shadow-xs"
                          : "border-line bg-white text-muted hover:border-primary/40 hover:text-primary"
                      }`}
                      key={value}
                      onClick={() => setOccasion(value)}
                      type="button"
                    >
                      {value}
                    </button>
                  ))}
                </div>
              </fieldset>
              <span className="inline-flex items-center gap-2 text-[11px] font-semibold text-success">
                <Check size={14} /> Gợi ý cập nhật tức thì
              </span>
            </div>
            <div className="mt-6 grid gap-4 sm:grid-cols-3">
              {quizItems.map((outfit, index) => (
                <article
                  className="group flex items-center gap-4 rounded-2xl border border-[#eae0da] bg-white p-3.5 transition duration-300 hover:-translate-y-1 hover:border-[#d7b5bf] hover:shadow-[0_14px_34px_rgba(100,23,43,0.1)]"
                  key={`quiz-${outfit.id}`}
                >
                  <img
                    alt=""
                    className="size-20 shrink-0 rounded-xl object-cover transition duration-500 group-hover:scale-105"
                    decoding="async"
                    height={80}
                    loading="lazy"
                    src={outfit.image}
                    width={80}
                  />
                  <div className="min-w-0 flex-1">
                    <p className="text-[9px] font-bold tracking-wider text-primary uppercase">Outfit 0{index + 1}</p>
                    <h3 className="mt-1 line-clamp-2 font-serif text-sm font-bold text-ink">{outfit.title}</h3>
                    <p className="mt-1 text-[10px] text-muted">{outfit.style} · {outfit.occasion}</p>
                  </div>
                  <button
                    aria-label={`Xem chi tiết ${outfit.title}`}
                    className="grid size-9 shrink-0 place-items-center rounded-full bg-[#faf7f2] text-primary transition group-hover:bg-primary group-hover:text-white focus-visible:outline-2 focus-visible:outline-primary"
                    onClick={() => onOpenQuizOutfit(outfit.id)}
                    type="button"
                  >
                    <ArrowUpRight size={15} />
                  </button>
                </article>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* 4. 2D/3D TRY-ON SPOTLIGHT & 3-STEP EDITORIAL WORKFLOW */}
      <section className="mx-auto max-w-[1440px] px-5 py-16 sm:px-8 sm:py-20 lg:px-14" aria-labelledby="how-title">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-[10px] font-bold tracking-[0.22em] text-primary uppercase">Virtual Fitting &amp; AI Workflow</p>
          <h2 className="mt-3 font-serif text-3xl font-bold text-ink sm:text-4xl" id="how-title">
            Từ ảnh chụp đến Outfit hoàn hảo
          </h2>
          <p className="mt-3 text-sm leading-6 text-muted">
            Trọn vẹn trong 3 bước đơn giản — kèm công nghệ Mặc thử 2D Cloud &amp; Mô hình 3D xoay 360°.
          </p>
        </div>

        <div className="mt-10 grid gap-5 md:grid-cols-3">
          {howItWorks.map((step) => (
            <article
              className="group relative overflow-hidden rounded-2xl border border-[#eae0da] bg-white p-6 transition duration-300 hover:-translate-y-1.5 hover:border-[#d7b5bf] hover:shadow-[0_18px_42px_rgba(100,23,43,0.1)] sm:p-8"
              key={step.number}
            >
              <span className="font-serif text-4xl font-bold text-[#dfc8ce] transition group-hover:text-primary">
                {step.number}
              </span>
              <div className="my-5 h-px w-12 bg-[#d8c0c7] transition-all duration-300 group-hover:w-24 group-hover:bg-primary" />
              <h3 className="font-serif text-xl font-bold text-ink">{step.title}</h3>
              <p className="mt-3 text-sm leading-6 text-muted">{step.description}</p>
            </article>
          ))}
        </div>

        <div className="mt-6 grid gap-4 md:grid-cols-2">
          <div className="flex items-start gap-4 rounded-2xl border border-[#e7d7dd] bg-white p-6 shadow-xs">
            <span className="grid size-12 shrink-0 place-items-center rounded-2xl bg-[#f5ebed] text-primary">
              <Layers size={22} />
            </span>
            <div>
              <h3 className="font-serif text-lg font-bold text-ink">Mặc thử 2D Cloud trực tiếp lên ảnh thật</h3>
              <p className="mt-1.5 text-xs leading-5 text-muted">
                Ghép trực tiếp áo, váy hoặc nguyên bộ trang phục gợi ý lên chính ảnh dáng của bạn chỉ trong vài giây trước khi quyết định mua.
              </p>
            </div>
          </div>
          <div className="flex items-start gap-4 rounded-2xl border border-[#e7d7dd] bg-white p-6 shadow-xs">
            <span className="grid size-12 shrink-0 place-items-center rounded-2xl bg-[#f5ebed] text-primary">
              <Box size={22} />
            </span>
            <div>
              <h3 className="font-serif text-lg font-bold text-ink">Xem dáng 3D xoay 360° chuẩn tỷ lệ</h3>
              <p className="mt-1.5 text-xs leading-5 text-muted">
                Mô phỏng 5 dáng cơ thể 3D trực tiếp trên trình duyệt, tùy biến tay áo, độ ôm váy và họa tiết trang phục mượt mà.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* 5. LUXURY DEEP-BURGUNDY MERCHANT CALLOUT BANNER */}
      <section className="px-5 pb-16 sm:px-8 sm:pb-20 lg:px-14">
        <div className="relative mx-auto flex max-w-[1440px] flex-col gap-7 overflow-hidden rounded-3xl bg-gradient-to-r from-[#3f0b19] via-[#64172b] to-[#4a0f20] px-6 py-10 text-[#faf7f2] shadow-[0_24px_55px_rgba(59,11,23,0.24)] sm:px-10 sm:py-12 lg:flex-row lg:items-center lg:justify-between lg:px-14">
          <div aria-hidden="true" className="pointer-events-none absolute -top-24 -right-12 size-80 rounded-full bg-[#e7d2b8]/12 blur-2xl" />
          <div aria-hidden="true" className="pointer-events-none absolute -right-10 -bottom-36 size-96 rounded-full border border-[#e7d2b8]/20" />
          <div className="relative max-w-2xl">
            <p className="text-[10px] font-bold tracking-[0.2em] text-[#e7d2b8] uppercase">For independent labels · Sponsored Studio</p>
            <h2 className="mt-3 font-serif text-2xl leading-snug font-bold text-[#faf7f2] sm:text-3xl">
              Bạn là thương hiệu thời trang?
            </h2>
            <p className="mt-3 text-sm leading-6 text-[#f2e4e7]/85">
              Mở Studio Nhà bán hàng để tiếp cận đúng khách hàng mục tiêu qua AI Stylist &amp; chạy chiến dịch tài trợ chỉ từ 10.000 ₫/ngày, kích hoạt tự động qua VietQR.
            </p>
          </div>
          <Link
            className="btn-fashion-shimmer relative inline-flex shrink-0 items-center justify-center gap-2 rounded-full bg-[#faf7f2] px-6 py-3.5 text-sm font-bold text-[#64172b] shadow-lg transition hover:-translate-y-0.5 hover:bg-white focus-visible:outline-2 focus-visible:outline-[#e7d2b8] focus-visible:outline-offset-4"
            to={session ? "/merchant" : "/login"}
          >
            Mở Studio Nhà bán hàng <ArrowRight size={15} />
          </Link>
        </div>
      </section>
    </>
  );
}
