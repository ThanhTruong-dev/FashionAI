import { useState } from "react";
import { X } from "lucide-react";
import AdminCard from "./AdminCard";
import Button from "../common/Button";
import Input from "../common/Input";
import Select from "../common/Select";

function toDraft(item, groupKey) {
  return {
    groupKey,
    name: item?.name || "",
    code: item?.code || "",
    description: item?.description || "",
    isActive: item?.isActive ?? true,
    sortOrder: item?.sortOrder ?? 1,
  };
}

export default function MasterDataEditor({ groups, groupKey, item, isNew, onSave, onCancel, onClose, onDeactivate }) {
  const [draft, setDraft] = useState(() => toDraft(item, groupKey));
  const [errors, setErrors] = useState({});
  const groupOptions = groups.map((group) => ({ value: group.key, label: group.name }));

  const update = (field, value) => {
    setDraft((current) => ({ ...current, [field]: value }));
    setErrors((current) => ({ ...current, [field]: "" }));
  };

  const submit = (event) => {
    event.preventDefault();
    const nextErrors = {};
    if (!draft.name.trim()) nextErrors.name = "Nhập tên hiển thị.";
    if (!draft.code.trim()) nextErrors.code = "Nhập mã định danh.";
    else if (!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(draft.code.trim())) nextErrors.code = "Mã chỉ gồm chữ thường, số và dấu gạch ngang.";
    if (!Number.isInteger(Number(draft.sortOrder)) || Number(draft.sortOrder) < 1) nextErrors.sortOrder = "Thứ tự phải là số nguyên từ 1 trở lên.";

    const selectedGroup = groups.find((group) => group.key === draft.groupKey);
    const duplicate = selectedGroup?.items.some((entry) => entry.code.toLowerCase() === draft.code.trim().toLowerCase() && entry.id !== item?.id);
    if (duplicate) nextErrors.code = "Mã này đã được sử dụng trong nhóm dữ liệu.";

    setErrors(nextErrors);
    if (Object.keys(nextErrors).length) return;
    onSave({
      ...draft,
      id: item?.id || `master-${crypto.randomUUID()}`,
      serverId: item?.serverId,
      name: draft.name.trim(),
      code: draft.code.trim(),
      description: draft.description.trim(),
      sortOrder: Number(draft.sortOrder),
    });
  };

  const cancel = () => {
    if (isNew) onCancel();
    else {
      setDraft(toDraft(item, groupKey));
      setErrors({});
      onCancel();
    }
  };

  return (
    <AdminCard
      title={isNew ? "Thêm dữ liệu nền" : `Chỉnh sửa ${item.name}`}
      action={<Button variant="outline" size="sm" icon={<X size={13} />} onClick={onClose}>Đóng</Button>}
    >
      <div className="mb-4 inline-flex rounded bg-primary-soft px-2 py-1 text-[9px] font-bold uppercase tracking-wide text-primary">THÊM / CHỈNH SỬA DỮ LIỆU</div>
      <form onSubmit={submit} noValidate>
        <div className="grid gap-3 md:grid-cols-3">
          <Select label="Nhóm dữ liệu" value={draft.groupKey} disabled={!isNew} onChange={(event) => update("groupKey", event.target.value)} options={groupOptions} />
          <Input label="Tên hiển thị" value={draft.name} onChange={(event) => update("name", event.target.value)} error={errors.name} placeholder="Ví dụ: Tối giản" />
          <div>
            <Input label="Mã định danh" value={draft.code} onChange={(event) => update("code", event.target.value)} error={errors.code} placeholder="minimalist" />
            <p className="mt-1 text-[9px] leading-4 text-muted">Mã duy nhất; không đổi khi đã được sử dụng.</p>
          </div>
          <div className="md:col-span-3">
            <label htmlFor="master-data-description" className="mb-2 block text-xs font-semibold text-ink">Mô tả</label>
            <textarea id="master-data-description" rows={3} value={draft.description} onChange={(event) => update("description", event.target.value)} className="w-full resize-y rounded-md border border-line bg-white px-3 py-2.5 text-sm text-ink outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft" placeholder="Mô tả ngắn về dữ liệu nền…" />
          </div>
          <label className="flex items-center gap-2 text-[10px] md:col-span-2">
            <input type="checkbox" checked={draft.isActive} onChange={(event) => update("isActive", event.target.checked)} className="accent-[#68182c]" />
            Đang hoạt động — xuất hiện trong bộ chọn
          </label>
          <Input label="Thứ tự hiển thị" type="number" min="1" step="1" value={draft.sortOrder} onChange={(event) => update("sortOrder", event.target.value)} error={errors.sortOrder} />
        </div>

        <p className="mt-3 border-t border-divider pt-3 text-[9px] leading-4 text-muted">Ngừng sử dụng chỉ ẩn lựa chọn mới; giữ nguyên dữ liệu đã gắn. Không xóa dữ liệu liên kết.</p>
        <div className="mt-3 flex flex-wrap gap-2">
          <Button type="submit" size="sm">Lưu thay đổi</Button>
          <Button type="button" variant="outline" size="sm" onClick={cancel}>Hủy</Button>
          {!isNew && item.isActive && <Button type="button" variant="outline" size="sm" className="border-danger text-danger hover:bg-danger/5" onClick={() => onDeactivate(item)}>Ngừng sử dụng</Button>}
          {!isNew && !item.isActive && <Button type="button" variant="outline" size="sm" onClick={() => onDeactivate(item)}>Kích hoạt lại</Button>}
        </div>
      </form>
    </AdminCard>
  );
}
