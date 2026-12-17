import { useId } from "react";
import { isEmailInputAllowed } from "../../utils/validateEmail";

export default function Input({ label, error, id, className = "", type, onChange, ...props }) {
  const generatedId = useId();
  const inputId = id || generatedId;
  const handleChange = type === "email" && onChange
    ? (event) => {
        if (isEmailInputAllowed(event.currentTarget.value)) onChange(event);
      }
    : onChange;

  return (
    <div className={className}>
      <label
        htmlFor={inputId}
        className="mb-2 block text-xs font-semibold text-ink"
      >
        {label}
      </label>
      <input
        id={inputId}
        className={`w-full rounded-md border bg-white px-3 py-2.5 text-sm text-ink outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft disabled:opacity-60 ${error ? "border-danger" : "border-line"}`}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? `${inputId}-error` : undefined}
        type={type}
        onChange={handleChange}
        {...props}
      />
      {error && (
        <p
          id={`${inputId}-error`}
          className="mt-1 text-xs text-danger"
          role="alert"
        >
          {error}
        </p>
      )}
    </div>
  );
}
