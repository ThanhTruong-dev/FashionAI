import { Link } from "react-router-dom";
import { ArrowLeft, FileText, Lock, ShieldCheck } from "lucide-react";

const TERMS_SECTIONS = [
  {
    id: "pham-vi",
    title: "1. Giới thiệu và Phạm vi áp dụng",
    paragraphs: [
      "Điều khoản sử dụng này điều chỉnh việc bạn truy cập và sử dụng nền tảng công nghệ thời trang FashionAI, bao gồm: công cụ gợi ý phối đồ AI Stylist, thử đồ ảo (2D/3D), Cộng đồng thời trang, gói thành viên VIP và không gian quản trị FashionAI Studio dành cho nhà bán hàng.",
      "Khi đăng ký tài khoản hoặc tiếp tục sử dụng dịch vụ, bạn xác nhận đã đọc, hiểu và đồng ý tuân thủ các điều khoản dưới đây. Đối với tài khoản nhà bán hàng, bạn đồng thời chịu sự điều chỉnh của Hợp đồng hợp tác & Thỏa thuận sử dụng Studio Nhà bán hàng.",
    ],
  },
  {
    id: "tai-khoan",
    title: "2. Tài khoản, Xác thực và Bảo mật",
    paragraphs: [
      "Để sử dụng đầy đủ tính năng, bạn cần tạo tài khoản bằng email hợp lệ (có xác thực mã OTP) hoặc đăng nhập thông qua Google được hỗ trợ trên hệ thống.",
      "Bạn cam kết cung cấp thông tin chính xác, không mạo danh tổ chức/cá nhân khác và tự bảo mật mật khẩu, mã xác thực OTP cũng như thiết bị đăng nhập của mình. Bạn chịu trách nhiệm với mọi hoạt động phát sinh từ tài khoản của mình trừ khi đã kịp thời thông báo cho FashionAI về truy cập trái phép.",
    ],
  },
  {
    id: "ai-stylist",
    title: "3. AI Stylist, Thử đồ ảo (2D/3D) và Hạn mức sử dụng",
    paragraphs: [
      "Tính năng phân tích dáng người, gợi ý phối đồ AI Stylist và thử đồ ảo 2D/3D sử dụng mô hình trí tuệ nhân tạo để tạo hình ảnh và đề xuất mang tính tham khảo trực quan. Màu sắc, phom dáng và chất liệu thực tế của sản phẩm có thể chênh lệch nhẹ tùy điều kiện ánh sáng, màn hình và nhà sản xuất.",
      "Mỗi tài khoản có hạn mức lượt sử dụng AI miễn phí theo chính sách công bố trên nền tảng. Người dùng có nhu cầu sử dụng nhiều hơn có thể nâng cấp gói thành viên VIP để mở rộng hạn mức và quyền lợi tương ứng.",
      "Bạn cam kết chỉ tải lên hình ảnh của chính mình hoặc hình ảnh mà bạn có quyền sử dụng hợp pháp; nghiêm cấm tải lên hình ảnh phản cảm, vi phạm pháp luật hoặc xâm phạm quyền hình ảnh của người khác.",
    ],
  },
  {
    id: "goi-vip",
    title: "4. Gói thành viên VIP và Thanh toán trực tuyến",
    paragraphs: [
      "Thông tin quyền lợi, số lượt sử dụng AI, thời hạn hiệu lực và mức phí của từng gói VIP được hiển thị rõ ràng trước khi bạn xác nhận thanh toán.",
      "Thanh toán được thực hiện qua chuyển khoản ngân hàng/mã QR đối soát tự động (SePay). Gói dịch vụ sẽ được kích hoạt ngay sau khi hệ thống xác nhận giao dịch thành công.",
      "Phí gói VIP đã kích hoạt và sử dụng không thuộc diện hoàn lại, trừ trường hợp hệ thống ghi nhận lỗi kỹ thuật, trừ tiền trùng hoặc không thể cung cấp dịch vụ như cam kết. Khi có sự cố giao dịch, vui lòng liên hệ kèm mã đơn hàng/mã giao dịch để được đối soát và hỗ trợ kịp thời.",
    ],
  },
  {
    id: "cong-dong",
    title: "5. Quy tắc Cộng đồng và Nội dung người dùng",
    paragraphs: [
      "Bạn có thể đăng bài chia sẻ phong cách (tối đa 6 ảnh mỗi bài), gắn thẻ sản phẩm, bình luận, lưu bài viết và theo dõi nhà sáng tạo khác. Bạn giữ quyền sở hữu đối với nội dung mình đăng tải, đồng thời cấp cho FashionAI quyền không độc quyền để hiển thị, tối ưu định dạng và phân phối nội dung đó trong phạm vi vận hành nền tảng.",
      "Nghiêm cấm đăng tải nội dung vi phạm pháp luật, thù hận, quấy rối, phản cảm, lừa đảo, spam, quảng cáo trái phép hoặc xâm phạm bản quyền/thương hiệu của bên thứ ba.",
      "FashionAI có quyền ẩn, gỡ bỏ nội dung vi phạm hoặc tạm khóa tài khoản tái phạm dựa trên hệ thống kiểm duyệt và báo cáo từ cộng đồng.",
    ],
  },
  {
    id: "ben-thu-ba",
    title: "6. Liên kết mua sắm bên thứ ba và Giới hạn trách nhiệm",
    paragraphs: [
      "FashionAI là nền tảng gợi ý thời trang và kết nối người dùng đến sản phẩm của các nhà bán hàng hoặc sàn thương mại điện tử bên thứ ba. FashionAI không trực tiếp bán hàng hóa và không thu hộ tiền mua hàng.",
      "Mọi giao dịch mua bán, thanh toán hàng hóa, giao vận, đổi trả và bảo hành phát sinh tại website/cửa hàng bên ngoài thuộc trách nhiệm trực tiếp giữa bạn và đơn vị bán hàng đó.",
    ],
  },
  {
    id: "hieu-luc",
    title: "7. Sở hữu trí tuệ, Sửa đổi điều khoản và Luật áp dụng",
    paragraphs: [
      "Toàn bộ giao diện, nhãn hiệu, mã nguồn, thiết kế và thuật toán gợi ý thuộc quyền sở hữu của FashionAI và được pháp luật bảo hộ. Nghiêm cấm sao chép, trích xuất dữ liệu tự động trái phép hoặc can thiệp vào hệ thống.",
      "FashionAI có thể cập nhật Điều khoản sử dụng theo từng thời kỳ để phù hợp với quy định pháp luật và tính năng mới. Điều khoản này được điều chỉnh theo pháp luật nước Cộng hòa Xã hội Chủ nghĩa Việt Nam.",
    ],
  },
];

