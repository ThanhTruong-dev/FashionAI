import { useEffect, useState } from "react";
import Button from "../common/Button";
import Input from "../common/Input";
import { getStoreSettings, saveStoreSettings } from "../../services/catalog";
import { errorMessage } from "../../services/apiErrors";

export default function StoreSettingsForm() {
  const [form, setForm] = useState(null);
  const [reload, setReload] = useState(0);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    getStoreSettings(controller.signal)
      .then((settings) => { if (!controller.signal.aborted) setForm(settings); })
      .catch((error) => { if (!controller.signal.aborted) setMessage(errorMessage(error)); });
    return () => controller.abort();
  }, [reload]);

  async function save(event) {
    event.preventDefault();
    if (saving) return;
    setSaving(true);
    try {
      setForm(await saveStoreSettings({ ...form, lowStockThreshold: Number(form.lowStockThreshold), recommendationLimit: Number(form.recommendationLimit) }));
      setMessage("Đã lưu cấu hình cửa hàng.");
    } catch (error) {
      setMessage(errorMessage(error));
    } finally {
      setSaving(false);
    }
  }

  function change(event) {
    const { name, value } = event.target;
    setForm((values) => ({ ...values, [name]: value }));
    setMessage("");
  }

  return (
    <details className="mb-4 rounded border border-line bg-white p-3">
      <summary className="cursor-pointer text-sm font-semibold">Cấu hình cửa hàng</summary>
      {form && <form onSubmit={save} className="mt-3 grid gap-3 sm:grid-cols-3">
        <Input label="Tên cửa hàng" name="storeName" required maxLength={150} value={form.storeName} onChange={change} />
        <Input label="Ngưỡng tồn kho thấp" name="lowStockThreshold" type="number" min={0} max={1000000} required value={form.lowStockThreshold} onChange={change} />
        <Input label="Số sản phẩm gợi ý" name="recommendationLimit" type="number" min={1} max={20} required value={form.recommendationLimit} onChange={change} />
        <Button type="submit" disabled={saving}>Lưu cấu hình</Button>
      </form>}
      {message && <p className="mt-2 text-sm" role="status">{message}</p>}
      <button type="button" className="mt-2 text-xs text-primary" disabled={saving}
        onClick={() => { setForm(null); setMessage(""); setReload((n) => n + 1); }}>Tải lại cấu hình</button>
    </details>
  );
}
