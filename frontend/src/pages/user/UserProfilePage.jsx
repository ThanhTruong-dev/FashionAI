import { useMemo, useRef, useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import {
  AlertCircle, Check, CheckCircle2, Clock3, Download, ImagePlus, LockKeyhole,
  LogOut, Mail, ShieldCheck, Trash2, UserRound,
} from "lucide-react";
import { useAuth } from "../../hooks/useAuth";
import Badge from "../../components/common/Badge";
import Button from "../../components/common/Button";
import Card from "../../components/common/Card";
import Input from "../../components/common/Input";
import { mockFashionProfile, occasions as fashionOccasions, styles as fashionStyles } from "../../mocks/recommend";
import formatHeight from "../../utils/formatHeight";
import formatPrice from "../../utils/formatPrice";
import fashionHero from "../../assets/images/hero.png";

const tabs = [
  { id: "personal", label: "Thông tin cá nhân" },
  { id: "style", label: "Hồ sơ thời trang" },
  { id: "privacy", label: "Thông báo & bảo mật" },
];
const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function formatDate(value) {
  if (!value) return "Chưa ghi nhận";
  return new Intl.DateTimeFormat("vi-VN", { day: "2-digit", month: "2-digit", year: "numeric" }).format(new Date(`${value}T00:00:00`));
}

function getProfile(session) {
  return {
    name: session.name || "",
    username: session.username || "",
    bio: session.bio || "",
    email: session.email || "",
    avatar: session.avatar || "",
    publicProfile: session.publicProfile ?? true,
    weeklyStyleEmail: Boolean(session.weeklyStyleEmail),
  };
}

function getFashionProfile(session) {
  const stored = session?.fashionProfile || mockFashionProfile;
  return {
    ...mockFashionProfile,
    ...stored,
    styles: [...(stored.styles || (stored.style ? [stored.style] : mockFashionProfile.styles))],
    occasions: [...(stored.occasions || mockFashionProfile.occasions)],
  };
}

async function createAvatarPreview(file) {
  const bitmap = await createImageBitmap(file);
  try {
    if (bitmap.width * bitmap.height > 50_000_000) throw new Error("Ảnh có độ phân giải quá lớn.");
    let scale = Math.min(1, 640 / Math.max(bitmap.width, bitmap.height));
    for (let attempt = 0; attempt < 4; attempt += 1) {
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(bitmap.width * scale));
      canvas.height = Math.max(1, Math.round(bitmap.height * scale));
      const context = canvas.getContext("2d");
      if (!context) throw new Error("Trình duyệt không thể xử lý ảnh này.");
      context.fillStyle = "#ffffff";
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
      for (const quality of [0.84, 0.72, 0.6]) {
        const blob = await new Promise((resolve, reject) => {
          canvas.toBlob((result) => result ? resolve(result) : reject(new Error("Không thể xử lý ảnh.")), "image/jpeg", quality);
        });
        if (blob.size <= 200 * 1024) {
          return await new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(reader.result);
            reader.onerror = () => reject(new Error("Không đọc được ảnh đã chọn."));
            reader.readAsDataURL(blob);
          });
        }
      }
      scale *= 0.72;
    }
    throw new Error("Ảnh không thể tối ưu đủ nhỏ. Hãy chọn ảnh có độ phân giải thấp hơn.");
  } finally {
    bitmap.close();
  }
}

