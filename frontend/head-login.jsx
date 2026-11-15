import { isRealApi } from "../../config/features";
import { useState, useId, useEffect, useRef, useCallback } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ArrowRight, LoaderCircle } from "lucide-react";
import { useAuth } from "../../hooks/useAuth";
import Input from "../../components/common/Input";
import AuthIntro from "../../components/auth/AuthIntro";
import PasswordField from "../../components/common/PasswordField";
import GoogleSignInButton from "../../components/auth/GoogleSignInButton";

const DEFAULT_FACEBOOK_APP_ID = "1828651654999475";
const FACEBOOK_LOGIN_STATE_KEY = "fashionai_facebook_login_state";
// `email` is rejected by Meta for apps that have not been granted that
// permission. Keep the login flow usable with the always-available profile
// permission; the API handles accounts where Meta does not return an email.
const FACEBOOK_LOGIN_SCOPE = "public_profile";

/* ─── helpers ─── */
function validateEmail(v) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v.trim());
}

function getRoleHome(role) {
  const normalizedRole = String(role || "").trim().toLowerCase();
  if (normalizedRole === "admin") return "/admin";
  if (normalizedRole === "merchant") return "/";
  return "/";
}

function getPostLoginDestination(role, requestedPath) {
  const roleHome = getRoleHome(role);
  const normalizedRole = String(role || "").trim().toLowerCase();
  if (normalizedRole === "admin") return roleHome;

  if (typeof requestedPath !== "string" || !requestedPath.startsWith("/") || requestedPath.startsWith("//")) {
    return roleHome;
  }

  const targetRole = requestedPath === "/admin" || requestedPath.startsWith("/admin/")
    ? "admin"
    : requestedPath === "/merchant" || requestedPath.startsWith("/merchant/")
      ? "merchant"
      : null;

  return targetRole && targetRole !== normalizedRole ? roleHome : requestedPath;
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

/* ─── Main Page ─── */
export default function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
<<<<<<< Updated upstream
  const { login, loginWithGoogle, loading, error: authError, setError } = useAuth();
=======
  const { login, loginWithGoogle, loginWithFacebook, loading, error: authError, setError } = useAuth();
>>>>>>> Stashed changes
  const emailId = useId();
  const passwordId = useId();
  const googleButtonRef = useRef(null);
  const googleClientId = import.meta.env.VITE_GOOGLE_CLIENT_ID;
  const facebookAppId = import.meta.env.VITE_FACEBOOK_APP_ID || DEFAULT_FACEBOOK_APP_ID;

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
  const [facebookReady, setFacebookReady] = useState(false);

  const continueFacebookLogin = useCallback(async (accessToken) => {
    const result = await loginWithFacebook(accessToken);
      if (!result.ok) return;
      setSuccess(true);
      const destination = getPostLoginDestination(result.user?.role, location.state?.from);
      window.setTimeout(() => navigate(destination, { replace: true }), 500);
  }, [loginWithFacebook, location.state?.from, navigate]);

  function redirectToFacebookLogin() {
    try {
      const state = window.crypto.randomUUID();
      sessionStorage.setItem(FACEBOOK_LOGIN_STATE_KEY, state);
      const redirectUri = `${window.location.origin}/login`;
      const loginUrl = new URL("https://www.facebook.com/v27.0/dialog/oauth");
      loginUrl.search = new URLSearchParams({
        client_id: facebookAppId,
        redirect_uri: redirectUri,
        response_type: "token",
        scope: FACEBOOK_LOGIN_SCOPE,
        state,
      }).toString();
      window.location.assign(loginUrl.toString());
    } catch {
      setError("Không thể chuyển đến Facebook. Hãy kiểm tra kết nối mạng và thử lại.");
    }
  }

  useEffect(() => {
    if (!window.location.hash.includes("access_token=") && !window.location.hash.includes("error=")) return;

    const params = new URLSearchParams(window.location.hash.slice(1));
    const returnedState = params.get("state");
    const expectedState = sessionStorage.getItem(FACEBOOK_LOGIN_STATE_KEY);
    sessionStorage.removeItem(FACEBOOK_LOGIN_STATE_KEY);
    window.history.replaceState(null, "", `${window.location.pathname}${window.location.search}`);

    if (!expectedState || returnedState !== expectedState) {
      setError("Phiên đăng nhập Facebook không hợp lệ. Vui lòng thử lại.");
      return;
    }

    const accessToken = params.get("access_token");
    if (accessToken) {
      continueFacebookLogin(accessToken);
      return;
    }

    if (params.has("error")) setError("Bạn đã hủy đăng nhập Facebook hoặc chưa cấp quyền cần thiết.");
  }, [continueFacebookLogin, setError]);

  function handleChange(e) {
    const { name, value, type, checked } = e.target;
    setForm((f) => ({ ...f, [name]: type === "checkbox" ? checked : value }));
    // clear field error on change
    if (fieldErrors[name]) setFieldErrors((fe) => ({ ...fe, [name]: "" }));
    if (authError) setError(null);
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
      const destination = getPostLoginDestination(res.user?.role, location.state?.from);
      window.setTimeout(() => navigate(destination, { replace: true }), 500);
    }
  }

  useEffect(() => {
    const container = googleButtonRef.current;
    if (!googleClientId || !container) return undefined;

    let active = true;
    const renderGoogleButton = () => {
      if (!active || !window.google?.accounts?.id || !googleButtonRef.current) return;
      window.google.accounts.id.initialize({
        client_id: googleClientId,
        callback: async ({ credential }) => {
          if (!active || !credential) return;
          const result = await loginWithGoogle(credential);
          if (result.ok) {
            setSuccess(true);
            const destination = getPostLoginDestination(result.user?.role, location.state?.from);
            window.setTimeout(() => navigate(destination, { replace: true }), 500);
          }
        },
      });
      const width = Math.max(180, Math.min(Math.floor(googleButtonRef.current.clientWidth), 400));
      window.google.accounts.id.renderButton(googleButtonRef.current, {
        type: "standard",
        theme: "outline",
        size: "large",
        shape: "pill",
        text: "signin_with",
        locale: "vi",
        width,
      });
    };
    const scriptUrl = "https://accounts.google.com/gsi/client";
    let script = document.querySelector(`script[src="${scriptUrl}"]`);
    const handleLoad = () => renderGoogleButton();
    const handleError = () => setError("Không tải được dịch vụ đăng nhập Google. Vui lòng thử lại.");

    if (window.google?.accounts?.id) {
      renderGoogleButton();
    } else {
      if (!script) {
        script = document.createElement("script");
        script.src = scriptUrl;
        script.async = true;
        script.defer = true;
        document.head.appendChild(script);
      }
      script.addEventListener("load", handleLoad);
      script.addEventListener("error", handleError);
    }

    return () => {
      active = false;
      script?.removeEventListener("load", handleLoad);
      script?.removeEventListener("error", handleError);
      if (container) container.replaceChildren();
    };
  }, [googleClientId, loginWithGoogle, location.state?.from, navigate, setError]);

  useEffect(() => {
    if (!facebookAppId) return undefined;

    let active = true;
    const initializedAppIdKey = "__fashionAiFacebookSdkAppId";
    const scriptUrl = "https://connect.facebook.net/en_US/sdk.js";
    const previousInit = window.fbAsyncInit;
    const initialize = () => {
      if (!window.FB) return;
      try {
        if (window[initializedAppIdKey] !== facebookAppId) {
          window.FB.init({ appId: facebookAppId, cookie: true, xfbml: false, version: "v27.0" });
          window[initializedAppIdKey] = facebookAppId;
        }
        if (active) setFacebookReady(true);
      } catch {
        if (active) setError("Không thể khởi tạo Facebook Login. Hãy kiểm tra App ID và miền localhost trong Meta Developer.");
      }
    };
    const initCallback = () => {
      previousInit?.();
      initialize();
    };
    window.fbAsyncInit = initCallback;

    let script = document.getElementById("facebook-jssdk");
    const handleLoad = initialize;
    const handleError = () => setError("Không tải được dịch vụ đăng nhập Facebook. Vui lòng thử lại.");
    if (window.FB) {
      initialize();
    } else {
      if (!script) {
        script = document.createElement("script");
        script.id = "facebook-jssdk";
        script.src = scriptUrl;
        script.async = true;
        script.defer = true;
        document.head.appendChild(script);
      }
      script.addEventListener("load", handleLoad);
      script.addEventListener("error", handleError);
    }

    return () => {
      active = false;
      script?.removeEventListener("load", handleLoad);
      script?.removeEventListener("error", handleError);
      if (window.fbAsyncInit === initCallback) window.fbAsyncInit = previousInit;
    };
  }, [facebookAppId, setError]);

  async function handleFacebookLogin() {
    if (!facebookAppId) {
      setError("Facebook Login chưa được cấu hình.");
      return;
    }

    setError(null);
    if (!facebookReady || !window.FB) {
      redirectToFacebookLogin();
      return;
    }

    try {
      window.FB.login(async (response) => {
        const accessToken = response?.authResponse?.accessToken;
        if (!accessToken) {
          if (response?.status === "unknown") {
            setError("Bạn đã hủy đăng nhập Facebook hoặc chưa cấp quyền cần thiết.");
          } else {
            setError("Facebook chưa trả về thông tin đăng nhập. Thử lại bằng chuyển hướng.");
          }
          return;
        }

        continueFacebookLogin(accessToken);
      }, { scope: FACEBOOK_LOGIN_SCOPE, return_scopes: true });
    } catch {
      redirectToFacebookLogin();
    }
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-8 sm:py-10">
      <div id="fb-root" aria-hidden="true" />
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
          <div className="mb-5 space-y-2">
            <GoogleSignInButton disabled={loading || success} onCredential={async credential => {
              const result = await loginWithGoogle(credential);
              if (result.ok) navigate("/", { replace: true });
            }} />
            <p className="text-xs text-muted">Chưa có tài khoản? <Link to="/register" className="text-primary underline">Đăng ký nhanh bằng Google</Link></p>
          </div>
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
              <PasswordField
                toggleClassName="focus-visible:outline-offset-2"
                toggleTabIndex={0}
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
              <Link
                to="/reset-password"
                className="text-xs font-medium text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2"
              >
                Quên mật khẩu?
              </Link>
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

            <div className="flex items-center gap-3 py-1" aria-hidden="true">
              <span className="h-px flex-1 bg-line" />
              <span className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted">Hoặc</span>
              <span className="h-px flex-1 bg-line" />
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              {googleClientId ? (
                <div className="flex h-[50px] min-w-0 w-full items-center justify-center overflow-hidden" aria-label="Đăng nhập bằng Google">
                  <div ref={googleButtonRef} className="flex h-full w-full items-center justify-center" />
                </div>
              ) : (
                <p role="status" className="flex h-[58px] items-center justify-center rounded-full border border-line bg-white px-3 text-center text-xs text-muted">Google Sign-In chưa được cấu hình.</p>
              )}
              <button
                type="button"
                onClick={handleFacebookLogin}
                disabled={loading || success}
                aria-label="Đăng nhập bằng Facebook"
                className="inline-flex h-[50px] min-w-0 w-full items-center justify-center gap-2 whitespace-nowrap rounded-full border border-[#dadce0] bg-white px-3 text-[14px] font-normal leading-none text-[#1f1f1f] transition hover:border-[#b8bcc1] hover:bg-[#f8f9fa] focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2 active:bg-[#f1f3f4] disabled:cursor-not-allowed disabled:opacity-60"
              >
                <span aria-hidden="true" className="grid size-5 shrink-0 place-items-center rounded-full bg-[#1877F2] text-[16px] font-bold leading-none text-white">f</span>
                {loading ? "Đang đăng nhập…" : "Đăng nhập bằng Facebook"}
              </button>
            </div>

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
          {!isRealApi("AUTH_API") && <p className="mt-4 text-[11px] leading-relaxed text-muted">
            Đây là đăng nhập mô phỏng phía trình duyệt, không phải xác thực an toàn. Tài khoản demo: <span className="font-medium text-ink">demo@fashionai.example / Demo@1234</span>. Tài khoản Admin: <span className="font-medium text-ink">admin@fashionai.example / Admin@1234</span>.
          </p>}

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
              <span title="Trang điều khoản chưa có trong bản demo.">
                Điều khoản
              </span>{" "}
              •{" "}
              <span title="Trang quyền riêng tư chưa có trong bản demo.">
                Quyền riêng tư
              </span>
            </p>
          </div>
        </section>
      </div>
    </div>
  );
}
