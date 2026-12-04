import { Download, LockKeyhole, LogOut, Trash2 } from "lucide-react";
import Badge from "../common/Badge";
import Button from "../common/Button";
import Card from "../common/Card";
import Input from "../common/Input";
import { isRealApi } from "../../config/features";
import formatHeight from "../../utils/formatHeight";
import formatPrice from "../../utils/formatPrice";
import { formatOccasionLabel, formatStyleLabel } from "../../utils/fashionLabels";
import fashionHero from "../../assets/images/hero.webp";

function profileChoices(options, selected, formatLabel) {
  const active = options.map((option) => typeof option === "string"
    ? { value: option, label: formatLabel(option) }
    : option);
  const keys = new Set(active.map(({ value }) => value.toLowerCase()));
  return [...active, ...selected.filter((value) => !keys.has(value.toLowerCase()))
    .map((value) => ({ value, label: `${formatLabel(value)} (đã lưu)` }))];
}

export function ProfileStyleTab({
  draft,
  fashionDraft,
  fashionStyles,
  fashionOccasions,
  masterDataError,
  focusedBudgetField,
  setFocusedBudgetField,
  setFashionField,
  toggleFashionStyle,
  toggleOccasion,
  saveFashionProfile,
  saving,
  fashionDirty,
  formatDate,
}) {
  return (
    <div className="mt-6 grid items-start gap-5 lg:grid-cols-[1.65fr_0.95fr]">
      <Card className="p-4 sm:p-5">
        <h2 className="mb-4 text-sm font-semibold text-ink">Thông số & sở thích cá nhân</h2>
        {masterDataError && <p role="alert" className="mb-3 text-xs text-danger">{masterDataError}</p>}

        <div className="grid gap-4 border-b border-line pb-4 sm:grid-cols-2">
          <Input
            label="Chiều cao (cm)"
            type="number"
            inputMode="numeric"
            min="80"
            max="250"
            value={fashionDraft.height}
            onChange={(event) =>
              setFashionField("height", event.target.value === "" ? "" : Number(event.target.value))
            }
            error={
              fashionDraft.height !== "" && (fashionDraft.height < 80 || fashionDraft.height > 250)
                ? "Nhập chiều cao từ 80–250 cm."
                : undefined
            }
          />
          <Input
            label="Cân nặng (kg)"
            type="number"
            inputMode="numeric"
            min="20"
            max="350"
            value={fashionDraft.weight}
            onChange={(event) =>
              setFashionField("weight", event.target.value === "" ? "" : Number(event.target.value))
            }
            error={
              fashionDraft.weight !== "" && (fashionDraft.weight < 20 || fashionDraft.weight > 350)
                ? "Nhập cân nặng từ 20–350 kg."
                : undefined
            }
          />
          <p className="-mt-2 text-[10px] text-muted sm:col-span-2">
            Mẫu gợi ý:{" "}
            {fashionDraft.height && fashionDraft.height >= 80 && fashionDraft.height <= 250
              ? formatHeight(fashionDraft.height)
              : "—"}
            <span className="mt-1 block">
              Thông số hỗ trợ AI Stylist gợi ý tỷ lệ trang phục tôn dáng.
            </span>
          </p>
        </div>

        <section className="border-b border-line py-4" aria-labelledby="fashion-styles-heading">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h3 id="fashion-styles-heading" className="text-xs font-semibold text-ink">
              Phong cách thẩm mỹ ưa thích
            </h3>
            <span className="text-[10px] text-muted">Đã chọn {fashionDraft.styles.length}/3</span>
          </div>
          <div className="flex flex-wrap gap-2">
            {profileChoices(fashionStyles, fashionDraft.styles, formatStyleLabel).map(({ value: style, label }) => {
              const saved = fashionDraft.styles.find((value) => value.toLowerCase() === style.toLowerCase());
              const selected = Boolean(saved);
              return (
                <button
                  key={style}
                  type="button"
                  aria-pressed={selected}
                  onClick={() => toggleFashionStyle(saved ?? style)}
                  className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-[11px] transition focus-visible:outline-2 focus-visible:outline-primary ${
                    selected
                      ? "border-primary/20 bg-primary-soft text-primary font-semibold"
                      : "border-line bg-neutral-soft text-neutral hover:border-primary/50 hover:text-primary"
                  }`}
                >
                  <span aria-hidden="true">{selected ? "✓" : "○"}</span>
                  {label}
                </button>
              );
            })}
          </div>
          <p className="mt-2.5 text-[10px] text-muted">Chọn tối đa 3 phong cách để AI tập trung gợi ý.</p>
        </section>

        <section className="border-b border-line py-4" aria-labelledby="fashion-budget-heading">
          <h3 id="fashion-budget-heading" className="mb-3 text-xs font-semibold text-ink">
            Ngân sách cho một outfit
          </h3>
          <div className="grid gap-4 sm:grid-cols-2">
            {[["budgetMin", "Từ (VNĐ)"], ["budgetMax", "Đến (VNĐ)"]].map(([field, label]) => (
              <Input
                key={field}
                label={label}
                inputMode="numeric"
                value={
                  fashionDraft[field] === "" || fashionDraft[field] === null || fashionDraft[field] === undefined
                    ? ""
                    : focusedBudgetField === field
                      ? String(fashionDraft[field])
                      : formatPrice(Number(fashionDraft[field])).replace(" ₫", "")
                }
                onFocus={() => setFocusedBudgetField(field)}
                onBlur={() => setFocusedBudgetField((current) => (current === field ? null : current))}
                onChange={(event) => {
                  const digits = event.target.value.replace(/\D/g, "");
                  setFashionField(field, digits === "" ? "" : Number(digits));
                }}
                error={
                  fashionDraft[field] !== "" && Number(fashionDraft[field]) < 0
                    ? "Ngân sách không thể âm."
                    : undefined
                }
              />
            ))}
          </div>
        </section>

        <fieldset className="pt-4">
          <legend className="mb-3 text-xs font-semibold text-ink">Dịp sử dụng thường xuyên</legend>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {profileChoices(fashionOccasions, fashionDraft.occasions, formatOccasionLabel).map(({ value: occasion, label }) => {
              const saved = fashionDraft.occasions.find((value) => value.toLowerCase() === occasion.toLowerCase());
              return (
              <label key={occasion} className="flex cursor-pointer items-center gap-2 text-[11px] text-ink">
                <input
                  type="checkbox"
                  checked={Boolean(saved)}
                  onChange={() => toggleOccasion(saved ?? occasion)}
                  className="size-3.5 accent-primary"
                />
                {label}
              </label>
              );
            })}
          </div>
        </fieldset>

        <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
          <p className="text-[10px] text-muted">
            {fashionDraft.updatedAt
              ? `Cập nhật gần nhất: ${formatDate(fashionDraft.updatedAt)}`
              : "Chưa có dữ liệu đã lưu."}
          </p>
          <div className="flex items-center gap-3">
            <Button type="button" onClick={saveFashionProfile} loading={saving} disabled={!fashionDirty}>
              Lưu hồ sơ thời trang
            </Button>
          </div>
        </div>
      </Card>

      <aside className="space-y-4">
        <Card className="overflow-hidden p-2.5">
          <img
            src={draft.avatar || fashionHero}
            alt={`Phong cách của ${draft.name}`}
            className="aspect-[4/5] w-full rounded-md bg-neutral-soft object-cover object-center"
            onError={(e) => { e.currentTarget.src = fashionHero; }}
          />
          <div className="px-2 pb-2 pt-3">
            <h3 className="text-sm font-semibold text-ink">Gu của {draft.name}</h3>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {fashionDraft.height && fashionDraft.weight && (
                <Badge variant="neutral">
                  {formatHeight(fashionDraft.height)} / {fashionDraft.weight}kg
                </Badge>
              )}
              {fashionDraft.styles.length ? (
                fashionDraft.styles.map((style) => (
                  <Badge key={style} variant="primary">
                    {style}
                  </Badge>
                ))
              ) : (
                <span className="text-[11px] text-muted">Chưa chọn phong cách</span>
              )}
            </div>
          </div>
        </Card>
      </aside>
    </div>
  );
}

export function ProfilePersonalTab({
  draft,
  setField,
  saveProfile,
  saving,
  dirty,
  readingAvatar,
}) {
  return (
    <form id="profile-form" onSubmit={saveProfile} className="mt-6 max-w-2xl space-y-5">
      <Card className="p-5 sm:p-6 space-y-4">
        <h2 className="text-sm font-semibold text-ink border-b border-line pb-3">
          Thông tin hiển thị
        </h2>

        <div className="grid gap-4 sm:grid-cols-2">
          <Input
            label="Tên hiển thị"
            value={draft.name}
            onChange={(event) => setField("name", event.target.value)}
            maxLength={80}
            autoComplete="name"
          />
          <Input
            label="Tên người dùng"
            value={draft.username}
            onChange={(event) => setField("username", event.target.value)}
            maxLength={24}
            autoComplete="username"
          />
        </div>

        <div>
          <label htmlFor="profile-bio" className="mb-2 block text-xs font-semibold text-ink">
            Tiểu sử (Bio)
          </label>
          <textarea
            id="profile-bio"
            value={draft.bio}
            onChange={(event) => setField("bio", event.target.value)}
            maxLength={1500}
            rows={3}
            placeholder="Giới thiệu bản thân, phong cách thời trang bạn theo đuổi..."
            className="w-full resize-y rounded-md border border-line bg-white px-3 py-2.5 text-xs leading-5 text-ink outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft"
          />
          <p className="mt-1 text-[10px] text-muted">{draft.bio.length} / 1.500 ký tự</p>
        </div>

        <div className="border-t border-line pt-4">
          <label className="flex items-start gap-2 text-xs text-ink cursor-pointer">
            <input
              type="checkbox"
              checked={draft.publicProfile}
              onChange={(event) => setField("publicProfile", event.target.checked)}
              className="mt-0.5 size-3.5 accent-primary"
            />
            Cho phép người dùng khác tìm thấy hồ sơ của tôi trên trang Cộng đồng
          </label>
        </div>

        <div className="flex justify-end gap-3 pt-3">
          <Button type="submit" loading={saving} disabled={!dirty || readingAvatar}>
            Lưu hồ sơ
          </Button>
        </div>
      </Card>
    </form>
  );
}

export function ProfilePrivacyTab({
  draft,
  verified,
  security,
  session,
  sessions,
  openModal,
  downloadProfile,
  formatDate,
}) {
  return (
    <div className="mt-6 max-w-2xl space-y-5">
      <Card className="p-5 sm:p-6 space-y-4">
        <h2 className="text-sm font-semibold text-ink border-b border-line pb-3">
          Tài khoản & Đăng nhập
        </h2>

        <div>
          <label className="block text-xs font-semibold text-ink mb-1">Email tài khoản</label>
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line p-3">
            <div className="min-w-0">
              <p className="truncate text-xs font-medium text-ink">{draft.email}</p>
              <p className="text-[10px] text-muted">
                {verified ? "Đã xác minh" : "Chưa xác minh"}
              </p>
            </div>
            <Button type="button" variant="outline" size="sm" onClick={() => openModal("email")}>
              Thay đổi email
            </Button>
          </div>
        </div>

        <div>
          <label className="block text-xs font-semibold text-ink mb-1">Mật khẩu</label>
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line p-3">
            <div>
              <p className="text-xs font-medium text-ink">••••••••••••</p>
              <p className="text-[10px] text-muted">
                Lần đổi gần nhất: {formatDate(security?.lastPasswordChangedAt || session.lastPasswordChangedAt)}
              </p>
            </div>
            <Button type="button" variant="outline" size="sm" icon={<LockKeyhole size={13} />} onClick={() => openModal("password")}>
              Đổi mật khẩu
            </Button>
          </div>
        </div>

        <div className="border-t border-line pt-4">
          <h3 className="text-xs font-semibold text-ink mb-2">Phiên đăng nhập & Thiết bị</h3>
          <p className="text-xs text-muted mb-3">
            {isRealApi("ACCOUNT_API")
              ? `${security?.currentBrowser || "Trình duyệt hiện tại"} · ${security?.currentOperatingSystem || "Thiết bị"} · ${sessions.length} phiên hoạt động`
              : "Phiên hiện tại · Chrome · Windows"}
          </p>
          <Button type="button" variant="outline" size="sm" icon={<LogOut size={13} />} onClick={() => openModal("devices")}>
            Đăng xuất các thiết bị khác
          </Button>
        </div>

        <div className="border-t border-line pt-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-xs font-semibold text-ink">Bản sao dữ liệu cá nhân</h3>
            <p className="text-[11px] text-muted">Xuất toàn bộ thông tin hồ sơ và sở thích dưới dạng JSON.</p>
          </div>
          <Button type="button" variant="outline" size="sm" icon={<Download size={13} />} onClick={downloadProfile}>
            Tải dữ liệu
          </Button>
        </div>

        <div className="border-t border-line pt-4">
          <button
            type="button"
            onClick={() => openModal("delete")}
            className="inline-flex items-center gap-1.5 text-xs text-danger hover:underline font-medium"
          >
            <Trash2 size={13} /> Yêu cầu xóa tài khoản vĩnh viễn
          </button>
        </div>
      </Card>
    </div>
  );
}