const PRIVACY_SECTIONS = [
  {
    id: "du-lieu-thu-thap",
    title: "1. Thông tin chúng tôi thu thập",
    paragraphs: [
      "Thông tin tài khoản: địa chỉ email, tên hiển thị, mật khẩu (được mã hóa một chiều), trạng thái xác thực OTP và thông tin liên kết khi bạn chọn đăng nhập bằng Google (mã định danh, tên, ảnh đại diện, email).",
      "Dữ liệu hồ sơ thời trang & AI: chiều cao, cân nặng, số đo, sở thích phong cách, hình ảnh bạn chủ động tải lên để sử dụng AI Stylist hoặc thử đồ ảo 2D/3D, cùng lịch sử kết quả gợi ý.",
      "Dữ liệu tương tác & giao dịch: bài đăng cộng đồng, bình luận, lượt thích/lưu, đánh giá sản phẩm, thông tin đăng ký Studio Nhà bán hàng (tên cửa hàng, người đại diện, số điện thoại, bằng chứng ký kết hợp đồng) và thông tin đối soát đơn thanh toán gói VIP/chiến dịch quảng cáo.",
      "Dữ liệu kỹ thuật: loại thiết bị, trình duyệt, địa chỉ IP và phiên đăng nhập nhằm phục vụ bảo mật tài khoản và phòng chống gian lận.",
    ],
  },
  {
    id: "muc-dich",
    title: "2. Mục đích sử dụng dữ liệu",
    paragraphs: [
      "Cung cấp và cá nhân hóa trải nghiệm AI Stylist, thử đồ ảo, lưu trang phục yêu thích và gợi ý nội dung phù hợp trên Cộng đồng.",
      "Xác thực danh tính, gửi mã OTP đăng ký/khôi phục mật khẩu, bảo vệ tài khoản và quản lý phiên đăng nhập.",
      "Đối soát thanh toán gói VIP và chiến dịch quảng cáo nhà bán hàng, gửi thông báo trạng thái xử lý yêu cầu hỗ trợ.",
      "Phân tích thống kê ẩn danh nhằm cải thiện chất lượng mô hình gợi ý AI, hiệu năng hệ thống và trải nghiệm người dùng.",
    ],
  },
  {
    id: "xu-ly-anh-ai",
    title: "3. Quyền riêng tư đối với hình ảnh AI và Thử đồ ảo",
    paragraphs: [
      "Hình ảnh bạn tải lên trong AI Stylist hoặc Thử đồ ảo chỉ được sử dụng để phân tích dáng người và tạo kết quả phối đồ/thử đồ theo đúng yêu cầu của bạn.",
      "Hình ảnh cá nhân từ AI Stylist không tự động công khai lên Cộng đồng trừ khi bạn chủ động đăng tải. Bạn có thể quản lý quyền riêng tư và xóa lịch sử AI ngay trong Trang cá nhân.",
    ],
  },
  {
    id: "chia-se",
    title: "4. Chia sẻ thông tin với bên thứ ba",
    paragraphs: [
      "FashionAI cam kết không bán hoặc cho thuê dữ liệu cá nhân của bạn cho bên thứ ba.",
      "Thông tin chỉ được chia sẻ trong phạm vi tối thiểu cần thiết với các đối tác hạ tầng kỹ thuật phục vụ vận hành dịch vụ (như xác thực Google, gửi email OTP, cổng đối soát chuyển khoản SePay, hạ tầng xử lý AI) hoặc khi có yêu cầu hợp pháp từ cơ quan nhà nước có thẩm quyền.",
    ],
  },
  {
    id: "luu-tru-bao-mat",
    title: "5. Lưu trữ và Biện pháp bảo vệ dữ liệu",
    paragraphs: [
      "Chúng tôi áp dụng các biện pháp kỹ thuật và tổ chức hợp lý để bảo vệ dữ liệu người dùng, bao gồm mã hóa mật khẩu, xác thực mã thông báo phiên, kiểm soát phân quyền truy cập và ghi nhận nhật ký đối soát cho các giao dịch quan trọng.",
      "Dữ liệu được lưu giữ trong thời gian tài khoản còn hoạt động hoặc theo thời hạn cần thiết để đáp ứng nghĩa vụ đối soát thanh toán, lưu trữ chứng từ hợp đồng điện tử và giải quyết tranh chấp theo quy định pháp luật.",
    ],
  },
  {
    id: "quyen-nguoi-dung",
    title: "6. Quyền của bạn và Thông tin liên hệ",
    paragraphs: [
      "Bạn có quyền truy cập, cập nhật thông tin hồ sơ, điều chỉnh cài đặt quyền riêng tư, chỉnh sửa hoặc xóa bài đăng cộng đồng, đăng xuất các phiên thiết bị và yêu cầu hỗ trợ về dữ liệu cá nhân.",
      "Mọi câu hỏi hoặc yêu cầu liên quan đến quyền riêng tư và bảo vệ dữ liệu cá nhân, vui lòng liên hệ bộ phận hỗ trợ FashionAI qua email support@fashionai.example.",
    ],
  },
];

