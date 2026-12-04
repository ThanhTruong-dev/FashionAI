import { useEffect, useState } from "react";
import { Plus } from "lucide-react";
import AdminCard from "../../components/admin/AdminCard";
import AdminIcon from "../../components/admin/AdminIcon";
import Button from "../../components/common/Button";
import Input from "../../components/common/Input";
import Select from "../../components/common/Select";
import MasterDataEditor from "../../components/admin/MasterDataEditor";
import { errorMessage } from "../../services/apiErrors";
import { createMasterData, getAllMasterData, updateMasterData, updateMasterDataStatus } from "../../services/masterDataService";

const groupUnits = { styles: "thẻ", categories: "danh mục", occasions: "dịp" };
const groupDefinitions = [
  { key: "styles", name: "Phong cách", icon: "sparkles", groupType: "StyleTag" },
  { key: "categories", name: "Danh mục sản phẩm", icon: "tag", groupType: "ProductCategory" },
  { key: "occasions", name: "Dịp sử dụng", icon: "calendar", groupType: "Occasion" },
];
const groupTypeByKey = Object.fromEntries(groupDefinitions.map((group) => [group.key, group.groupType]));
const keyByGroupType = Object.fromEntries(groupDefinitions.map((group) => [group.groupType, group.key]));
const mapItem = (item) => ({
  id: String(item.id), serverId: item.id, groupKey: keyByGroupType[item.groupType], name: item.displayName,
  code: item.code, description: item.description || "", isActive: item.isActive, sortOrder: item.displayOrder,
});

