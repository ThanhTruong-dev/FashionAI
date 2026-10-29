import { useState, useId } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Eye, EyeOff, ArrowRight, LoaderCircle } from "lucide-react";
import { useAuth } from "../../hooks/useAuth";
import Input from "../../components/common/Input";
import AuthIntro from "../../components/auth/AuthIntro";

/* ─── helpers ─── */
function validateEmail(v) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v.trim());
}

/* ─── small sub-components ─── */

function Label({ htmlFor, children }) {
  return (
    <label
      htmlFor={htmlFor}
      className="mb-1.5 block text-xs font-semibold text-ink"
    >
      {children}
    </label>
  );
}

function PasswordInput({ id, value, onChange, placeholder, disabled, error }) {
  const [show, setShow] = useState(false);
  return (
    <div>
      <div className="relative">
        <input
          id={id}
          type={show ? "text" : "password"}
          value={value}
          onChange={onChange}
          placeholder={placeholder}
          disabled={disabled}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? `${id}-error` : undefined}
          className={`w-full rounded-md border bg-white px-3 py-2.5 pr-10 text-sm text-ink outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft disabled:opacity-60 ${
            error ? "border-danger" : "border-line"
          }`}
        />
        <button
          type="button"
          onClick={() => setShow((s) => !s)}
          className="absolute right-3 top-1/2 -translate-y-1/2 text-muted hover:text-ink focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2"
          aria-label={show ? "Ẩn mật khẩu" : "Hiện mật khẩu"}
          tabIndex={0}
        >
          {show ? <EyeOff size={16} aria-hidden /> : <Eye size={16} aria-hidden />}
        </button>
      </div>
      {error && (
        <p id={`${id}-error`} className="mt-1 text-xs text-danger" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}

/* ─── Main Page ─── */
export default function LoginPage() {
  const navigate = useNavigate();
  const { login, loading, error: authError, setError } = useAuth();
  const emailId = useId();
  const passwordId = useId();

  const [form, setForm] = useState(() => {
    try {
      return {
        email: localStorage.getItem("fashionai_remember_email") || "",
        password: "",
        remember: false,
      };
    } catch {
      return { email: "", password: "", remember: false };
    }
  });
  const [fieldErrors, setFieldErrors] = useState({});
  const [success, setSuccess] = useState(false);
  const [forgotMessage, setForgotMessage] = useState("");

  function handleChange(e) {
    const { name, value, type, checked } = e.target;
    setForm((f) => ({ ...f, [name]: type === "checkbox" ? checked : value }));
    // clear field error on change
    if (fieldErrors[name]) setFieldErrors((fe) => ({ ...fe, [name]: "" }));
    if (authError) setError(null);
    if (forgotMessage) setForgotMessage("");
  }

  function validate() {
    const errs = {};
    if (!form.email.trim()) errs.email = "Vui lòng nhập email.";
    else if (!validateEmail(form.email)) errs.email = "Email không đúng định dạng.";
    if (!form.password) errs.password = "Vui lòng nhập mật khẩu.";
    return errs;
  }

  async function handleSubmit(e) {
    e.preventDefault();
    const errs = validate();
    if (Object.keys(errs).length) {
      setFieldErrors(errs);
      return;
    }
    const res = await login({
      email: form.email,
      password: form.password,
      remember: form.remember,
    });
    if (res.ok) {
      setSuccess(true);
      window.setTimeout(() => navigate("/"), 500);
    }
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-8 sm:py-10">
      {/* ── Two-column grid ── */}
      <div className="grid gap-8 lg:grid-cols-[1fr_1fr] lg:gap-12 xl:grid-cols-[1.05fr_1fr]">

        <AuthIntro />

        {/* ══ RIGHT COLUMN ══ */}
        <section aria-label="Form đăng nhập" className="flex flex-col">
          {/* Tag */}
          <p className="mb-3 text-[10px] font-semibold uppercase tracking-widest text-primary">
            Chào mừng trở lại
          </p>

          <h2 className="font-serif text-[1.65rem] font-bold leading-snug text-ink">
            Đăng nhập FashionAI
          </h2>
          <p className="mt-1.5 mb-6 text-xs text-muted">
            Tiếp tục hành trình tìm phong cách dành riêng cho bạn.
          </p>

          {/* ── Form ── */}
          <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-4">
            {/* Global auth error */}
            {authError && !success && (
              <div
                role="alert"
                className="rounded-md border border-danger/30 bg-danger/5 px-3 py-2.5 text-xs text-danger"
              >
                {authError}
              </div>
            )}

            {/* Success */}
            {success && (
              <div
                role="status"
                className="rounded-md border border-success/30 bg-success-soft px-3 py-2.5 text-xs text-success"
              >
                Đăng nhập thành công! Đang chuyển hướng…
              </div>
            )}

            {/* Email */}
            <Input
              id={emailId}
              label="Email"
              name="email"
              type="email"
              placeholder="Nhập email của bạn"
              value={form.email}
              onChange={handleChange}
              disabled={loading || success}
              error={fieldErrors.email}
              autoComplete="email"
            />

            {/* Password */}
            <div>
              <Label htmlFor={passwordId}>Mật khẩu</Label>
              <PasswordInput
                id={passwordId}
                value={form.password}
                onChange={(e) =>
                  handleChange({ target: { name: "password", value: e.target.value } })
                }
                placeholder="Nhập mật khẩu"
                disabled={loading || success}
                error={fieldErrors.password}
              />
              {!fieldErrors.password && (
                <p className="mt-1 text-[11px] text-muted">
                  Mật khẩu được ẩn khi nhập.
                </p>
              )}
            </div>

            {/* Remember + Forgot */}
            {forgotMessage && <p role="status" className="text-xs text-muted">{forgotMessage}</p>}
            <div className="flex items-center justify-between gap-2">
              <label className="flex cursor-pointer items-center gap-2 text-xs text-ink select-none">
                <input
                  type="checkbox"
                  name="remember"
                  checked={form.remember}
                  onChange={handleChange}
                  disabled={loading || success}
                  className="h-3.5 w-3.5 cursor-pointer rounded border-line accent-primary"
                />
                Ghi nhớ đăng nhập
              </label>
              <button
                type="button"
                onClick={() => setForgotMessage("Chức năng đặt lại mật khẩu chưa được cấu hình trong bản demo. Không có email nào được gửi.")}
                className="text-xs font-medium text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2"
              >
                Quên mật khẩu?
              </button>
            </div>

            {/* Submit */}
            <button
              type="submit"
              disabled={loading || success}
              className="mt-1 inline-flex w-full items-center justify-center gap-2 rounded-md bg-primary px-4 py-2.5 text-sm font-semibold text-white transition hover:opacity-90 focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-4 disabled:pointer-events-none disabled:opacity-50"
            >
              {loading ? (
                <LoaderCircle size={16} className="animate-spin" aria-hidden />
              ) : (
                <ArrowRight size={16} aria-hidden />
              )}
              {loading ? "Đang đăng nhập…" : "Đăng nhập"}
            </button>

            {/* Register link */}
            <p className="text-center text-xs text-muted">
              Chưa có tài khoản?{" "}
              <Link
                to="/register"
                className="font-semibold text-ink hover:text-primary focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2"
              >
                Đăng ký ngay
              </Link>
            </p>
          </form>

          {/* ── Benefit blurb ── */}
          <div className="mt-6 rounded-lg border border-line bg-white p-4 text-xs leading-relaxed text-muted">
            <p className="mb-1 font-semibold text-ink">
              Một tài khoản, mọi cảm hứng.
            </p>
            <p>
              Lưu outfit yêu thích, theo dõi nhà sáng tạo và quản lý hồ sơ thời trang tại một nơi.
            </p>
          </div>

          {/* ── Disclaimer ── */}
          <p className="mt-4 text-[11px] leading-relaxed text-muted">
            Đây là đăng nhập mô phỏng phía trình duyệt, không phải xác thực an toàn. Dùng <span className="font-medium text-ink">demo@fashionai.example</span> / <span className="font-medium text-ink">Demo@1234</span> để trải nghiệm.
          </p>

          {/* ── Footer note ── */}
          <div className="mt-auto pt-8">
            <p className="text-[11px] text-muted">
              Thông tin của bạn được bảo vệ. Không chia sẻ mật khẩu hoặc mã xác thực với bất kỳ ai.{" "}
              <span className="text-muted">
                Cần trợ giúp?{" "}
                <a
                  href="mailto:support@fashionai.example"
                  className="text-primary hover:underline"
                >
                  support@fashionai.example
                </a>
              </span>
            </p>
            <p className="mt-3 text-[11px] text-muted">
              © 2026 FashionAI •{" "}
              <Link to="/terms" className="hover:text-primary hover:underline">
                Điều khoản
              </Link>{" "}
              •{" "}
              <Link to="/privacy" className="hover:text-primary hover:underline">
                Quyền riêng tư
              </Link>
            </p>
          </div>
        </section>
      </div>
    </div>
  );
}
