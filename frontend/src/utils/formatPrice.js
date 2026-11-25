const viNumberFormatter = new Intl.NumberFormat("vi-VN");
const viCompactFormatter = new Intl.NumberFormat("vi-VN", {
  notation: "compact",
  maximumFractionDigits: 1,
});

export function formatNumber(value) {
  return viNumberFormatter.format(Number(value) || 0);
}

export function formatCompactNumber(value) {
  return viCompactFormatter.format(Number(value) || 0);
}

export function formatPrice(value) {
  return `${viNumberFormatter.format(Number(value) || 0)} ₫`;
}

const NAIVE_ISO_DATETIME_RE = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?$/;

export function parseApiDate(value) {
  if (value instanceof Date) return value;
  if (typeof value === "string") {
    const trimmed = value.trim();
    if (NAIVE_ISO_DATETIME_RE.test(trimmed)) {
      return new Date(`${trimmed}Z`);
    }
    return new Date(trimmed);
  }
  return new Date(value);
}

export function formatDate(value, options, fallback = "—") {
  if (!value) return fallback;
  const parsed = parseApiDate(value);
  if (Number.isNaN(parsed.getTime())) return typeof value === "string" ? value : fallback;
  return parsed.toLocaleDateString("vi-VN", options);
}

export function formatDateTime(value, fallback = "—") {
  if (!value) return fallback;
  const parsed = parseApiDate(value);
  if (Number.isNaN(parsed.getTime())) return typeof value === "string" ? value : fallback;
  return parsed.toLocaleString("vi-VN");
}

export default formatPrice;
