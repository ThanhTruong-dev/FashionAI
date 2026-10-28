import { useState, useId } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Eye, EyeOff } from "lucide-react";
import { useAuth } from "../../hooks/useAuth";
import AuthIntro from "../../components/auth/AuthIntro";
import Input from "../../components/common/Input";
import Button from "../../components/common/Button";

const STYLE_OPTIONS = ["Minimalist", "Casual", "Thanh lịch", "Nữ tính", "Streetwear", "Vintage"];

function PasswordField({ id, label, name, value, onChange, placeholder, error, disabled, autoComplete }) {
  const [visible, setVisible] = useState(false);
  return (
    <div>
      <label htmlFor={id} className="mb-2 block text-xs font-semibold text-ink">{label}</label>
      <div className="relative">
        <input
          id={id}
          name={name}
          type={visible ? "text" : "password"}
          value={value}
          onChange={onChange}
          placeholder={placeholder}
          autoComplete={autoComplete}
          disabled={disabled}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? `${id}-error` : name === "password" ? `${id}-hint` : undefined}
          className={`w-full rounded-md border bg-white px-3 py-2.5 pr-10 text-sm text-ink outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft disabled:opacity-60 ${error ? "border-danger" : "border-line"}`}
        />
        <button
          type="button"
          onClick={() => setVisible((current) => !current)}
          className="absolute right-3 top-1/2 -translate-y-1/2 text-muted hover:text-ink focus-visible:outline-2 focus-visible:outline-primary"
          aria-label={visible ? "Ẩn mật khẩu" : "Hiện mật khẩu"}
        >
          {visible ? <EyeOff size={16} aria-hidden="true" /> : <Eye size={16} aria-hidden="true" />}
        </button>
      </div>
      {error ? <p id={`${id}-error`} role="alert" className="mt-1 text-xs text-danger">{error}</p> : name === "password" ? <p id={`${id}-hint`} className="mt-1 text-[11px] text-muted">Tối thiểu 8 ký tự, bao gồm chữ hoa, chữ thường và số.</p> : null}
    </div>
  );
}