export default function AdminMasterDataPage() {
  const [groups, setGroups] = useState(() => groupDefinitions.map((group) => ({ ...group, items: [] })));
  const [editor, setEditor] = useState(null);
  const [notice, setNotice] = useState(null);
  const [loading, setLoading] = useState(true);
  const [groupFilter, setGroupFilter] = useState("");
  const [search, setSearch] = useState("");

  const loadMasterData = async () => {
    setLoading(true);
    try {
      const data = await getAllMasterData();
      const nextGroups = groupDefinitions.map((group) => ({ ...group, items: [] }));
      const rawItems = data?.items || (Array.isArray(data) ? data : []);
      rawItems.map(mapItem).forEach((item) => {
        const group = nextGroups.find((entry) => entry.key === item.groupKey);
        if (group) group.items.push(item);
      });
      setGroups(nextGroups);
    } catch (error) {
      setNotice({ type: "error", text: errorMessage(error) });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const timer = window.setTimeout(() => { loadMasterData(); }, 0);
    return () => window.clearTimeout(timer);
  }, []);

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
  const keyword = search.trim().toLocaleLowerCase("vi");

  const saveEntry = async (entry) => {
    const isNew = editor.kind === "new";
    const payload = { displayName: entry.name, code: entry.code, description: entry.description || null, displayOrder: entry.sortOrder, isActive: entry.isActive };
    try {
      const targetGroupKey = isNew ? entry.groupKey : (currentItem?.groupKey ?? entry.groupKey);
      const targetServerId = entry.serverId ?? currentItem?.serverId;
      const saved = isNew
        ? await createMasterData({ ...payload, groupType: groupTypeByKey[targetGroupKey] })
        : await updateMasterData(groupTypeByKey[targetGroupKey], targetServerId, payload);
      const mapped = mapItem(saved);
      setEditor({ kind: "edit", groupKey: mapped.groupKey, itemId: mapped.id });
      await loadMasterData();
      setNotice({ type: "success", text: isNew ? "Đã thêm dữ liệu nền." : "Đã lưu thay đổi dữ liệu nền." });
    } catch (error) {
      setNotice({ type: "error", text: errorMessage(error) });
    }
  };

  const toggleActive = async (item) => {
    const nextActive = !item.isActive;
    try {
      await updateMasterDataStatus(groupTypeByKey[item.groupKey], item.serverId, nextActive);
      await loadMasterData();
      setNotice({ type: "success", text: nextActive ? `Đã kích hoạt “${item.name}”.` : `Đã ngừng sử dụng “${item.name}”. Dữ liệu liên kết được giữ nguyên.` });
    } catch (error) {
      setNotice({ type: "error", text: errorMessage(error) });
    }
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
          <p className="mb-1.5 text-[9px] font-bold tracking-wide text-primary">QUẢN TRỊ / MASTER DATA</p>
          <h1 className="font-serif text-[27px] leading-tight font-bold max-[500px]:text-[23px]">Master Data</h1>
          <p className="mt-1.5 text-[10px] leading-4 text-muted">Quản lý từ vựng dùng chung cho hồ sơ, AI và danh mục sản phẩm.</p>
        </div>
        <Button size="sm" icon={<Plus size={14} aria-hidden="true" />} onClick={() => openNew()}>Thêm dữ liệu</Button>
      </header>

      {notice && <p role={notice.type === "error" ? "alert" : "status"} className={`mb-4 rounded-md px-3 py-2 text-[10px] ${notice.type === "success" ? "bg-success-soft text-success" : notice.type === "error" ? "bg-danger/10 text-danger" : "bg-neutral-soft text-neutral"}`}>{notice.text}</p>}

      <div className="mb-4 grid gap-3 sm:grid-cols-2">
        <Select label="Lọc theo nhóm" value={groupFilter} onChange={(event) => setGroupFilter(event.target.value)}
          options={[{ value: "", label: "Tất cả nhóm" }, ...groupDefinitions.map(({ key, name }) => ({ value: key, label: name }))]} />
        <Input label="Tìm dữ liệu nền" type="search" value={search} onChange={(event) => setSearch(event.target.value)} />
      </div>
      <section aria-label="Các nhóm Master Data" className="mb-4 grid grid-cols-2 items-start gap-4 max-[650px]:grid-cols-1">
        {groups.filter((group) => !groupFilter || group.key === groupFilter).map((group) => {
          const activeCount = group.items.filter((item) => item.isActive).length;
          const visibleItems = group.items.filter((item) => [item.name, item.code, item.description]
            .some((field) => field.toLocaleLowerCase("vi").includes(keyword)));
          return (
            <AdminCard key={group.key} title={group.name} action={<Button variant="outline" size="sm" icon={<Plus size={12} aria-hidden="true" />} className="px-2 py-1 text-[10px]" onClick={() => openNew(group.key)}>Thêm</Button>}>
              <div className="mb-3 flex items-center gap-2 text-[9px] text-muted"><AdminIcon name={group.icon} width="14" height="14" />{group.items.length} {groupUnits[group.key]} · {activeCount} đang hoạt động</div>
              {loading ? <p className="rounded-md border border-dashed border-line px-3 py-6 text-center text-[10px] text-muted">Đang tải dữ liệu nền…</p> : visibleItems.length ? (
                <div className="overflow-x-auto rounded-[6px] border border-line">
                  <table className="w-full min-w-[280px] border-collapse text-[9px]">
                    <thead className="bg-table text-left text-table-muted"><tr><th scope="col" className="px-2 py-2.5 font-medium">Tên hiển thị</th><th scope="col" className="px-2 py-2.5 font-medium">Mã</th><th scope="col" className="px-2 py-2.5 font-medium">Sửa</th></tr></thead>
                    <tbody>
                      {visibleItems.sort((left, right) => left.sortOrder - right.sortOrder).map((item) => (
                        <tr key={item.id} className={`border-t border-divider ${item.isActive ? "bg-white" : "bg-neutral-soft/50 text-muted"}`}>
                          <td className="px-2 py-2.5"><span className="block max-w-[130px] truncate">{item.name}</span>{!item.isActive && <span className="text-[8px] text-warning">Ngừng sử dụng</span>}</td>
                          <td className="px-2 py-2.5"><span className="block max-w-[100px] truncate">{item.code}</span></td>
                          <td className="whitespace-nowrap px-2 py-2.5"><button type="button" onClick={() => openEdit(group.key, item.id)} className="inline-flex items-center gap-1 text-ink hover:text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary">Sửa →</button></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : <p className="rounded-md border border-dashed border-line px-3 py-6 text-center text-[10px] text-muted">
                {keyword ? "Không tìm thấy dữ liệu phù hợp." : "Chưa có dữ liệu trong nhóm này."}
              </p>}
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
