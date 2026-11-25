import { parseApiDate } from "./formatPrice";

export default function getCommentTime(dateValue) {
  const parsed = parseApiDate(dateValue);
  if (Number.isNaN(parsed.getTime())) return "";
  const minutes = Math.max(
    0,
    Math.floor((Date.now() - parsed.getTime()) / 60000),
  );
  if (minutes < 1) return "Vừa xong";
  if (minutes < 60) return `${minutes} phút trước`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} giờ trước`;
  return new Intl.DateTimeFormat("vi-VN", {
    day: "numeric",
    month: "short",
  }).format(parsed);
}