export default function RegisterPage() {
  const navigate = useNavigate();
  const { register, loading, error: authError, setError } = useAuth();
  const displayNameId = useId();
  const usernameId = useId();
  const emailId = useId();
  const passwordId = useId();
  const confirmId = useId();
  const termsId = useId();
  const [form, setForm] = useState({ name: "", username: "", email: "", password: "", confirmPassword: "", role: "user", styles: [], terms: false });
  const [errors, setErrors] = useState({});
  const [success, setSuccess] = useState(false);

  function change(event) {
    const { name, value, checked, type } = event.target;
    setForm((current) => ({ ...current, [name]: type === "checkbox" ? checked : value }));
    setErrors((current) => ({ ...current, [name]: "" }));
    if (authError) setError(null);
  }

  function toggleStyle(style) {
    setForm((current) => ({
      ...current,
      styles: current.styles.includes(style) ? current.styles.filter((item) => item !== style) : [...current.styles, style],
    }));
  }

  function validate() {
    const next = {};
    if (!form.name.trim()) next.name = "Vui lòng nhập tên hiển thị.";
    if (!form.username.trim()) next.username = "Vui lòng nhập tên người dùng.";
    else if (!/^[a-zA-Z0-9_.]{3,20}$/.test(form.username.trim())) next.username = "Dùng 3–20 ký tự chữ, số, dấu chấm hoặc gạch dưới.";
    if (!form.email.trim()) next.email = "Vui lòng nhập email.";
    else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) next.email = "Email không đúng định dạng.";
    if (!form.password) next.password = "Vui lòng nhập mật khẩu.";
    else if (!/^(?=.*[a-z])(?=.*[A-Z])(?=.*\d).{8,}$/.test(form.password)) next.password = "Mật khẩu cần ít nhất 8 ký tự, gồm chữ hoa, chữ thường và số.";
    if (!form.confirmPassword) next.confirmPassword = "Vui lòng xác nhận mật khẩu.";
    else if (form.confirmPassword !== form.password) next.confirmPassword = "Mật khẩu xác nhận chưa trùng khớp.";
    if (!form.terms) next.terms = "Vui lòng đồng ý với điều khoản và chính sách quyền riêng tư.";
    return next;
  }

  async function submit(event) {
    event.preventDefault();
    const nextErrors = validate();
    if (Object.keys(nextErrors).length) {
      setErrors(nextErrors);
      return;
    }
    const result = await register({
      name: form.name,
      username: form.username,
      email: form.email,
      password: form.password,
      role: form.role,
      styleProfile: form.styles.join(", "),
    });
    if (!result.ok) {
      setErrors((current) => ({ ...current, [result.field]: result.error }));
      return;
    }
    setSuccess(true);
    window.setTimeout(() => navigate("/profile", { replace: true }), 500);
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-8 sm:py-10">
      <div className="grid gap-8 lg:grid-cols-[0.92fr_1.08fr] lg:gap-10 xl:gap-12">
        <AuthIntro />
        <section aria-label="Form đăng ký" className="flex flex-col">
          <p className="mb-2 text-[10px] font-semibold uppercase tracking-widest text-primary">Bắt đầu cùng FashionAI</p>
          <h1 className="font-serif text-[1.65rem] font-bold leading-snug text-ink">Tạo tài khoản của bạn</h1>
          <p className="mt-1.5 mb-5 text-xs text-muted">Khám phá, chia sẻ và định hình phong cách cá nhân.</p>

          {authError && !success && <div role="alert" className="mb-4 rounded-md border border-danger/30 bg-danger/5 px-3 py-2.5 text-xs text-danger">{authError}</div>}
          {success && <div role="status" className="mb-4 rounded-md border border-success/30 bg-success-soft px-3 py-2.5 text-xs text-success">Tạo tài khoản demo thành công. Đang mở hồ sơ của bạn…</div>}

          <form onSubmit={submit} noValidate className="flex flex-col gap-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <Input id={displayNameId} label="Tên hiển thị" name="name" placeholder="Minh Anh" value={form.name} onChange={change} error={errors.name} disabled={loading || success} autoComplete="name" />
              <Input id={usernameId} label="Tên người dùng" name="username" placeholder="minhanh.style" value={form.username} onChange={change} error={errors.username} disabled={loading || success} autoComplete="username" />
            </div>
            <Input id={emailId} label="Email" name="email" type="email" placeholder="Nhập email của bạn" value={form.email} onChange={change} error={errors.email} disabled={loading || success} autoComplete="email" />
            <div className="grid gap-3 sm:grid-cols-2">
              <PasswordField id={passwordId} label="Mật khẩu" name="password" value={form.password} onChange={change} placeholder="Tạo mật khẩu" error={errors.password} disabled={loading || success} autoComplete="new-password" />
              <PasswordField id={confirmId} label="Xác nhận mật khẩu" name="confirmPassword" value={form.confirmPassword} onChange={change} placeholder="Nhập lại mật khẩu" error={errors.confirmPassword} disabled={loading || success} autoComplete="new-password" />
            </div>

            <fieldset>
              <legend className="mb-2 text-xs font-semibold text-ink">Bạn tham gia với vai trò nào?</legend>
              <div className="flex flex-wrap gap-2">
                {[["user", "Người mua sắm / Nhà sáng tạo"], ["merchant", "Nhà bán hàng"]].map(([value, label]) => (
                  <label key={value} className={`inline-flex cursor-pointer items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-[11px] ${form.role === value ? "border-primary/20 bg-primary-soft text-primary" : "border-line bg-white text-ink"}`}>
                    <input type="radio" name="role" value={value} checked={form.role === value} onChange={change} disabled={loading || success} className="accent-primary" />
                    {label}
                  </label>
                ))}
              </div>
              {form.role === "merchant" && <p className="mt-2 text-[11px] leading-relaxed text-muted">Nhà bán hàng cần bổ sung thông tin thương hiệu để xác minh. Tài khoản quản trị không đăng ký công khai.</p>}
            </fieldset>

            <fieldset>
              <legend className="mb-2 text-xs font-semibold text-ink">Phong cách bạn yêu thích <span className="font-normal text-muted">(có thể chọn nhiều)</span></legend>
              <div className="flex flex-wrap gap-2">
                {STYLE_OPTIONS.map((style) => {
                  const selected = form.styles.includes(style);
                  return <button key={style} type="button" aria-pressed={selected} disabled={loading || success} onClick={() => toggleStyle(style)} className={`rounded-full border px-3 py-1.5 text-[11px] transition ${selected ? "border-primary bg-primary text-white" : "border-line bg-white text-ink hover:border-primary hover:text-primary"}`}>{style}</button>;
                })}
              </div>
            </fieldset>

            <div>
              <label htmlFor={termsId} className="flex cursor-pointer items-start gap-2 text-[11px] leading-relaxed text-ink">
                <input id={termsId} type="checkbox" name="terms" checked={form.terms} onChange={change} disabled={loading || success} className="mt-0.5 size-3.5 shrink-0 accent-primary" />
                <span>Tôi đồng ý với <Link to="/terms" className="font-medium text-primary hover:underline">Điều khoản sử dụng</Link> và <Link to="/privacy" className="font-medium text-primary hover:underline">Chính sách quyền riêng tư</Link>.</span>
              </label>
              {errors.terms && <p role="alert" className="mt-1 text-xs text-danger">{errors.terms}</p>}
            </div>

            <Button type="submit" fullWidth loading={loading} disabled={success} icon={<ArrowRight size={16} aria-hidden="true" />}>
              {loading ? "Đang tạo tài khoản…" : "Tạo tài khoản"}
            </Button>
            <p className="text-center text-xs text-muted">Đã có tài khoản? <Link to="/login" className="font-semibold text-ink hover:text-primary">Đăng nhập</Link></p>
          </form>

          <div className="mt-6 border-t border-line pt-4">
            <p className="text-[11px] leading-relaxed text-muted">Thông tin của bạn được bảo vệ. Không chia sẻ mật khẩu hoặc mã xác thực với bất kỳ ai. Cần trợ giúp? <a href="mailto:support@fashionai.example" className="text-primary hover:underline">support@fashionai.example</a></p>
            <p className="mt-3 text-[11px] text-muted">© 2026 FashionAI • <Link to="/terms" className="hover:text-primary hover:underline">Điều khoản</Link> • <Link to="/privacy" className="hover:text-primary hover:underline">Quyền riêng tư</Link></p>
            <p className="mt-3 text-[10px] leading-relaxed text-muted">Đăng ký này chỉ tạo dữ liệu demo trong phiên hiện tại. Email chưa được xác minh; mật khẩu không được lưu vào trình duyệt.</p>
          </div>
        </section>
      </div>
    </div>
  );
}
