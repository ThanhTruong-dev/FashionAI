import heroImg from "../../assets/images/hero.webp";

export default function AuthIntro() {
  return (
    <section aria-label="Giới thiệu FashionAI" className="flex flex-col gap-5">
      <p className="text-[10px] font-semibold uppercase tracking-widest text-primary">
        Cảm hứng mới cho phong cách riêng
      </p>
      <h1 className="font-serif text-[2rem] font-bold leading-tight text-ink sm:text-[2.25rem]">
        Phong cách của bạn. <br className="hidden sm:block" />Cảm hứng mỗi ngày.
      </h1>
      <p className="text-sm leading-relaxed text-muted">
        Khám phá outfit, kết nối cộng đồng và tìm những gợi ý phù hợp cùng AI.
      </p>
      <figure className="relative overflow-hidden rounded-xl">
        <img
          src={heroImg}
          alt="Hai người phụ nữ mặc trang phục thời trang tối giản đứng trước nền bê tông"
          className="aspect-[3/2.8] w-full object-cover object-top"
          loading="eager"
        />
        <figcaption className="mt-2.5 flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-muted">
          <span>Phong cách không giới hạn</span>
          <span>FashionAI</span>
        </figcaption>
      </figure>
    </section>
  );
}
