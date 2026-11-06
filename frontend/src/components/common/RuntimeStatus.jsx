import { useEffect, useState } from "react";
import { isRealApi } from "../../config/features";
export default function RuntimeStatus() {
  const [warning, setWarning] = useState("");
  useEffect(() => {
    const show = (event) => setWarning(event.detail);
    window.addEventListener("fashionai-api-warning", show);
    return () => window.removeEventListener("fashionai-api-warning", show);
  }, []);
  return <div className="border-b border-line bg-white px-4 py-1 text-xs text-muted"><span>{isRealApi("LIVE_MODE") ? "Dữ liệu trực tiếp" : "Chế độ minh họa"}</span>{warning && <p role="alert" className="mt-2 text-danger">{warning} <button className="underline" onClick={() => setWarning("")}>Đóng</button></p>}</div>;
}