export default function UserProfilePage() {
  const { session, updateProfile, logout } = useAuth();
  const navigate = useNavigate();
  const fileRef = useRef(null);
  const [draft, setDraft] = useState(() => session ? getProfile(session) : null);
  const [fashionDraft, setFashionDraft] = useState(() => session ? getFashionProfile(session) : null);
  const [activeTab, setActiveTab] = useState("personal");
  const [modal, setModal] = useState("");
  const [modalValues, setModalValues] = useState({ email: "", currentPassword: "", newPassword: "", confirmPassword: "" });
  const [modalError, setModalError] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [readingAvatar, setReadingAvatar] = useState(false);

  const dirty = useMemo(() => {
    if (!session || !draft) return false;
    return Object.keys(draft).some((key) => draft[key] !== (getProfile(session)[key] ?? ""));
  }, [draft, session]);
  const fashionDirty = useMemo(() => {
    if (!session || !fashionDraft) return false;
    return JSON.stringify(fashionDraft) !== JSON.stringify(getFashionProfile(session));
  }, [fashionDraft, session]);

  if (!session || !draft) return <Navigate to="/login" replace />;

  function setField(name, value) {
    setDraft((current) => ({ ...current, [name]: value }));
    setMessage("");
    setError("");
  }

  function saveProfile(event) {
    event?.preventDefault();
    if (saving) return;
    if (!draft.name.trim()) {
      setError("Tên hiển thị không được để trống.");
      return;
    }
    if (!/^[\p{L}\p{N}_.]{3,24}$/u.test(draft.username.trim())) {
      setError("Tên người dùng cần từ 3–24 ký tự chữ, số, dấu chấm hoặc gạch dưới.");
      return;
    }
    if (!emailPattern.test(draft.email.trim())) {
      setError("Email không đúng định dạng.");
      return;
    }
    setSaving(true);
    window.setTimeout(() => {
      const changedEmail = draft.email.trim() !== session.email;
      updateProfile({
        name: draft.name.trim(),
        username: draft.username.trim(),
        bio: draft.bio,
        email: draft.email.trim(),
        emailVerified: changedEmail ? false : session.emailVerified,
        avatar: draft.avatar,
        publicProfile: draft.publicProfile,
        weeklyStyleEmail: draft.weeklyStyleEmail,
      });
      setDraft((current) => ({ ...current, name: current.name.trim(), username: current.username.trim(), email: current.email.trim() }));
      setMessage(changedEmail
        ? "Thông tin demo đã lưu. Email mới chưa được xác minh; không có thư nào được gửi."
        : "Thông tin cá nhân đã được lưu trong dữ liệu demo.");
      setError("");
      setSaving(false);
    }, 300);
  }

  function setFashionField(name, value) {
    setFashionDraft((current) => ({ ...current, [name]: value }));
    setMessage("");
    setError("");
  }

  function toggleFashionStyle(style) {
    if (fashionDraft.styles.includes(style)) {
      setFashionField("styles", fashionDraft.styles.filter((item) => item !== style));
    } else if (fashionDraft.styles.length >= 3) {
      setError("Bạn có thể chọn tối đa 3 phong cách.");
    } else {
      setFashionField("styles", [...fashionDraft.styles, style]);
    }
  }

  function toggleOccasion(occasion) {
    setFashionField("occasions", fashionDraft.occasions.includes(occasion)
      ? fashionDraft.occasions.filter((item) => item !== occasion)
      : [...fashionDraft.occasions, occasion]);
  }

  function saveFashionProfile(event) {
    event?.preventDefault();
    if (saving) return;
    const height = Number(fashionDraft.height);
    const weight = Number(fashionDraft.weight);
    const budgetMin = Number(fashionDraft.budgetMin);
    const budgetMax = Number(fashionDraft.budgetMax);
    if (!Number.isFinite(height) || height < 80 || height > 250) {
      setError("Chiều cao cần nằm trong khoảng 80–250 cm.");
      return;
    }
    if (!Number.isFinite(weight) || weight < 20 || weight > 350) {
      setError("Cân nặng cần nằm trong khoảng 20–350 kg.");
      return;
    }
    if (fashionDraft.styles.length > 3) {
      setError("Bạn có thể chọn tối đa 3 phong cách.");
      return;
    }
    if (fashionDraft.budgetMin === "" || fashionDraft.budgetMax === "" || !Number.isFinite(budgetMin) || budgetMin < 0 || !Number.isFinite(budgetMax) || budgetMax < budgetMin) {
      setError("Ngân sách cần hợp lệ và mức đến phải lớn hơn hoặc bằng mức từ.");
      return;
    }
    setSaving(true);
    window.setTimeout(() => {
      const saved = {
        ...fashionDraft,
        height,
        weight,
        budgetMin,
        budgetMax,
        styles: [...fashionDraft.styles],
        style: fashionDraft.styles[0] || "",
        occasions: [...fashionDraft.occasions],
        updatedAt: new Date().toISOString().slice(0, 10),
      };
      updateProfile({ fashionProfile: saved, styleProfile: saved.styles.join(", ") });
      setFashionDraft(saved);
      setMessage("Hồ sơ thời trang đã được lưu trong dữ liệu demo.");
      setError("");
      setSaving(false);
    }, 300);
  }

  async function selectAvatar(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    if (!["image/jpeg", "image/png"].includes(file.type)) {
      setError("Ảnh đại diện cần có định dạng JPG hoặc PNG.");
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setError("Ảnh đại diện không được vượt quá 5 MB.");
      return;
    }
    try {
      setReadingAvatar(true);
      const dataUrl = await createAvatarPreview(file);
      setField("avatar", dataUrl);
    } catch (readError) {
      setError(readError.message);
    } finally {
      setReadingAvatar(false);
    }
  }

  function downloadProfile() {
    const exportData = {
      profile: {
        name: session.name, username: session.username, bio: session.bio,
        email: session.email, emailVerified: session.emailVerified,
        role: session.role, styleProfile: session.styleProfile,
        publicProfile: session.publicProfile, weeklyStyleEmail: session.weeklyStyleEmail,
      },
      exportedAt: new Date().toISOString(),
      note: "Dữ liệu demo được phép hiển thị; không bao gồm mật khẩu hoặc token.",
    };
    const blob = new Blob([JSON.stringify(exportData, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "fashionai-profile-demo.json";
    anchor.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    setMessage("Đã tải bản sao thông tin hồ sơ demo.");
  }

  function openModal(type) {
    setModal(type);
    setModalError("");
    setModalValues({ email: session.email, currentPassword: "", newPassword: "", confirmPassword: "" });
  }

  function submitModal(event) {
    event.preventDefault();
    setModalError("");
    if (modal === "email") {
      if (!emailPattern.test(modalValues.email.trim())) {
        setModalError("Email không đúng định dạng.");
        return;
      }
      updateProfile({ email: modalValues.email.trim(), emailVerified: false });
      setDraft((current) => ({ ...current, email: modalValues.email.trim() }));
      setMessage("Email demo đã đổi và được đánh dấu chưa xác minh. Không có thư nào được gửi.");
    } else if (modal === "password") {
      if (!modalValues.currentPassword || !modalValues.newPassword || !modalValues.confirmPassword) {
        setModalError("Vui lòng điền đủ các trường.");
        return;
      }
      if (modalValues.newPassword.length < 8) {
        setModalError("Mật khẩu mới cần tối thiểu 8 ký tự.");
        return;
      }
      if (modalValues.newPassword !== modalValues.confirmPassword) {
        setModalError("Mật khẩu xác nhận chưa trùng khớp.");
        return;
      }
      updateProfile({ lastPasswordChangedAt: new Date().toISOString().slice(0, 10) });
      setMessage("Đã cập nhật mốc thời gian đổi mật khẩu demo. Không có mật khẩu máy chủ nào được thay đổi.");
    } else if (modal === "devices") {
      setMessage("Đã mô phỏng yêu cầu đăng xuất các thiết bị khác. Không có phiên máy chủ nào bị thay đổi.");
    } else if (modal === "delete") {
      setMessage("Đã mô phỏng yêu cầu xóa tài khoản. Tài khoản demo vẫn còn nguyên.");
    }
    setModal("");
  }

  const setModalField = (name, value) => setModalValues((current) => ({ ...current, [name]: value }));
  const verified = Boolean(session.emailVerified);
  const activeDirty = activeTab === "style" ? fashionDirty : activeTab === "personal" ? dirty : dirty || fashionDirty;

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-7 sm:px-7 lg:px-10 lg:py-9">
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="mb-2 text-[10px] font-semibold uppercase tracking-[0.16em] text-primary">{activeTab === "style" ? "Thiết lập cá nhân" : "Không gian cá nhân"}</p>
          <h1 className="font-serif text-3xl font-bold text-ink">{activeTab === "style" ? "Hồ sơ thời trang của bạn" : "Tài khoản của tôi"}</h1>
          <p className="mt-1.5 text-xs text-muted">{activeTab === "style" ? "Gợi ý ít hơn bắt đầu từ những điều rất riêng của bạn." : "Quản lý thông tin hiển thị, quyền riêng tư và bảo mật."}</p>
        </div>
        <Button type="button" onClick={activeTab === "style" ? saveFashionProfile : saveProfile} icon={<Check size={15} aria-hidden="true" />} loading={saving} disabled={!activeDirty || readingAvatar}>{activeTab === "style" ? "Lưu hồ sơ" : "Lưu thay đổi"}</Button>
      </header>

      <nav role="tablist" className="mb-5 flex flex-wrap gap-x-6 border-b border-line" aria-label="Mục tài khoản">
        {tabs.map((tab) => (
          <button key={tab.id} type="button" role="tab" aria-selected={activeTab === tab.id} onClick={() => setActiveTab(tab.id)} className={`border-b-2 px-0.5 py-3 text-xs transition ${activeTab === tab.id ? "border-primary font-semibold text-primary" : "border-transparent text-muted hover:text-ink"}`}>
            {tab.label}
          </button>
        ))}
      </nav>

      {message && <div role="status" className="mb-4 flex items-start gap-2 rounded-md border border-success/20 bg-success-soft px-3 py-2.5 text-xs text-success"><CheckCircle2 size={15} className="mt-0.5 shrink-0" />{message}</div>}
      {error && <div role="alert" className="mb-4 flex items-start gap-2 rounded-md border border-danger/20 bg-danger/5 px-3 py-2.5 text-xs text-danger"><AlertCircle size={15} className="mt-0.5 shrink-0" />{error}</div>}

      {activeTab === "personal" && (
        <form id="profile-form" onSubmit={saveProfile} className="grid items-start gap-5 lg:grid-cols-[1.65fr_0.95fr]">
          <Card className="p-4 sm:p-5">
            <div className="flex flex-wrap items-center gap-4 border-b border-line pb-5">
              {draft.avatar ? <img src={draft.avatar} alt={`Ảnh đại diện ${draft.name}`} className="size-14 rounded-full border border-line object-cover" /> : <span className="grid size-14 place-items-center rounded-full bg-primary-soft font-serif text-xl text-primary">{draft.name.charAt(0).toLocaleUpperCase("vi") || <UserRound size={22} />}</span>}
              <div className="min-w-0 flex-1">
                <h2 className="truncate text-sm font-semibold text-ink">{draft.name}</h2>
                <p className="mt-1 text-xs text-muted">Ảnh đại diện hiển thị trên hồ sơ và bài đăng của bạn.</p>
                <div className="mt-2 flex flex-wrap items-center gap-2">
                  <input ref={fileRef} type="file" accept="image/jpeg,image/png" onChange={selectAvatar} className="sr-only" aria-label="Chọn ảnh đại diện JPG hoặc PNG" />
                  <Button type="button" variant="outline" size="sm" icon={<ImagePlus size={14} />} loading={readingAvatar} disabled={saving} onClick={() => fileRef.current?.click()}>Thay ảnh đại diện</Button>
                  <span className="text-[10px] text-muted">JPG, PNG · Tối đa 5 MB</span>
                </div>
              </div>
            </div>

            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <Input label="Tên hiển thị" value={draft.name} onChange={(event) => setField("name", event.target.value)} maxLength={80} autoComplete="name" />
              <Input label="Tên người dùng" value={draft.username} onChange={(event) => setField("username", event.target.value)} maxLength={24} autoComplete="username" />
            </div>
            <div className="mt-4">
              <label htmlFor="profile-bio" className="mb-2 block text-xs font-semibold text-ink">Bio</label>
              <textarea id="profile-bio" value={draft.bio} onChange={(event) => setField("bio", event.target.value)} maxLength={1500} rows={4} className="w-full resize-y rounded-md border border-line bg-white px-3 py-2.5 text-sm leading-5 text-ink outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft" />
              <p className="mt-1 text-[10px] text-muted">{draft.bio.length} / 1.500 ký tự</p>
            </div>
            <div className="mt-4 border-b border-line pb-5">
              <Input label="Email" type="email" value={draft.email} onChange={(event) => setField("email", event.target.value)} autoComplete="email" />
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <Badge variant={verified ? "success" : "neutral"}><Mail size={12} />{verified ? "Email đã xác minh · mẫu" : "Email chưa xác minh"}</Badge>
                <Button type="button" variant="outline" size="sm" onClick={() => openModal("email")}>Thay đổi email</Button>
              </div>
              {verified && <p className="mt-2 text-[10px] text-muted">Trạng thái xác minh chỉ là dữ liệu minh họa; không có thư xác nhận nào được gửi.</p>}
            </div>
            <div className="space-y-3 pt-4">
              <label className="flex items-start gap-2 text-xs text-ink"><input type="checkbox" checked={draft.publicProfile} onChange={(event) => setField("publicProfile", event.target.checked)} className="mt-0.5 size-3.5 accent-primary" />Cho phép người dùng tìm thấy hồ sơ công khai của tôi</label>
              <label className="flex items-start gap-2 text-xs text-ink"><input type="checkbox" checked={draft.weeklyStyleEmail} onChange={(event) => setField("weeklyStyleEmail", event.target.checked)} className="mt-0.5 size-3.5 accent-primary" />Nhận email gợi ý phong cách hằng tuần</label>
            </div>
            <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
              <p className="text-[11px] text-muted">{dirty ? "Bạn có thay đổi chưa lưu." : "Chưa có thay đổi chưa lưu."}</p>
              <Button type="submit" loading={saving} disabled={!dirty || readingAvatar}>Lưu thông tin</Button>
            </div>
          </Card>

          <aside className="space-y-4">
            <Card className="p-4 sm:p-5">
              <h2 className="text-sm font-semibold text-ink">Bảo mật tài khoản</h2>
              <p className="mt-3 text-xs text-muted">Lần thay đổi mật khẩu gần nhất: {formatDate(session.lastPasswordChangedAt)} <span className="text-[10px]">(minh họa)</span></p>
              <Button type="button" variant="outline" size="sm" icon={<LockKeyhole size={14} />} className="mt-3" onClick={() => openModal("password")}>Đổi mật khẩu</Button>
              <div className="my-4 border-t border-line" />
              <h3 className="text-xs font-semibold text-ink">Thiết bị & phiên đăng nhập</h3>
              <p className="mt-3 text-[11px] text-muted">Chrome · Windows · Hà Nội</p>
              <Badge variant="success" className="mt-2"><CheckCircle2 size={12} />Phiên hiện tại · minh họa</Badge>
              <div><Button type="button" variant="outline" size="sm" className="mt-3" icon={<LogOut size={14} />} onClick={() => openModal("devices")}>Đăng xuất các thiết bị khác</Button></div>
            </Card>
            <Card className="p-4 sm:p-5">
              <h2 className="text-sm font-semibold text-ink">Quyền riêng tư & dữ liệu</h2>
              <p className="mt-3 text-xs leading-5 text-muted">Bài viết đã lưu luôn riêng tư. Ảnh dùng cho AI không tự động xuất hiện trong cộng đồng.</p>
              <button type="button" onClick={downloadProfile} className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"><Download size={13} />Tải bản sao dữ liệu ↗</button>
              <div><button type="button" onClick={() => openModal("delete")} className="mt-3 inline-flex items-center gap-1 text-xs text-muted hover:text-danger"><Trash2 size={13} />Yêu cầu xóa tài khoản</button></div>
            </Card>
          </aside>
        </form>
      )}

      {activeTab === "style" && (
        <div className="grid items-start gap-5 lg:grid-cols-[1.65fr_0.95fr]">
          <Card className="p-4 sm:p-5">
            <h2 className="mb-4 text-sm font-semibold text-ink">Thông số & sở thích</h2>

            <div className="grid gap-4 border-b border-line pb-4 sm:grid-cols-2">
              <Input
                label="Chiều cao (cm)"
                type="number"
                inputMode="numeric"
                min="80"
                max="250"
                value={fashionDraft.height}
                onChange={(event) => setFashionField("height", event.target.value === "" ? "" : Number(event.target.value))}
                error={fashionDraft.height !== "" && (fashionDraft.height < 80 || fashionDraft.height > 250) ? "Nhập chiều cao từ 80–250 cm." : undefined}
              />
              <Input
                label="Cân nặng (kg)"
                type="number"
                inputMode="numeric"
                min="20"
                max="350"
                value={fashionDraft.weight}
                onChange={(event) => setFashionField("weight", event.target.value === "" ? "" : Number(event.target.value))}
                error={fashionDraft.weight !== "" && (fashionDraft.weight < 20 || fashionDraft.weight > 350) ? "Nhập cân nặng từ 20–350 kg." : undefined}
              />
              <p className="-mt-2 text-[10px] text-muted sm:col-span-2">
                Mẫu gợi ý: {fashionDraft.height && fashionDraft.height >= 80 && fashionDraft.height <= 250 ? formatHeight(fashionDraft.height) : "—"}
                <span className="mt-1 block">Thông số hỗ trợ gợi ý tỷ lệ trang phục, không thay thế bảng size của nhà bán hàng.</span>
              </p>
            </div>

            <section className="border-b border-line py-4" aria-labelledby="fashion-styles-heading">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h3 id="fashion-styles-heading" className="text-xs font-semibold text-ink">Phong cách thẩm mỹ ưa thích</h3>
                <span className="text-[10px] text-muted">Đã chọn {fashionDraft.styles.length}/3</span>
              </div>
              <div className="flex flex-wrap gap-2">
                {fashionStyles.map((style) => {
                  const selected = fashionDraft.styles.includes(style);
                  return (
                    <button
                      key={style}
                      type="button"
                      aria-pressed={selected}
                      onClick={() => toggleFashionStyle(style)}
                      className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-[11px] transition focus-visible:outline-2 focus-visible:outline-primary ${selected ? "border-primary/20 bg-primary-soft text-primary" : "border-line bg-neutral-soft text-neutral hover:border-primary/50 hover:text-primary"}`}
                    >
                      <span aria-hidden="true">{selected ? "✓" : "○"}</span>{style}
                    </button>
                  );
                })}
              </div>
              <p className="mt-2.5 text-[10px] text-muted">Chọn tối đa 3 phong cách để gợi ý tập trung.</p>
            </section>

            <section className="border-b border-line py-4" aria-labelledby="fashion-budget-heading">
              <h3 id="fashion-budget-heading" className="mb-3 text-xs font-semibold text-ink">Ngân sách cho một outfit</h3>
              <div className="grid gap-4 sm:grid-cols-2">
                {[["budgetMin", "Từ (VND)"], ["budgetMax", "Đến (VND)"]].map(([field, label]) => (
                  <Input
                    key={field}
                    label={label}
                    inputMode="numeric"
                    value={fashionDraft[field] === "" ? "" : new Intl.NumberFormat("vi-VN").format(Number(fashionDraft[field]))}
                    onChange={(event) => {
                      const digits = event.target.value.replace(/\D/g, "");
                      setFashionField(field, digits === "" ? "" : Number(digits));
                    }}
                    error={fashionDraft[field] !== "" && Number(fashionDraft[field]) < 0 ? "Ngân sách không thể âm." : undefined}
                  />
                ))}
              </div>
              <p className="mt-2.5 text-[10px] text-muted">Tổng giá tham khảo của sản phẩm, chưa gồm phí vận chuyển.</p>
            </section>

            <fieldset className="pt-4">
              <legend className="mb-3 text-xs font-semibold text-ink">Dịp sử dụng thường xuyên</legend>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {fashionOccasions.map((occasion) => (
                  <label key={occasion} className="flex cursor-pointer items-center gap-2 text-[11px] text-ink">
                    <input type="checkbox" checked={fashionDraft.occasions.includes(occasion)} onChange={() => toggleOccasion(occasion)} className="size-3.5 accent-primary" />
                    {occasion}
                  </label>
                ))}
              </div>
            </fieldset>

            <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
              <p className="text-[10px] text-muted">{fashionDraft.updatedAt ? `Cập nhật gần nhất: ${formatDate(fashionDraft.updatedAt)}` : "Chưa có dữ liệu đã lưu."}</p>
              <div className="flex items-center gap-3">
                <span className="text-[10px] text-muted">{fashionDirty ? "Bạn có thay đổi chưa lưu." : "Chưa có thay đổi chưa lưu."}</span>
                <Button type="button" onClick={saveFashionProfile} loading={saving} disabled={!fashionDirty}>Lưu hồ sơ thời trang</Button>
              </div>
            </div>
          </Card>

          <aside className="space-y-4">
            <Card className="overflow-hidden p-2.5">
              <img
                src={session.avatar || fashionHero}
                alt={`Phong cách của ${draft.name || session.name}`}
                className="aspect-[4/5] w-full rounded-md bg-neutral-soft object-cover object-center"
              />
              <div className="px-2 pb-2 pt-3">
                <h2 className="text-sm font-semibold text-ink">Gu của {draft.name || session.name}</h2>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {fashionDraft.height && fashionDraft.weight && <Badge variant="neutral">{formatHeight(fashionDraft.height)} / {fashionDraft.weight}kg</Badge>}
                  {fashionDraft.styles.length ? fashionDraft.styles.map((style) => <Badge key={style} variant="primary">{style}</Badge>) : <span className="text-[11px] text-muted">Chưa chọn phong cách</span>}
                </div>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {fashionDraft.occasions.length ? fashionDraft.occasions.map((occasion) => <Badge key={occasion} variant="neutral">{occasion}</Badge>) : <span className="text-[10px] text-muted">Chưa chọn dịp sử dụng</span>}
                  {fashionDraft.budgetMin !== "" && fashionDraft.budgetMax !== "" && <Badge variant="neutral">{formatPrice(Number(fashionDraft.budgetMin)).replace(" ₫", "")}–{formatPrice(Number(fashionDraft.budgetMax))}</Badge>}
                </div>
                <p className="mt-3 text-[10px] leading-4 text-muted">{draft.bio || "Sở thích và thông số của bạn là điểm xuất phát cho các gợi ý phối đồ."}</p>
              </div>
            </Card>
            <Card className="p-4">
              <h2 className="text-xs font-semibold text-ink">Thông tin bạn kiểm soát</h2>
              <p className="mt-2 text-[10px] leading-4 text-muted">Chỉ dùng hồ sơ cá nhân hóa đề xuất. Bạn có thể cập nhật hoặc xóa thông số bất cứ lúc nào.</p>
              <Link to="/ai-stylist" className="mt-3 inline-flex items-center gap-1 text-[10px] font-medium text-primary hover:underline">Đến AI Stylist →</Link>
            </Card>
          </aside>
        </div>
      )}

      {activeTab === "privacy" && (
        <Card className="max-w-3xl space-y-4 p-5">
          <h2 className="text-sm font-semibold text-ink">Thông báo & bảo mật</h2>
          <p className="text-xs leading-5 text-muted">Các tùy chọn dưới đây áp dụng cho hồ sơ demo hiện tại. Không có email hoặc yêu cầu bảo mật nào được gửi tới máy chủ.</p>
          <label className="flex items-start gap-2 text-xs text-ink"><input type="checkbox" checked={draft.weeklyStyleEmail} onChange={(event) => setField("weeklyStyleEmail", event.target.checked)} className="mt-0.5 size-3.5 accent-primary" />Nhận email gợi ý phong cách hằng tuần</label>
          <p className="flex items-center gap-2 text-xs text-muted"><ShieldCheck size={15} />Tùy chọn hồ sơ công khai: {draft.publicProfile ? "Đang bật" : "Đang tắt"}</p>
          <p className="flex items-center gap-2 text-xs text-muted"><Clock3 size={15} />Phiên hiện tại · Chrome · Windows · minh họa</p>
          <Button type="button" onClick={saveProfile} loading={saving} disabled={!dirty || readingAvatar}>Lưu tùy chọn</Button>
        </Card>
      )}

      {modal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-ink/40 p-4" onMouseDown={(event) => { if (event.target === event.currentTarget) setModal(""); }}>
          <section role="dialog" aria-modal="true" aria-labelledby="profile-modal-title" className="my-auto w-full max-w-md rounded-lg bg-white p-5 shadow-xl">
            <h2 id="profile-modal-title" className="font-serif text-lg font-bold text-ink">{modal === "email" ? "Thay đổi email" : modal === "password" ? "Đổi mật khẩu" : modal === "devices" ? "Đăng xuất các thiết bị khác?" : "Yêu cầu xóa tài khoản?"}</h2>
            <form onSubmit={submitModal} className="mt-4 space-y-3">
              {modal === "email" && <><p className="text-xs leading-5 text-muted">Đây là thay đổi demo. Email mới sẽ được đánh dấu chưa xác minh; không có email xác nhận được gửi.</p><Input label="Email mới" type="email" value={modalValues.email} onChange={(event) => setModalField("email", event.target.value)} error={modalError} autoComplete="email" /></>}
              {modal === "password" && <><p className="text-xs leading-5 text-muted">Biểu mẫu chỉ kiểm tra dữ liệu và cập nhật mốc thay đổi demo. Mật khẩu máy chủ không thay đổi.</p><Input label="Mật khẩu hiện tại" type="password" value={modalValues.currentPassword} onChange={(event) => setModalField("currentPassword", event.target.value)} autoComplete="current-password" /><Input label="Mật khẩu mới" type="password" value={modalValues.newPassword} onChange={(event) => setModalField("newPassword", event.target.value)} autoComplete="new-password" /><Input label="Xác nhận mật khẩu mới" type="password" value={modalValues.confirmPassword} onChange={(event) => setModalField("confirmPassword", event.target.value)} autoComplete="new-password" />{modalError && <p role="alert" className="text-xs text-danger">{modalError}</p>}</>}
              {modal === "devices" && <p className="text-xs leading-5 text-muted">Thao tác sẽ chỉ hiển thị trạng thái mô phỏng. Phiên máy chủ và các thiết bị thật không bị tác động.</p>}
              {modal === "delete" && <p className="text-xs leading-5 text-muted">Đây chỉ là xác nhận demo. Tài khoản và dữ liệu của bạn sẽ không bị xóa.</p>}
              <div className="flex justify-end gap-2 pt-2"><Button type="button" variant="outline" onClick={() => setModal("")}>Hủy</Button><Button type="submit" variant={modal === "delete" ? "ghost" : "primary"}>{modal === "email" ? "Cập nhật email demo" : modal === "password" ? "Lưu trạng thái demo" : modal === "devices" ? "Xác nhận mô phỏng" : "Mô phỏng yêu cầu"}</Button></div>
            </form>
          </section>
        </div>
      )}

      <div className="sr-only" aria-live="polite">{message || error}</div>
      <div className="mt-5 text-right text-[11px] text-muted"><Link to="/" className="hover:text-primary">Quay lại FashionAI</Link> · <button type="button" onClick={() => { logout(); navigate("/login", { replace: true }); }} className="hover:text-primary">Đăng xuất</button></div>
    </div>
  );
}
