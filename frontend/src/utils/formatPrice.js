export default function formatPrice(value) {
  return `${new Intl.NumberFormat("vi-VN").format(value)} ₫`;
}
