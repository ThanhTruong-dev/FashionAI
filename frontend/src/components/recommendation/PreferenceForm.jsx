import formatPrice from "../../utils/formatPrice";
import Badge from "../common/Badge";
import Select from "../common/Select";
import Input from "../common/Input";
import { Link } from "react-router-dom";
import { occasions, styles } from "../../mocks/recommend";
import formatHeight from "../../utils/formatHeight";

export default function PreferenceForm({
  profile,
  values,
  onChange,
  errors,
  disabled,
}) {
  const budgetValue = (value) =>
    value === "" ? "" : formatPrice(value).replace(" ₫", "");
  const updateBudget = (key, value) =>
    onChange(key, value === "" ? "" : Number(value.replace(/\D/g, "")));
  return (
    <>
      <h2 className="mb-4 text-base font-semibold">02. Cá nhân hóa đề xuất</h2>
      {profile ? (
        <>
          <Badge variant="success">✓ Đã dùng hồ sơ thời trang</Badge>
          <div className="mt-3 flex flex-wrap gap-2">
            {profile.height && profile.weight ? (
              <Badge>{formatHeight(profile.height)} / {profile.weight}kg</Badge>
            ) : (
              <Badge>Chưa có chiều cao/cân nặng trong hồ sơ</Badge>
            )}
            {profile.style && <Badge variant="primary">{profile.style}</Badge>}
          </div>
        </>
      ) : (
        <p className="text-xs text-muted" role="status">
          Đang tải hồ sơ thời trang...
        </p>
      )}
      <Link
        className="mt-3 inline-block text-xs text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary"
        to="/profile"
      >
        Chỉnh sửa hồ sơ ↗
      </Link>
      <div className="mt-5 grid gap-4">
        <Select
          label="Dịp sử dụng"
          options={occasions}
          value={values.occasion}
          onChange={(event) => onChange("occasion", event.target.value)}
          disabled={disabled}
        />
        <Select
          label="Phong cách"
          options={styles}
          value={values.style}
          onChange={(event) => onChange("style", event.target.value)}
          disabled={disabled}
        />
        <div className="grid grid-cols-2 gap-3">
          <Input
            label="Ngân sách từ (VNĐ)"
            inputMode="numeric"
            value={budgetValue(values.budgetMin)}
            onChange={(event) => updateBudget("budgetMin", event.target.value)}
            error={errors.budgetMin}
            disabled={disabled}
            maxLength={15}
          />
          <Input
            label="Đến (VNĐ)"
            inputMode="numeric"
            value={budgetValue(values.budgetMax)}
            onChange={(event) => updateBudget("budgetMax", event.target.value)}
            error={errors.budgetMax}
            disabled={disabled}
            maxLength={15}
          />
        </div>
        <Select
          label="Số outfit đề xuất (Top-N)"
          options={[1, 2, 3, 4, 5].map((value) => ({
            value,
            label: `${value} outfit`,
          }))}
          value={values.topN}
          onChange={(event) => onChange("topN", Number(event.target.value))}
          disabled={disabled}
        />
        <p className="text-xs text-muted">Từ 1–5 outfit mỗi lần tạo.</p>
      </div>
    </>
  );
}
