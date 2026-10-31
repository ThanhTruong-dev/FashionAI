import { useState } from "react";
import { Plus } from "lucide-react";
import AdminCard from "../../components/admin/AdminCard";
import AdminIcon from "../../components/admin/AdminIcon";
import Button from "../../components/common/Button";
import MasterDataEditor from "../../components/admin/MasterDataEditor";
import { masterGroups as initialMasterGroups } from "../../mocks/admin";

const groupUnits = { styles: "thẻ", occasions: "dịp", categories: "danh mục" };

export default function AdminMasterDataPage() {
  const [groups, setGroups] = useState(() => initialMasterGroups.map((group) => ({
    ...group,
    items: group.items.map((item, index) => ({ ...item, id: `${group.key}-${item.code}`, sortOrder: item.sortOrder ?? index + 1 })),
  })));
  const [editor, setEditor] = useState(() => ({ kind: "edit", groupKey: "styles", itemId: "styles-minimalist" }));
  const [notice, setNotice] = useState(null);

  const openNew = (groupKey = groups[0]?.key) => {
    setEditor({ kind: "new", groupKey });
    setNotice(null);
  };

  const openEdit = (groupKey, itemId) => {
    setEditor({ kind: "edit", groupKey, itemId });
    setNotice(null);
  };

  const currentGroup = groups.find((group) => group.key === editor?.groupKey);
  const currentItem = currentGroup?.items.find((item) => item.id === editor?.itemId);

  const saveEntry = (entry) => {
    const isNew = editor.kind === "new";
    setGroups((current) => {
      const withoutCurrent = current.map((group) => ({
        ...group,
        items: group.items.filter((item) => item.id !== entry.id),
      }));
      return withoutCurrent.map((group) => group.key === entry.groupKey
        ? { ...group, items: [...group.items, entry].sort((left, right) => left.sortOrder - right.sortOrder) }
        : group);
    });
    setEditor({ kind: "edit", groupKey: entry.groupKey, itemId: entry.id });
    setNotice({ type: "success", text: isNew ? "Đã thêm dữ liệu nền." : "Đã lưu thay đổi dữ liệu nền." });
  };

  const toggleActive = (item) => {
    const nextActive = !item.isActive;
    setGroups((current) => current.map((group) => ({
      ...group,
      items: group.items.map((entry) => entry.id === item.id ? { ...entry, isActive: nextActive } : entry),
    })));
    setNotice({ type: "success", text: nextActive ? `Đã kích hoạt “${item.name}”.` : `Đã ngừng sử dụng “${item.name}”. Dữ liệu liên kết được giữ nguyên.` });
  };

  const closeEditor = () => {
    setEditor(null);
    setNotice(null);
  };

  const cancelEditor = () => {
    if (editor.kind === "new") {
      setEditor(null);
      setNotice({ type: "neutral", text: "Đã hủy tạo dữ liệu mới; chưa có thay đổi nào được lưu." });
    } else {
      setNotice({ type: "neutral", text: "Các chỉnh sửa chưa lưu đã được hoàn tác." });
    }
  };

  return (
    <div>
      <header className="mb-4 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="mb-1.5 text-[9px] font-bold tracking-wide text-primary">QUẢN TRỊ / DỮ LIỆU NỀN</p>
          <h1 className="font-serif text-[27px] leading-tight font-bold max-[500px]:text-[23px]">Master Data</h1>
          <p className="mt-1.5 text-[10px] leading-4 text-muted">Quản lý từ vựng dùng chung cho hồ sơ, AI và danh mục sản phẩm.</p>
        </div>
        <Button size="sm" icon={<Plus size={14} aria-hidden="true" />} onClick={() => openNew()}>Thêm dữ liệu</Button>
      </header>

      <p className="mb-4 rounded-[8px] border border-line bg-white px-3 py-2.5 text-[10px] leading-4 text-muted">
        Phạm vi giả định: thẻ phong cách, dịp sử dụng và danh mục sản phẩm. Yêu cầu gốc dừng ở “Quản lý dữ liệu (Master Data)”; không mở rộng thêm các mô-đun quản trị khác.
      </p>

      {notice && <p role="status" className={`mb-4 rounded-md px-3 py-2 text-[10px] ${notice.type === "success" ? "bg-success-soft text-success" : "bg-neutral-soft text-neutral"}`}>{notice.text}</p>}

      <section aria-label="Các nhóm dữ liệu nền" className="mb-4 grid grid-cols-3 items-start gap-3 max-[1000px]:grid-cols-2 max-[650px]:grid-cols-1">
        {groups.map((group) => {
          const activeCount = group.items.filter((item) => item.isActive).length;
          return (
            <AdminCard key={group.key} title={group.name} action={<Button variant="outline" size="sm" icon={<Plus size={12} aria-hidden="true" />} className="px-2 py-1 text-[10px]" onClick={() => openNew(group.key)}>Thêm</Button>}>
              <div className="mb-3 flex items-center gap-2 text-[9px] text-muted"><AdminIcon name={group.icon} width="14" height="14" />{group.items.length} {groupUnits[group.key]} · {activeCount} đang hoạt động</div>
              {group.items.length ? (
                <div className="overflow-x-auto rounded-[6px] border border-line">
                  <table className="w-full min-w-[280px] border-collapse text-[9px]">
                    <thead className="bg-table text-left text-table-muted"><tr><th scope="col" className="px-2 py-2.5 font-medium">Tên hiển thị</th><th scope="col" className="px-2 py-2.5 font-medium">Mã</th><th scope="col" className="px-2 py-2.5 font-medium">Sửa</th></tr></thead>
                    <tbody>
                      {[...group.items].sort((left, right) => left.sortOrder - right.sortOrder).map((item) => (
                        <tr key={item.id} className={`border-t border-divider ${item.isActive ? "bg-white" : "bg-neutral-soft/50 text-muted"}`}>
                          <td className="px-2 py-2.5"><span className="block max-w-[130px] truncate">{item.name}</span>{!item.isActive && <span className="text-[8px] text-warning">Ngừng sử dụng</span>}</td>
                          <td className="px-2 py-2.5"><span className="block max-w-[100px] truncate">{item.code}</span></td>
                          <td className="whitespace-nowrap px-2 py-2.5"><button type="button" onClick={() => openEdit(group.key, item.id)} className="inline-flex items-center gap-1 text-ink hover:text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary">Sửa →</button></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : <p className="rounded-md border border-dashed border-line px-3 py-6 text-center text-[10px] text-muted">Chưa có dữ liệu trong nhóm này.</p>}
              {group.key === "occasions" && <p className="mt-3 text-[9px] leading-4 text-muted">Dùng trong hồ sơ và tiêu chí AI. Giữ tên hiển thị dễ hiểu bằng tiếng Việt.</p>}
            </AdminCard>
          );
        })}
      </section>

      {editor && (editor.kind === "new" || currentItem) && (
        <MasterDataEditor
          key={`${editor.kind}-${editor.groupKey}-${currentItem?.id || "new"}-${currentItem?.isActive ?? ""}`}
          groups={groups}
          groupKey={editor.groupKey}
          item={currentItem}
          isNew={editor.kind === "new"}
          onSave={saveEntry}
          onCancel={cancelEditor}
          onClose={closeEditor}
          onDeactivate={toggleActive}
        />
      )}
    </div>
  );
}
