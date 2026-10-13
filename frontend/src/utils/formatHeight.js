export default function formatHeight(height) {
  return `${Math.floor(height / 100)}m${String(height % 100).padStart(2, "0")}`;
}
