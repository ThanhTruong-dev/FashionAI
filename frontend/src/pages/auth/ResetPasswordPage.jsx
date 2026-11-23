import { isRealApi } from "../../config/features";
import { forgotPassword, resetPassword, verifyResetOtp } from "../../services/authService";
import { errorMessage } from "../../services/apiErrors";
import { useId, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ArrowLeft, Check, Mail, ShieldCheck } from "lucide-react";
import Input from "../../components/common/Input";
import PasswordField from "../../components/common/PasswordField";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export default function ResetPasswordPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const emailId = useId();
  const passwordId = useId();
  const confirmId = useId();
  const hasToken = searchParams.has("token");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [emailError, setEmailError] = useState("");
  const [passwordError, setPasswordError] = useState("");
  const [confirmError, setConfirmError] = useState("");
  const [status, setStatus] = useState("idle");
  const [otpDigits, setOtpDigits] = useState(["", "", "", "", "", ""]);
  const [otpError, setOtpError] = useState("");
  const [otpVerified, setOtpVerified] = useState(false);
  const otpRefs = useRef([]);

  function handleOtpChange(index, value) {
    const digit = value.replace(/\D/g, "").slice(-1);
    setOtpDigits((current) => {
      const next = [...current];
      next[index] = digit;
      return next;
    });
    setOtpError("");
    if (digit && index < 5) otpRefs.current[index + 1]?.focus();
  }

  function handleOtpPaste(event) {
    const pasted = (event.clipboardData?.getData("text") || "").replace(/\D/g, "").slice(0, 6);
    if (!pasted) return;
    event.preventDefault();
    setOtpDigits(Array.from({ length: 6 }, (_, i) => pasted[i] || ""));
    setOtpError("");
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

  async function requestReset(event) {
    event.preventDefault();
    if (!EMAIL_PATTERN.test(email.trim())) {
      setEmailError("Vui lòng nhập địa chỉ email hợp lệ.");
      return;
    }
    setEmailError("");
    setOtpDigits(["", "", "", "", "", ""]);
    setOtpError("");
    setOtpVerified(false);
    if (isRealApi("AUTH_API")) {
      setStatus("sending");
      try {
        await forgotPassword(email.trim());
        setStatus("sent");
      } catch (failure) {
        setEmailError(errorMessage(failure));
        setStatus("idle");
      }
    } else {
      setStatus("sent");
    }
  }

  async function verifyOtp(event) {
    event.preventDefault();
    const otpCode = otpDigits.join("");
    if (!/^\d{6}$/.test(otpCode)) {
      setOtpError("Vui lòng nhập đúng mã OTP gồm 6 chữ số.");
      return;
    }
    setOtpError("");
    if (!isRealApi("AUTH_API")) {
      setOtpVerified(true);
      return;
    }
    try {
      const response = await verifyResetOtp(email.trim(), otpCode);
      searchParams.set("token", response.token);
      setSearchParams(searchParams, { replace: true });
      setOtpVerified(true);
    } catch (failure) {
      setOtpError(errorMessage(failure));
    }
  }

  async function updatePassword(event) {
    event.preventDefault();
    let valid = true;
    if (password.length < 8) {
      setPasswordError("Mật khẩu cần có ít nhất 8 ký tự.");
      valid = false;
    } else setPasswordError("");
    if (confirmPassword !== password) {
      setConfirmError("Mật khẩu xác nhận chưa trùng khớp.");
      valid = false;
    } else setConfirmError("");
    if (valid) {
      if (isRealApi("AUTH_API")) {
        setStatus("saving");
        try {
          await resetPassword(searchParams.get("token"), password, confirmPassword);
        } catch (failure) {
          setPasswordError(errorMessage(failure));
          setStatus("sent");
          return;
        }
      }
      setStatus("complete");
      searchParams.delete("token");
      setSearchParams(searchParams, { replace: true });
    }
  }

  const complete = status === "complete";

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-8 sm:px-8 sm:py-10">
      <header className="mb-7">
        <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-widest text-primary">Tài khoản &amp; truy cập</p>
        <h1 className="font-serif text-2xl font-bold leading-snug text-ink sm:text-[1.75rem]">Lấy lại quyền truy cập</h1>
        <p className="mt-1.5 max-w-2xl text-xs leading-relaxed text-muted">Thực hiện theo 3 bước: nhận mã OTP qua email, tạo mật khẩu mới và đăng nhập lại.</p>
      </header>

      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1.7fr)_minmax(280px,0.92fr)]">
        <section className="rounded-lg border border-line bg-white p-5 sm:p-6" aria-labelledby="reset-request-title">
          <span className="inline-flex rounded bg-primary-soft px-2 py-1 text-[9px] font-semibold uppercase tracking-wide text-primary">
            {status === "sent" ? "Bước 1 · Nhập mã OTP" : "Bước 1 · Gửi yêu cầu OTP"}
          </span>
          <Mail size={17} strokeWidth={1.5} className="mt-3 text-primary" aria-hidden="true" />
          <h2 id="reset-request-title" className="mt-3 text-sm font-bold text-ink">Quên mật khẩu?</h2>
          <p className="mt-2 text-[11px] leading-relaxed text-muted">
            {status === "sent"
              ? "Nhập mã OTP 6 số đã được gửi đến email đăng ký của bạn."
              : "Nhập email đăng ký để nhận mã OTP đặt lại mật khẩu."}
          </p>
          {status === "sent" ? (
            <form onSubmit={verifyOtp} noValidate className="mt-4">
              <div>
                <label className="mb-2 block text-xs font-semibold text-ink">Mã OTP 6 số</label>
                <div className="flex gap-2">
                  {[0, 1, 2, 3, 4, 5].map((index) => (
                    <input
                      key={index}
                      ref={(element) => {
                        otpRefs.current[index] = element;
                      }}
                      value={otpDigits[index]}
                      onChange={(event) => handleOtpChange(index, event.target.value)}
                      onPaste={handleOtpPaste}
                      onKeyDown={(event) => handleOtpKeyDown(index, event)}
                      onFocus={(event) => event.target.select()}
                      inputMode="numeric"
                      maxLength={1}
                      autoComplete={index === 0 ? "one-time-code" : "off"}
                      aria-label={`OTP digit ${index + 1}`}
                      className={`size-11 rounded-md border bg-white text-center text-lg font-semibold text-ink outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft ${otpError ? "border-danger" : "border-line"}`}
                    />
                  ))}
                </div>
                {otpError && (
                  <p className="mt-1 text-xs text-danger" role="alert">
                    {otpError}
                  </p>
                )}
              </div>
              <div className="mt-3 flex flex-col items-start gap-2">
                <button type="submit" className="rounded-md bg-primary px-3.5 py-2 text-xs font-semibold text-white transition hover:opacity-90">
                  Xác nhận OTP
                </button>
                <button type="button" onClick={requestReset} className="text-xs font-semibold text-primary hover:underline">
                  Gửi lại mã OTP
                </button>
              </div>
            </form>
          ) : (
            <form onSubmit={requestReset} noValidate className="mt-4">
              <Input
                id={emailId}
                label="Email đăng ký"
                name="email"
                type="email"
                autoComplete="email"
                placeholder="Nhập email đăng ký"
                value={email}
                onChange={(event) => {
                  setEmail(event.target.value);
                  setEmailError("");
                }}
                error={emailError}
              />
              <button
                type="submit"
                disabled={status === "sending" || status === "saving"}
                className="mt-3 rounded-md bg-primary px-3.5 py-2 text-xs font-semibold text-white transition hover:opacity-90 disabled:opacity-60"
              >
                {status === "sending" ? "Đang gửi…" : "Gửi mã OTP"}
              </button>
            </form>
          )}
          {otpVerified && (
            <p role="status" className="mt-3 text-xs font-medium text-success">
              Mã OTP đã được xác minh. Hãy nhập mật khẩu mới ở khung bên cạnh.
            </p>
          )}
          <p className="mt-4 text-[10px] leading-relaxed text-muted">
            Kiểm tra cả thư mục Spam. Mã OTP có hiệu lực trong 15 phút; không chia sẻ mã với người khác.
          </p>
          <Link to="/login" className="mt-3 inline-flex items-center gap-1 text-[10px] font-medium text-primary hover:underline">
            <ArrowLeft size={12} aria-hidden="true" /> Quay lại đăng nhập
          </Link>
        </section>

        <div className="grid gap-4">
          <section
            className={`rounded-lg border bg-white p-5 transition ${hasToken ? "border-primary/40 ring-2 ring-primary-soft" : "border-line"}`}
            aria-labelledby="new-password-title"
          >
            <span
              className={`inline-flex rounded px-2 py-1 text-[9px] font-semibold uppercase tracking-wide ${hasToken ? "bg-primary-soft text-primary" : "bg-neutral-soft text-neutral"}`}
            >
              Bước 2 · Tạo mật khẩu mới
            </span>
            <h2 id="new-password-title" className="mt-3 text-sm font-bold text-ink">
              Tạo mật khẩu mới
            </h2>
            {hasToken ? (
              <form onSubmit={updatePassword} noValidate className="mt-4 space-y-3">
                <PasswordField
                  id={passwordId}
                  label="Mật khẩu mới"
                  name="password"
                  value={password}
                  onChange={(event) => {
                    setPassword(event.target.value);
                    setPasswordError("");
                  }}
                  placeholder="Tạo mật khẩu mới"
                  autoComplete="new-password"
                  error={passwordError}
                />
                <PasswordField
                  id={confirmId}
                  label="Xác nhận mật khẩu"
                  name="confirmPassword"
                  value={confirmPassword}
                  onChange={(event) => {
                    setConfirmPassword(event.target.value);
                    setConfirmError("");
                  }}
                  placeholder="Nhập lại mật khẩu"
                  autoComplete="new-password"
                  error={confirmError}
                />
                <p className="text-[10px] leading-relaxed text-muted">
                  Tối thiểu 8 ký tự; chữ hoa, chữ thường và số. Không sử dụng lại mật khẩu cũ.
                </p>
                <button
                  type="submit"
                  disabled={status === "saving"}
                  className="mt-2 inline-flex w-full items-center justify-center rounded-md bg-primary px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-[#501020] disabled:opacity-60"
                >
                  {status === "saving" ? "Đang cập nhật mật khẩu…" : "Xác nhận đổi mật khẩu"}
                </button>
              </form>
            ) : (
              <p className="mt-3 text-[11px] leading-relaxed text-muted">
                Xác minh mã OTP 6 số ở bước 1 để mở khung đặt mật khẩu mới.
              </p>
            )}
          </section>

          <section className="rounded-lg border border-line bg-white p-5" aria-labelledby="complete-title" aria-live="polite">
            <span
              className={`inline-flex rounded px-2 py-1 text-[9px] font-semibold uppercase tracking-wide ${complete ? "bg-success-soft text-success" : "bg-neutral-soft text-neutral"}`}
            >
              Bước 3 · Hoàn tất
            </span>
            <div className="mt-3 flex items-center gap-2">
              {complete && <Check size={16} className="text-success" aria-hidden="true" />}
              <h2 id="complete-title" className="text-sm font-bold text-ink">
                Mật khẩu đã được cập nhật
              </h2>
            </div>
            {complete ? (
              <>
                <p role="status" className="mt-2 text-[11px] leading-relaxed text-muted">
                  Bạn có thể đăng nhập bằng mật khẩu mới. Các phiên đăng nhập cũ sẽ được kết thúc để bảo vệ tài khoản.
                </p>
                <Link
                  to="/login"
                  className="mt-3 inline-block rounded-md bg-primary px-4 py-2 text-[11px] font-semibold text-white hover:bg-[#501020]"
                >
                  Về trang đăng nhập
                </Link>
              </>
            ) : (
              <p className="mt-2 text-[11px] leading-relaxed text-muted">
                Sau khi đặt lại thành công, bạn có thể tiếp tục đăng nhập bằng mật khẩu mới.
              </p>
            )}
          </section>
        </div>
      </div>

      <aside
        className="mt-4 flex items-start gap-2 rounded-lg border border-line bg-white px-4 py-3 text-[10px] leading-relaxed text-muted sm:items-center"
        aria-label="Thông tin bảo mật"
      >
        <ShieldCheck size={14} className="mt-0.5 shrink-0 text-ink sm:mt-0" aria-hidden="true" />
        <span>
          Không nhận được email? Chờ 60 giây trước khi gửi lại hoặc liên hệ bộ phận hỗ trợ FashionAI. Không nhập mật khẩu hoặc thông tin thanh toán trên các liên kết không rõ nguồn gốc.
        </span>
      </aside>
    </div>
  );
}
