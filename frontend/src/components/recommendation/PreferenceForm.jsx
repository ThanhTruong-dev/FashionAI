import { useState } from "react";
import formatPrice from "../../utils/formatPrice";
import Badge from "../common/Badge";
import Select from "../common/Select";
import Input from "../common/Input";
import { Link } from "react-router-dom";
import formatHeight from "../../utils/formatHeight";
import { formatStyleLabel } from "../../utils/fashionLabels";

export default function PreferenceForm({
  profile,
  values,
  styleOptions,
  occasionOptions,
  onChange,
  errors,
  disabled,
}) {
  const [focusedField, setFocusedField] = useState(null);

  const budgetValue = (key, value) => {
    if (value === "" || value === null || value === undefined) return "";
    if (focusedField === key) return String(value);
    return formatPrice(value).replace(" ₫", "");
  };

  const updateBudget = (key, raw) => {
    const digits = raw.replace(/\D/g, "");
    onChange(key, digits === "" ? "" : Number(digits));
  };
  return (
    <>
      <h2 className="mb-4 text-base font-semibold">02. Cá nhân hóa đề xuất</h2>
      {profile ? (
        profile.hasProfile !== false ? (
          <>
            <Badge variant="success">✓ Đã dùng hồ sơ thời trang</Badge>
            <div className="mt-3 flex flex-wrap gap-2">
              {profile.height && profile.weight ? (
                <Badge>{formatHeight(profile.height)} / {profile.weight}kg</Badge>
              ) : (
                <Badge>Chưa có chiều cao/cân nặng trong hồ sơ</Badge>
              )}
              {profile.style && <Badge variant="primary">{formatStyleLabel(profile.style)}</Badge>}
            </div>
          </>
        ) : (
          <Badge>Chưa thiết lập hồ sơ · Đang dùng gợi ý mặc định</Badge>
        )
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
          label="Phong cách"
          options={[{ value: "", label: "Theo hồ sơ hoặc mặc định" }, ...styleOptions]}
          value={values.style}
          onChange={(event) => onChange("style", event.target.value)}
          disabled={disabled}
        />
        <Select
          label="Dịp sử dụng"
          options={[{ value: "", label: "Theo hồ sơ hoặc mặc định" }, ...occasionOptions]}
          value={values.occasion}
          onChange={(event) => onChange("occasion", event.target.value)}
          disabled={disabled}
        />
        <div className="grid grid-cols-2 gap-3">
          <Input
            label="Ngân sách từ (VNĐ)"
            inputMode="numeric"
            value={budgetValue("budgetMin", values.budgetMin)}
            onFocus={() => setFocusedField("budgetMin")}
            onBlur={() => setFocusedField((current) => (current === "budgetMin" ? null : current))}
            onChange={(event) => updateBudget("budgetMin", event.target.value)}
            error={errors.budgetMin}
            disabled={disabled}
            maxLength={15}
          />
          <Input
            label="Đến (VNĐ)"
            inputMode="numeric"
            value={budgetValue("budgetMax", values.budgetMax)}
            onFocus={() => setFocusedField("budgetMax")}
            onBlur={() => setFocusedField((current) => (current === "budgetMax" ? null : current))}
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
