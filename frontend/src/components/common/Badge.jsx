export default function Badge({
  variant = "neutral",
  children,
  className = "",
}) {
  const variants = {
    success: "bg-success-soft text-success",
    primary: "bg-primary-soft text-primary",
    neutral: "bg-neutral-soft text-neutral",
  };
  return (
    <span
      className={`inline-flex items-center gap-1 rounded px-2 py-1 text-xs font-medium ${variants[variant]} ${className}`}
    >
      {children}
    </span>
  );
}