export default function LegalDocumentPage({ type = "terms" }) {
  const isPrivacy = type === "privacy";
  const sections = isPrivacy ? PRIVACY_SECTIONS : TERMS_SECTIONS;

  return (
    <div className="mx-auto max-w-4xl px-5 py-10">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <Link to="/" className="inline-flex items-center gap-1.5 text-sm text-primary hover:underline">
          <ArrowLeft className="size-4" aria-hidden="true" />
          Về trang chủ
        </Link>
        <div className="inline-flex rounded-full border border-line bg-white p-1 text-xs font-medium">
          <Link
            to="/terms"
            className={`rounded-full px-3.5 py-1.5 transition ${
              !isPrivacy ? "bg-primary text-white" : "text-muted hover:text-ink"
            }`}
          >
            Điều khoản sử dụng
          </Link>
          <Link
            to="/privacy"
            className={`rounded-full px-3.5 py-1.5 transition ${
              isPrivacy ? "bg-primary text-white" : "text-muted hover:text-ink"
            }`}
          >
            Chính sách quyền riêng tư
          </Link>
        </div>
      </div>

      <article className="rounded-xl border border-line bg-white p-6 shadow-xs sm:p-9">
        <header className="border-b border-line pb-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-primary/20 bg-primary/5 px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.14em] text-primary">
            {isPrivacy ? <Lock className="size-3.5" aria-hidden="true" /> : <FileText className="size-3.5" aria-hidden="true" />}
            {isPrivacy ? "Bảo vệ dữ liệu cá nhân" : "Quy định nền tảng"}
          </div>
          <h1 className="mt-3 font-serif text-2xl font-bold text-ink sm:text-3xl">
            {isPrivacy ? "Chính sách quyền riêng tư FashionAI" : "Điều khoản sử dụng FashionAI"}
          </h1>
          <p className="mt-2 text-xs text-muted">
            Phiên bản hiện hành: <span className="font-mono text-ink">2026-11-22</span> · Cập nhật lần cuối: 22/11/2026
          </p>
        </header>

        <div className="mt-6 space-y-7">
          {sections.map((section) => (
            <section key={section.id} id={section.id} className="space-y-2.5">
              <h2 className="text-base font-semibold text-ink">{section.title}</h2>
              {section.paragraphs.map((text, index) => (
                <p key={index} className="text-sm leading-7 text-ink/90">
                  {text}
                </p>
              ))}
            </section>
          ))}
        </div>

        <footer className="mt-8 flex flex-wrap items-center justify-between gap-4 rounded-lg border border-line bg-cream/60 p-4 text-xs text-muted">
          <div className="flex items-start gap-2.5">
            <ShieldCheck className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
            <p className="leading-relaxed">
              Cần giải đáp thêm về điều khoản hoặc quyền riêng tư? Liên hệ{" "}
              <a href="mailto:support@fashionai.example" className="font-medium text-primary hover:underline">
                support@fashionai.example
              </a>
              .
            </p>
          </div>
          <Link
            to="/profile/merchant-registration"
            className="font-medium text-primary hover:underline"
          >
            Xem Hợp đồng Nhà bán hàng →
          </Link>
        </footer>
      </article>
    </div>
  );
}
