import { isRealApi } from "../../config/features";
import { useState, useId } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import { useAuth } from "../../hooks/useAuth";
import AuthIntro from "../../components/auth/AuthIntro";
import Input from "../../components/common/Input";
import Button from "../../components/common/Button";
import PasswordField from "../../components/common/PasswordField";
import GoogleSignInButton from "../../components/auth/GoogleSignInButton";

const STYLE_OPTIONS = ["Minimalist", "Casual", "Thanh lịch", "Nữ tính", "Streetwear", "Vintage"];

export default function RegisterPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { register, loginWithGoogle, loading, error: authError, setError } = useAuth();
  const displayNameId = useId();
  const usernameId = useId();
  const emailId = useId();
  const passwordId = useId();
  const confirmId = useId();
  const termsId = useId();
  const [form, setForm] = useState({ name: "", username: "", email: "", password: "", confirmPassword: "", role: searchParams.get("role") === "merchant" ? "merchant" : "customer", styles: [], terms: false });
  const [errors, setErrors] = useState({});
  const [success, setSuccess] = useState(false);

  function change(event) {
    const { name, value, checked, type } = event.target;
    setForm((current) => ({ ...current, [name]: type === "checkbox" ? checked : value }));
    setErrors((current) => ({ ...current, [name]: "" }));
    if (authError) setError(null);
  }

  function toggleStyle(style) {
    setForm((current) => {
      const selected = current.styles.includes(style);
      if (!selected && current.styles.length >= 3) return current;
      return {
        ...current,
        styles: selected ? current.styles.filter((item) => item !== style) : [...current.styles, style],
      };
    });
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
      confirmPassword: form.confirmPassword,
      terms: form.terms,
      role: form.role,
      styleProfile: form.styles.join(", "),
    });
    if (!result.ok) {
      if (result.field) setErrors((current) => ({ ...current, [result.field]: result.error }));
      return;
    }
    setSuccess(true);
    const destination = "/";
    window.setTimeout(() => navigate(result.requiresLogin ? "/login?registered=1" : destination, {
      replace: true,
      state: result.requiresLogin ? { from: destination } : null,
    }), 500);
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
          {success && <div role="status" className="mb-4 rounded-md border border-success/30 bg-success-soft px-3 py-2.5 text-xs text-success">{isRealApi("AUTH_API") ? "Tạo tài khoản thành công. Vui lòng đăng nhập." : "Tạo tài khoản demo thành công. Đang mở hồ sơ của bạn…"}</div>}

          <div className="mb-6 space-y-3 rounded-lg border border-line bg-white p-4">
            <h2 className="text-sm font-semibold">Đăng ký nhanh bằng Google</h2>
            <p className="text-xs leading-5 text-muted">Bắt đầu với tài khoản người dùng. Bạn có thể đăng ký Studio nhà bán hàng tại trang cá nhân sau.</p>
            <label className="flex items-start gap-2 text-xs leading-5"><input type="checkbox" name="terms" checked={form.terms} onChange={change} disabled={loading} className="mt-1 accent-primary" /><span>Tôi đồng ý với Điều khoản sử dụng và Chính sách quyền riêng tư.</span></label>
            <GoogleSignInButton disabled={loading || !form.terms} onCredential={async credential => {
              const result = await loginWithGoogle(credential, form.terms);
              if (result.ok) navigate("/", { replace: true });
            }} />
          </div>
          <p className="mb-4 text-xs text-muted">Hoặc đăng ký bằng email</p>

          <form onSubmit={submit} noValidate className="flex flex-col gap-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <Input id={displayNameId} label="Tên hiển thị" name="name" placeholder="Minh Anh" value={form.name} onChange={change} error={errors.name} disabled={loading || success} autoComplete="name" />
              <Input id={usernameId} label="Tên người dùng" name="username" placeholder="minhanh.style" value={form.username} onChange={change} error={errors.username} disabled={loading || success} autoComplete="username" />
            </div>
            <Input id={emailId} label="Email" name="email" type="email" placeholder="Nhập email của bạn" value={form.email} onChange={change} error={errors.email} disabled={loading || success} autoComplete="email" />
            <div className="grid gap-3 sm:grid-cols-2">
              <PasswordField hint="Tối thiểu 8 ký tự, bao gồm chữ hoa, chữ thường và số." id={passwordId} label="Mật khẩu" name="password" value={form.password} onChange={change} placeholder="Tạo mật khẩu" error={errors.password} disabled={loading || success} autoComplete="new-password" />
              <PasswordField id={confirmId} label="Xác nhận mật khẩu" name="confirmPassword" value={form.confirmPassword} onChange={change} placeholder="Nhập lại mật khẩu" error={errors.confirmPassword} disabled={loading || success} autoComplete="new-password" />
            </div>

            <fieldset>
              <legend className="mb-2 text-xs font-semibold text-ink">Phong cách bạn yêu thích <span className="font-normal text-muted">(tối đa 3 · đã chọn {form.styles.length}/3)</span></legend>
              <div className="flex flex-wrap gap-2">
                {STYLE_OPTIONS.map((style) => {
                  const selected = form.styles.includes(style);
                  return <button key={style} type="button" aria-pressed={selected} disabled={loading || success || (!selected && form.styles.length >= 3)} onClick={() => toggleStyle(style)} className={`rounded-full border px-3 py-1.5 text-[11px] transition disabled:cursor-not-allowed ${selected ? "border-primary bg-primary text-white" : "border-line bg-white text-ink hover:border-primary hover:text-primary disabled:opacity-50"}`}>{style}</button>;
                })}
              </div>
            </fieldset>

            <div>
              <label htmlFor={termsId} className="flex cursor-pointer items-start gap-2 text-[11px] leading-relaxed text-ink">
                <input id={termsId} type="checkbox" name="terms" checked={form.terms} onChange={change} disabled={loading || success} className="mt-0.5 size-3.5 shrink-0 accent-primary" />
                <span>Tôi đồng ý với <span className="font-medium text-primary" title="Trang điều khoản chưa có trong bản demo.">Điều khoản sử dụng</span> và <span className="font-medium text-primary" title="Trang quyền riêng tư chưa có trong bản demo.">Chính sách quyền riêng tư</span>.</span>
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
            <p className="mt-3 text-[11px] text-muted">© 2026 FashionAI • <span title="Trang điều khoản chưa có trong bản demo.">Điều khoản</span> • <span title="Trang quyền riêng tư chưa có trong bản demo.">Quyền riêng tư</span></p>
            <p className="mt-3 text-[10px] leading-relaxed text-muted">{isRealApi("AUTH_API") ? "Tài khoản được tạo trên máy chủ. Sau khi đăng ký, vui lòng đăng nhập." : "Đăng ký này chỉ tạo dữ liệu demo trong phiên hiện tại."}</p>
          </div>
        </section>
      </div>
    </div>
  );
}
