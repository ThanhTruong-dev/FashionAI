import { CheckCircle2, Clock3 } from "lucide-react";

export default function ResolvedDecision({ report, dateTimeFormat }) {
  return (
    <div className="rounded-md border border-success/20 bg-success-soft p-3">
      <p className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide text-success">
        <CheckCircle2 size={14} aria-hidden="true" />
        Trạng thái thay thế · đã xử lý
      </p>
      <p className="mt-2 text-xs font-semibold text-ink">
        {report.decisionLabel || "Đã xử lý báo cáo"}
      </p>
      <p className="mt-1 text-[10px] leading-4 text-muted">
        {report.id} · Lý do: {report.reason}
      </p>
      {report.moderatorNotes && (
        <p className="mt-2 text-[10px] leading-5 text-ink">
          {report.moderatorNotes}
        </p>
      )}
      {report.resolvedAt && (
        <p className="mt-2 flex items-center gap-1 text-[9px] text-muted">
          <Clock3 size={11} aria-hidden="true" />
          {dateTimeFormat.format(new Date(report.resolvedAt))}
        </p>
      )}
    </div>
  );
}
