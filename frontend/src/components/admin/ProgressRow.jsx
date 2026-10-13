export default function ProgressRow({ label, count, total, color }) {
  const percent =
    total > 0 ? Math.min(100, Math.max(0, (count / total) * 100)) : 0;
  return (
    <div className="mb-[17px]">
      <div className="mb-[7px] flex justify-between text-[11px]">
        <span>{label}</span>
        <strong>{count}</strong>
      </div>
      <div
        className="h-2 overflow-hidden rounded-lg bg-neutral-soft"
        role="progressbar"
        aria-label={label}
        aria-valuenow={count}
        aria-valuemin={0}
        aria-valuemax={total}
      >
        <span
          className={`block h-full rounded-[inherit] ${color}`}
          style={{ width: `${percent}%` }}
        />
      </div>
    </div>
  );
}
