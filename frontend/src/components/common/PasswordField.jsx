import { useState } from "react";
import { Eye, EyeOff } from "lucide-react";

export default function PasswordField({
  id, label, name, value, onChange, placeholder, error, disabled, autoComplete,
  hint, toggleClassName = "", toggleTabIndex,
}) {
  const [visible, setVisible] = useState(false);
  return (
    <div>
      {label && <label htmlFor={id} className="mb-2 block text-xs font-semibold text-ink">{label}</label>}
      <div className="relative">
        <input
          id={id}
          name={name}
          type={visible ? "text" : "password"}
          value={value}
          onChange={onChange}
          placeholder={placeholder}
          autoComplete={autoComplete}
          disabled={disabled}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? `${id}-error` : hint ? `${id}-hint` : undefined}
          className={`w-full rounded-md border bg-white px-3 py-2.5 pr-10 text-sm text-ink outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft disabled:opacity-60 ${error ? "border-danger" : "border-line"}`}
        />
        <button
          type="button"
          onClick={() => setVisible((current) => !current)}
          className={`absolute right-3 top-1/2 -translate-y-1/2 text-muted hover:text-ink focus-visible:outline-2 focus-visible:outline-primary ${toggleClassName}`.trim()}
          aria-label={visible ? "Ẩn mật khẩu" : "Hiện mật khẩu"}
          tabIndex={toggleTabIndex}
        >
          {visible ? <EyeOff size={16} aria-hidden="true" /> : <Eye size={16} aria-hidden="true" />}
        </button>
      </div>
      {error ? <p id={`${id}-error`} role="alert" className="mt-1 text-xs text-danger">{error}</p> : hint ? <p id={`${id}-hint`} className="mt-1 text-[11px] text-muted">{hint}</p> : null}
    </div>
  );
}
