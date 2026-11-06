import ProductImage from '../merchant/ProductImage';

export default function TaggedLookImage({ imageUrl, title, pins, editable = false, selectedProductId, onPin, onProduct }) {
  const place = event => {
    if (!editable || !selectedProductId || event.target.closest('button')) return;
    const box = event.currentTarget.getBoundingClientRect();
    onPin(Number(selectedProductId), Math.max(0, Math.min(1, (event.clientX - box.left) / box.width)), Math.max(0, Math.min(1, (event.clientY - box.top) / box.height)));
  };
  return <div className={`relative overflow-hidden rounded-lg border border-line ${editable ? 'cursor-crosshair' : ''}`} onClick={place} role={editable ? 'button' : undefined} tabIndex={editable ? 0 : undefined} aria-label={editable ? 'Bấm lên ảnh để đặt ghim. Nhấn Enter để đặt ở giữa; có thể chỉnh tọa độ bên dưới.' : undefined} onKeyDown={event => { if (editable && event.target === event.currentTarget && ['Enter', ' '].includes(event.key) && selectedProductId) { event.preventDefault(); onPin(Number(selectedProductId), .5, .5); } }}>
    <ProductImage src={imageUrl} alt={title} className="block h-auto w-full" />
    {pins.map((pin, index) => <button key={pin.productId} type="button" onClick={event => { event.stopPropagation(); if (pin.product) onProduct?.(pin.product); }} style={{ left: `${pin.x * 100}%`, top: `${pin.y * 100}%`, transform: 'translate(-50%, -50%)' }} className="absolute grid size-9 place-items-center rounded-full border-2 border-white bg-primary font-bold text-white shadow-lg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary" aria-label={`Ghim ${index + 1}: ${pin.product?.name || 'sản phẩm'}`}>{index + 1}</button>)}
  </div>;
}
