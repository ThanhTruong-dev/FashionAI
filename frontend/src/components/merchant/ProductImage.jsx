import { useState } from 'react';
import { ImageOff } from 'lucide-react';

export default function ProductImage({ src, alt, className }) {
  const [failed, setFailed] = useState(null);
  if (!src || failed === src) return <span role="img" aria-label={alt || 'Chưa có ảnh'} className={`inline-grid place-items-center bg-cream text-muted ${className}`}><ImageOff size={22} /></span>;
  return <img src={src} alt={alt} className={className} onError={() => setFailed(src)} />;
}
