export default function AdminCard({ title, action, children }) {
  return (
    <section className="min-w-0 rounded-[10px] border border-line bg-white p-5 max-[1100px]:p-4">
      <div className="mb-4 flex items-center justify-between gap-3 max-[1100px]:flex-wrap max-[1100px]:items-start">
        <h2 className="m-0 font-serif text-[17px] font-bold">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}
