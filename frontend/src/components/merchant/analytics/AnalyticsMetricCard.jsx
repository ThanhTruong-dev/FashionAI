export default function AnalyticsMetricCard({ label, value, note }) {
  return (
    <article className="min-w-0 rounded-lg border border-line bg-white px-4 py-4">
      <h2 className="text-[10px] font-medium text-muted">{label}</h2>
      <p className="mt-2 text-[23px] leading-none font-semibold tracking-[-.02em] text-ink max-[500px]:text-xl">{value}</p>
      <p className="mt-3 text-[9px] leading-4 text-muted">{note}</p>
    </article>
  );
}
