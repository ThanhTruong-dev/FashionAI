import { isRealApi } from "../../config/features";
import { useEffect, useId, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ArrowRight, CheckCircle2, Mail, ShieldCheck } from "lucide-react";
import { useAuth } from "../../hooks/useAuth";
import { sendRegistrationOtp, verifyRegistrationOtp } from "../../services/authService";
import { errorMessage, fieldErrors } from "../../services/apiErrors";
import AuthIntro from "../../components/auth/AuthIntro";
import Input from "../../components/common/Input";
import Button from "../../components/common/Button";
import PasswordField from "../../components/common/PasswordField";

const STYLE_OPTIONS = ["Tối giản", "Thường ngày", "Thanh lịch", "Nữ tính", "Đường phố", "Hoài cổ"];
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export default function RegisterPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { register, loading, error: authError, setError } = useAuth();
  const requiresEmailOtp = isRealApi("AUTH_API");

  const displayNameId = useId();
  const usernameId = useId();
  const emailId = useId();
  const passwordId = useId();
  const confirmId = useId();
  const termsId = useId();

  const [form, setForm] = useState({
    name: "",
    username: "",
    email: "",
    password: "",
    confirmPassword: "",
    role: searchParams.get("role") === "merchant" ? "merchant" : "customer",
    styles: [],
    terms: false,
  });
  const [errors, setErrors] = useState({});
  const [success, setSuccess] = useState(false);

  // Email OTP verification state
  const [otpDigits, setOtpDigits] = useState(["", "", "", "", "", ""]);
  const [otpSentTo, setOtpSentTo] = useState("");
  const [otpVerifiedEmail, setOtpVerifiedEmail] = useState("");
  const [verificationToken, setVerificationToken] = useState("");
  const [otpStatus, setOtpStatus] = useState("idle"); // idle | sending | sent | verifying | verified
  const [otpMessage, setOtpMessage] = useState("");
  const [otpError, setOtpError] = useState("");
  const [resendCooldown, setResendCooldown] = useState(0);
  const otpRefs = useRef([]);

  useEffect(() => {
    if (resendCooldown <= 0) return undefined;
    const timer = window.setInterval(() => {
      setResendCooldown((prev) => (prev <= 1 ? 0 : prev - 1));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [resendCooldown]);

  const normalizedEmail = form.email.trim().toLowerCase();
  const isEmailVerified =
    requiresEmailOtp &&
    Boolean(verificationToken) &&
    otpVerifiedEmail === normalizedEmail &&
    normalizedEmail.length > 0;
  const hasSentOtpForCurrentEmail =
    requiresEmailOtp && otpSentTo === normalizedEmail && normalizedEmail.length > 0;

  function change(event) {
    const { name, value, checked, type } = event.target;
    setForm((current) => ({ ...current, [name]: type === "checkbox" ? checked : value }));
    setErrors((current) => ({ ...current, [name]: "" }));
    if (authError) setError(null);

    if (name === "email") {
      const nextNormalized = value.trim().toLowerCase();
      if (nextNormalized !== otpVerifiedEmail) {
        setVerificationToken("");
        setOtpVerifiedEmail("");
      }
      if (nextNormalized !== otpSentTo) {
        setOtpDigits(["", "", "", "", "", ""]);
        setOtpStatus("idle");
        setOtpMessage("");
        setOtpError("");
      }
    }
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

  function handleOtpChange(index, value) {
    const digit = value.replace(/\D/g, "").slice(-1);
    setOtpDigits((current) => {
      const next = [...current];
      next[index] = digit;
      return next;
    });
    setOtpError("");
    setErrors((current) => ({ ...current, emailOtp: "" }));
    if (digit && index < 5) otpRefs.current[index + 1]?.focus();
  }

  function handleOtpPaste(event) {
    const pasted = (event.clipboardData?.getData("text") || "").replace(/\D/g, "").slice(0, 6);
    if (!pasted) return;
    event.preventDefault();
    setOtpDigits(Array.from({ length: 6 }, (_, i) => pasted[i] || ""));
    setOtpError("");
    setErrors((current) => ({ ...current, emailOtp: "" }));
    otpRefs.current[Math.min(pasted.length, 5)]?.focus();
  }

  function handleOtpKeyDown(index, event) {
    if (event.key === "Backspace") {
      event.preventDefault();
      if (otpDigits[index]) {
        setOtpDigits((current) => {
          const next = [...current];
          next[index] = "";
          return next;
        });
      } else if (index > 0) {
        setOtpDigits((current) => {
          const next = [...current];
          next[index - 1] = "";
          return next;
        });
        otpRefs.current[index - 1]?.focus();
      }
    } else if (event.key === "ArrowLeft" && index > 0) {
      otpRefs.current[index - 1]?.focus();
    } else if (event.key === "ArrowRight" && index < 5) {
      otpRefs.current[index + 1]?.focus();
    }
  }

  async function handleSendOtp() {
    if (!EMAIL_PATTERN.test(form.email.trim())) {
      setErrors((current) => ({ ...current, email: "Vui lòng nhập email đúng định dạng trước khi nhận mã OTP." }));
      return false;
    }
    setErrors((current) => ({ ...current, email: "", emailOtp: "" }));
    setOtpError("");
    setOtpMessage("");
    if (authError) setError(null);

    setOtpStatus("sending");
    try {
      const data = await sendRegistrationOtp(form.email.trim(), form.username.trim());
      setOtpSentTo(normalizedEmail);
      setOtpVerifiedEmail("");
      setVerificationToken("");
      setOtpDigits(["", "", "", "", "", ""]);
      setOtpStatus("sent");
      setResendCooldown(data?.resendCooldownSeconds || 45);
      setOtpMessage(data?.message || "Mã OTP 6 số đã được gửi tới email của bạn.");
      window.setTimeout(() => otpRefs.current[0]?.focus(), 60);
      return true;
    } catch (failure) {
      const fErrors = fieldErrors(failure);
      if (fErrors.email || fErrors.username) {
        setErrors((current) => ({
          ...current,
          ...(fErrors.email ? { email: fErrors.email } : {}),
          ...(fErrors.username ? { username: fErrors.username } : {}),
        }));
      }
      setOtpError(errorMessage(failure));
      setOtpStatus(hasSentOtpForCurrentEmail ? "sent" : "idle");
      return false;
    }
  }

  async function handleVerifyOtp() {
    const code = otpDigits.join("");
    if (!/^\d{6}$/.test(code)) {
      setOtpError("Vui lòng nhập đầy đủ mã OTP gồm 6 chữ số.");
      return;
    }
    setOtpError("");
    setErrors((current) => ({ ...current, emailOtp: "" }));
    setOtpStatus("verifying");
    try {
      const data = await verifyRegistrationOtp(form.email.trim(), code);
      setVerificationToken(data.verificationToken);
      setOtpVerifiedEmail(normalizedEmail);
      setOtpStatus("verified");
      setOtpMessage(data.message || "Xác minh email thành công.");
    } catch (failure) {
      setOtpError(errorMessage(failure));
      setOtpStatus("sent");
    }
  }

  function validate() {
    const next = {};
    if (!form.name.trim()) next.name = "Vui lòng nhập tên hiển thị.";
    if (!form.username.trim()) next.username = "Vui lòng nhập tên người dùng.";
    else if (!/^[a-zA-Z0-9_.]{3,20}$/.test(form.username.trim())) next.username = "Tên người dùng không hợp lệ.";
    if (!form.email.trim()) next.email = "Vui lòng nhập email.";
    else if (!EMAIL_PATTERN.test(form.email.trim())) next.email = "Email không đúng định dạng.";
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

    const typedOtp = otpDigits.join("");
    if (requiresEmailOtp && !isEmailVerified) {
      if (!hasSentOtpForCurrentEmail) {
        await handleSendOtp();
        return;
      }
      if (!/^\d{6}$/.test(typedOtp)) {
        setOtpError("Vui lòng nhập đủ mã OTP 6 chữ số đã gửi về email của bạn.");
        otpRefs.current[0]?.focus();
        return;
      }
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
      verificationToken: isEmailVerified ? verificationToken : undefined,
      emailOtp: !isEmailVerified && /^\d{6}$/.test(typedOtp) ? typedOtp : undefined,
    });
    if (!result.ok) {
      if (result.field === "emailOtp") {
        setOtpError(result.error);
      } else if (result.field) {
        setErrors((current) => ({ ...current, [result.field]: result.error }));
      }
      return;
    }
    setSuccess(true);
    const destination = form.role === "merchant" ? "/profile/merchant-registration" : "/";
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
          {success && <div role="status" className="mb-4 rounded-md border border-success/30 bg-success-soft px-3 py-2.5 text-xs text-success">{requiresEmailOtp ? "Xác minh email & tạo tài khoản thành công. Vui lòng đăng nhập." : "Tạo tài khoản demo thành công. Đang mở hồ sơ của bạn…"}</div>}

          <p className="mb-4 text-xs text-muted">Đăng ký bằng email (có xác minh mã OTP)</p>

          <form onSubmit={submit} noValidate className="flex flex-col gap-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <Input id={displayNameId} label="Tên hiển thị" name="name" placeholder="Minh Anh" value={form.name} onChange={change} error={errors.name} disabled={loading || success} autoComplete="name" />
              <Input id={usernameId} label="Tên người dùng" name="username" placeholder="minhanh.style" value={form.username} onChange={change} error={errors.username} disabled={loading || success} autoComplete="username" />
            </div>

            <div className="space-y-2.5">
              <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
                <div className="min-w-0 flex-1">
                  <Input
                    id={emailId}
                    label="Email"
                    name="email"
                    type="email"
                    placeholder="Nhập email của bạn"
                    value={form.email}
                    onChange={change}
                    error={errors.email}
                    disabled={loading || success}
                    autoComplete="email"
                  />
                </div>
                {requiresEmailOtp && (
                  <div className="shrink-0">
                    {isEmailVerified ? (
                      <span className="inline-flex h-[42px] items-center gap-1.5 rounded-md border border-success/30 bg-success-soft px-3 text-xs font-semibold text-success">
                        <CheckCircle2 size={15} aria-hidden="true" />
                        Đã xác minh
                      </span>
                    ) : (
                      <Button
                        type="button"
                        variant="secondary"
                        onClick={handleSendOtp}
                        loading={otpStatus === "sending"}
                        disabled={loading || success || resendCooldown > 0 || !form.email.trim()}
                        className="h-[42px] whitespace-nowrap px-3.5 text-xs"
                        icon={<Mail size={14} aria-hidden="true" />}
                      >
                        {resendCooldown > 0
                          ? `Gửi lại (${resendCooldown}s)`
                          : hasSentOtpForCurrentEmail
                            ? "Gửi lại OTP"
                            : "Gửi mã OTP"}
                      </Button>
                    )}
                  </div>
                )}
              </div>

              {requiresEmailOtp && hasSentOtpForCurrentEmail && !isEmailVerified && (
                <div className="rounded-lg border border-primary/25 bg-primary-soft/40 p-3.5">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="flex items-center gap-1.5 text-xs font-semibold text-ink">
                        <ShieldCheck size={14} className="text-primary" aria-hidden="true" />
                        Nhập mã OTP 6 chữ số
                      </p>
                      <p className="mt-0.5 text-[11px] text-muted">
                        Mã đã gửi tới <strong className="text-ink">{form.email.trim()}</strong> (hiệu lực 5 phút).
                      </p>
                    </div>
                  </div>

                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    <div className="flex gap-1.5">
                      {[0, 1, 2, 3, 4, 5].map((index) => (
                        <input
                          key={index}
                          ref={(element) => {
                            otpRefs.current[index] = element;
                          }}
                          type="text"
                          inputMode="numeric"
                          maxLength={1}
                          value={otpDigits[index]}
                          onChange={(event) => handleOtpChange(index, event.target.value)}
                          onKeyDown={(event) => handleOtpKeyDown(index, event)}
                          onPaste={handleOtpPaste}
                          disabled={loading || success || otpStatus === "verifying"}
                          aria-label={`Chữ số OTP thứ ${index + 1}`}
                          className="h-10 w-9 rounded-md border border-line bg-white text-center text-sm font-bold text-ink focus:border-primary focus:outline-none sm:w-10"
                        />
                      ))}
                    </div>

                    <Button
                      type="button"
                      size="sm"
                      onClick={handleVerifyOtp}
                      loading={otpStatus === "verifying"}
                      disabled={loading || success || otpDigits.join("").length < 6}
                      className="h-10 px-3 text-xs"
                    >
                      Xác minh OTP
                    </Button>
                  </div>

                  {otpMessage && !otpError && (
                    <p role="status" className="mt-2 text-[11px] text-primary">
                      {otpMessage}
                    </p>
                  )}
                  {otpError && (
                    <p role="alert" className="mt-2 text-xs text-danger">
                      {otpError}
                    </p>
                  )}
                </div>
              )}

              {requiresEmailOtp && !hasSentOtpForCurrentEmail && otpError && (
                <p role="alert" className="text-xs text-danger">
                  {otpError}
                </p>
              )}
            </div>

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
                <span>Tôi đồng ý với <Link to="/terms" target="_blank" rel="noreferrer" className="font-medium text-primary hover:underline">Điều khoản sử dụng</Link> và <Link to="/privacy" target="_blank" rel="noreferrer" className="font-medium text-primary hover:underline">Chính sách quyền riêng tư</Link>.</span>
              </label>
              {errors.terms && <p role="alert" className="mt-1 text-xs text-danger">{errors.terms}</p>}
            </div>

            <Button type="submit" fullWidth loading={loading || otpStatus === "sending"} disabled={success} icon={<ArrowRight size={16} aria-hidden="true" />}>
              {loading
                ? "Đang tạo tài khoản…"
                : requiresEmailOtp && !isEmailVerified && !hasSentOtpForCurrentEmail
                  ? "Gửi mã OTP & Tiếp tục"
                  : "Tạo tài khoản"}
            </Button>
            <p className="text-center text-xs text-muted">Đã có tài khoản? <Link to="/login" className="font-semibold text-ink hover:text-primary">Đăng nhập</Link></p>
          </form>

          <div className="mt-6 border-t border-line pt-4">
            <p className="text-[11px] leading-relaxed text-muted">Thông tin của bạn được bảo vệ. Không chia sẻ mật khẩu hoặc mã xác thực với bất kỳ ai. Cần trợ giúp? <a href="mailto:support@fashionai.example" className="text-primary hover:underline">support@fashionai.example</a></p>
            <p className="mt-3 text-[11px] text-muted">© 2026 FashionAI • <Link to="/terms" target="_blank" rel="noreferrer" className="hover:text-primary hover:underline">Điều khoản</Link> • <Link to="/privacy" target="_blank" rel="noreferrer" className="hover:text-primary hover:underline">Quyền riêng tư</Link></p>
            <p className="mt-3 text-[10px] leading-relaxed text-muted">{requiresEmailOtp ? "Email được xác minh bằng mã OTP 6 số trước khi kích hoạt tài khoản trên máy chủ." : "Đăng ký này chỉ tạo dữ liệu demo trong phiên hiện tại."}</p>
          </div>
        </section>
      </div>
    </div>
  );
}
