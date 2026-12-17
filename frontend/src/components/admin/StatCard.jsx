export default function StatCard({ label, value, note }) {
  return (
    <article className="rounded-[10px] border border-line bg-white p-5 max-[1100px]:p-[15px] max-[450px]:p-3">
      <p className="text-[11px] text-muted">{label}</p>
      <strong className="my-2 block text-[27px] leading-[1.3] font-semibold max-[450px]:text-2xl">
        {value}
      </strong>
      {note && <small className="block text-[10px] text-muted">{note}</small>}
    </article>
  );
}
