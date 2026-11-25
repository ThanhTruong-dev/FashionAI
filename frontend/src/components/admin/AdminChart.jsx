import { useState } from "react";

export default function AdminChart({ series = [], periodDays = 7, isMock = false }) {
  const [activeMetric, setActiveMetric] = useState("all");

  if (!series || series.length === 0) {
    return (
      <div className="flex h-48 items-center justify-center rounded-lg border border-line bg-slate-50 text-xs text-muted">
        Chưa có dữ liệu thống kê chuỗi ngày.
      </div>
    );
  }

  // Tìm giá trị max để scale chiều cao cột
  const maxVal = Math.max(
    1,
    ...series.map((d) =>
      Math.max(
        d.new_users || 0,
        d.new_posts || 0,
        d.ai_analyses || 0,
        d.recommendation_runs || 0
      )
    )
  );

  return (
    <div className="min-w-0 space-y-4">
      {/* Bộ lọc loại chỉ số */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-divider pb-3">
        <div className="flex flex-wrap gap-2 text-xs">
          {[
            { id: "all", label: "Tất cả chỉ số" },
            { id: "ai_analyses", label: "Lượt AI phân tích", color: "bg-primary" },
            { id: "recommendation_runs", label: "Gợi ý Outfit", color: "bg-emerald-500" },
            { id: "new_users", label: "Người dùng mới", color: "bg-indigo-500" },
            { id: "new_posts", label: "Bài viết mới", color: "bg-amber-500" },
          ].map((m) => (
            <button
              key={m.id}
              type="button"
              onClick={() => setActiveMetric(m.id)}
              className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-[11px] font-medium transition ${
                activeMetric === m.id
                  ? "bg-slate-900 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {m.color && <span className={`size-2 rounded-full ${m.color}`} />}
              {m.label}
            </button>
          ))}
        </div>
        <span className="text-[10px] text-muted">
          {periodDays} ngày qua · {isMock ? "Dữ liệu mẫu" : "Cập nhật trực tiếp"}
        </span>
      </div>

      {/* Biểu đồ cột trực quan */}
      <div className="flex h-56 items-end gap-2 overflow-x-auto pt-6 pb-2">
        {series.map((item, idx) => {
          const dateLabel = item.date ? item.date.slice(5) : `D${idx + 1}`; // MM-DD
          const aiHeight = Math.max(4, Math.round(((item.ai_analyses || 0) / maxVal) * 160));
          const recHeight = Math.max(4, Math.round(((item.recommendation_runs || 0) / maxVal) * 160));
          const userHeight = Math.max(4, Math.round(((item.new_users || 0) / maxVal) * 160));
          const postHeight = Math.max(4, Math.round(((item.new_posts || 0) / maxVal) * 160));
          const tooltipAlign = idx < 3 ? "left-0" : idx >= series.length - 3 ? "right-0" : "left-1/2 -translate-x-1/2";

          return (
            <div
              key={item.date || idx}
              className="group relative flex h-full min-w-[32px] flex-1 flex-col items-center justify-end gap-1"
            >
              {/* Tooltip khi hover */}
              <div className={`pointer-events-none absolute top-0 ${tooltipAlign} z-10 hidden whitespace-nowrap rounded bg-slate-900 px-2 py-1.5 text-[10px] text-white shadow-lg group-hover:block`}>
                <p className="font-bold border-b border-slate-700 pb-0.5">{item.date}</p>
                <p className="text-primary-soft">AI: {item.ai_analyses || 0} lượt</p>
                <p className="text-emerald-300">Gợi ý: {item.recommendation_runs || 0}</p>
                <p className="text-indigo-300">User mới: {item.new_users || 0}</p>
                <p className="text-amber-300">Bài mới: {item.new_posts || 0}</p>
              </div>

              {/* Các cột bar tương ứng */}
              <div className="flex items-end gap-0.5 w-full justify-center">
                {(activeMetric === "all" || activeMetric === "ai_analyses") && (
                  <div
                    style={{ height: `${aiHeight}px` }}
                    className="w-1.5 rounded-t bg-primary transition hover:opacity-80"
                    title={`AI: ${item.ai_analyses || 0}`}
                  />
                )}
                {(activeMetric === "all" || activeMetric === "recommendation_runs") && (
                  <div
                    style={{ height: `${recHeight}px` }}
                    className="w-1.5 rounded-t bg-emerald-500 transition hover:opacity-80"
                    title={`Gợi ý: ${item.recommendation_runs || 0}`}
                  />
                )}
                {(activeMetric === "all" || activeMetric === "new_users") && (
                  <div
                    style={{ height: `${userHeight}px` }}
                    className="w-1.5 rounded-t bg-indigo-500 transition hover:opacity-80"
                    title={`User: ${item.new_users || 0}`}
                  />
                )}
                {(activeMetric === "all" || activeMetric === "new_posts") && (
                  <div
                    style={{ height: `${postHeight}px` }}
                    className="w-1.5 rounded-t bg-amber-500 transition hover:opacity-80"
                    title={`Posts: ${item.new_posts || 0}`}
                  />
                )}
              </div>

              {/* Nhãn ngày bên dưới */}
              <span className="text-[9px] font-mono text-muted mt-1 truncate">
                {dateLabel}
              </span>
            </div>
          );
        })}
      </div>

      <div className="flex items-center justify-between text-[11px] text-muted border-t border-divider pt-2">
        <span>Đỉnh cao nhất: {maxVal} lượt/ngày</span>
        <span>Múi giờ chuẩn: UTC</span>
      </div>
    </div>
  );
}

