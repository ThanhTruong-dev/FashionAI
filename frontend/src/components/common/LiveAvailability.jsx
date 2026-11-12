import { Link } from "react-router-dom";
import { isRealApi } from "../../config/features";
export default function LiveAvailability({ title, children }) {
  if (!isRealApi("LIVE_MODE")) return children;
  return <section className="mx-auto my-8 max-w-3xl rounded-lg border border-line bg-white p-6"><h1 className="font-serif text-2xl">{title}</h1><p className="my-4 text-sm text-muted">Chức năng này chưa có API máy chủ trong phiên bản hiện tại. Dữ liệu minh họa chỉ được hiển thị khi bật chế độ Mock.</p><Link className="text-primary underline" to="/">Về trang chủ</Link></section>;
}
