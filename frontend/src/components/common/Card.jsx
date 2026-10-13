export default function Card({ children, className = "", ...props }) {
  return (
    <section
      className={`rounded-lg border border-line bg-white p-5 ${className}`}
      {...props}
    >
      {children}
    </section>
  );
}
