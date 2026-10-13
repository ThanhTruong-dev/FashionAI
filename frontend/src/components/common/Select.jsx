import { useId } from "react";

export default function Select({
  label,
  error,
  id,
  options,
  className = "",
  ...props
}) {
  const generatedId = useId();
  const selectId = id || generatedId;
  return (
    <div className={className}>
      <label
        htmlFor={selectId}
        className="mb-2 block text-xs font-semibold text-ink"
      >
        {label}
      </label>
      <select
        id={selectId}
        className="w-full rounded-md border border-line bg-white px-3 py-2.5 text-sm text-ink outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft disabled:opacity-60"
        aria-invalid={Boolean(error)}
        aria-describedby={error ? `${selectId}-error` : undefined}
        {...props}
      >
        {options.map((option) => (
          <option
            key={typeof option === "object" ? option.value : option}
            value={typeof option === "object" ? option.value : option}
          >
            {typeof option === "object" ? option.label : option}
          </option>
        ))}
      </select>
      {error && (
        <p
          id={`${selectId}-error`}
          role="alert"
          className="mt-1 text-xs text-danger"
        >
          {error}
        </p>
      )}
    </div>
  );
}
