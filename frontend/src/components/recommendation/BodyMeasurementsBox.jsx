import { Ruler, Info, X } from "lucide-react";
import Card from "../common/Card";
import Badge from "../common/Badge";
import Input from "../common/Input";
import Button from "../common/Button";

export default function BodyMeasurementsBox({
  bust,
  waist,
  hip,
  onChangeBust,
  onChangeWaist,
  onChangeHip,
  onClear,
  error,
  disabled,
}) {
  const hasAny = Boolean(bust || waist || hip);
  const hasAll = Boolean(bust && waist && hip);
  const isPartial = hasAny && !hasAll;

  return (
    <Card className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Ruler size={18} className="text-primary shrink-0" aria-hidden="true" />
          <h2 className="text-base font-semibold">Số đo 3 vòng cơ thể (cm)</h2>
        </div>
        <div className="flex items-center gap-2">
          {hasAll ? (
            <Badge variant="primary" className="bg-blue-50 text-blue-700 border-blue-200">
              Có số đo người dùng cung cấp
            </Badge>
          ) : (
            <Badge>Tùy chọn</Badge>
          )}
        </div>
      </div>

      <p className="text-xs leading-relaxed text-muted">
        Nhập số đo ngực - eo - hông (cm) giúp AI có thêm căn cứ nhân trắc học khi phân loại dáng người,
        hỗ trợ giảm bớt sai lệch khi ảnh chụp bị che khuất bởi trang phục rộng hoặc góc chụp.
      </p>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div>
          <Input
            label="Vòng 1 - Ngực (cm)"
            type="number"
            min={40}
            max={180}
            step="0.5"
            placeholder="Ví dụ: 86"
            value={bust}
            onChange={(e) => onChangeBust(e.target.value)}
            disabled={disabled}
          />
          <p className="mt-1 text-[11px] text-muted">Đo quanh đỉnh ngực</p>
        </div>
        <div>
          <Input
            label="Vòng 2 - Eo (cm)"
            type="number"
            min={40}
            max={180}
            step="0.5"
            placeholder="Ví dụ: 64"
            value={waist}
            onChange={(e) => onChangeWaist(e.target.value)}
            disabled={disabled}
          />
          <p className="mt-1 text-[11px] text-muted">Đo điểm thắt nhỏ nhất</p>
        </div>
        <div>
          <Input
            label="Vòng 3 - Hông (cm)"
            type="number"
            min={40}
            max={180}
            step="0.5"
            placeholder="Ví dụ: 92"
            value={hip}
            onChange={(e) => onChangeHip(e.target.value)}
            disabled={disabled}
          />
          <p className="mt-1 text-[11px] text-muted">Đo vị trí nở nhất của mông</p>
        </div>
      </div>

      {isPartial && (
        <div className="flex items-center gap-2 rounded-md bg-amber-50 p-2.5 text-xs text-amber-800 border border-amber-200">
          <Info size={14} className="shrink-0" />
          <span>Vui lòng nhập đủ cả 3 vòng (Ngực, Eo, Hông) để AI phân tích theo số đo, hoặc xóa trống để chỉ dùng ảnh/hồ sơ.</span>
        </div>
      )}

      {error && (
        <div className="flex items-center gap-2 rounded-md bg-red-50 p-2.5 text-xs text-danger border border-red-200">
          <Info size={14} className="shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {hasAny && (
        <div className="flex items-center justify-between pt-1">
          <span className="text-[11px] text-muted">
            * Dữ liệu số đo chỉ dùng để tính toán dáng người cho phiên hiện tại, không lưu vào cơ sở dữ liệu.
          </span>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={onClear}
            disabled={disabled}
            icon={<X size={13} />}
          >
            Xóa số đo
          </Button>
        </div>
      )}
    </Card>
  );
}
