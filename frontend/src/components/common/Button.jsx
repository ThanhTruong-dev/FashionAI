import { Link } from "react-router-dom";
import { LoaderCircle } from "lucide-react";

export default function Button({
  variant = "primary",
  size = "md",
  icon,
  loading = false,
  disabled = false,
  fullWidth = false,
  to,
  children,
  className = "",
  type = "button",
  ...props
}) {
  const variants = {
    primary: "border-primary bg-primary text-white hover:opacity-90",
    outline:
      "border-line bg-white text-ink hover:bg-primary-soft hover:border-primary",
    ghost:
      "border-transparent bg-transparent text-primary hover:bg-primary-soft",
  };
  const classes = `inline-flex items-center justify-center gap-2 rounded-md border font-medium transition focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-4 ${variants[variant]} ${size === "sm" ? "px-3 py-2 text-xs" : "px-4 py-2.5 text-sm"} ${fullWidth ? "w-full" : ""} ${disabled || loading ? "pointer-events-none opacity-50" : ""} ${className}`;
  const content = (
    <>
      {loading ? (
        <LoaderCircle size={16} className="animate-spin" aria-hidden="true" />
      ) : (
        icon
      )}
      {children}
    </>
  );
  if (to && !disabled && !loading)
    return (
      <Link className={classes} to={to} {...props}>
        {content}
      </Link>
    );
  return (
    <button
      className={classes}
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...props}
    >
      {content}
    </button>
  );
}
