"""Bounded in-memory image decoding for new APIs, preserving legacy behavior."""
from io import BytesIO
import warnings

from PIL import Image, ImageOps, UnidentifiedImageError

from app.services.analyze_recommend_service import UploadInputError
from app.utils.image_utils import MAX_IMAGE_PIXELS, MAX_UPLOAD_BYTES

MIMES = {'image/jpeg': 'JPEG', 'image/png': 'PNG', 'image/webp': 'WEBP'}


def decode_upload(stream, content_type):
    if content_type not in MIMES:
        raise UploadInputError(415, 'unsupported_image_type', 'Use JPEG, PNG or WEBP')
    raw = stream.read(MAX_UPLOAD_BYTES+1)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise UploadInputError(413, 'image_too_large', 'Image exceeds 10 MiB')
    if not raw:
        raise UploadInputError(422, 'empty_image', 'Empty image')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(BytesIO(raw)) as original:
                if original.format != MIMES[content_type] or getattr(original, 'n_frames', 1) != 1:
                    raise ValueError('Image MIME/format mismatch or animation')
                if original.width*original.height > MAX_IMAGE_PIXELS:
                    raise ValueError('Image exceeds 20 million pixels')
                original.load()
                with ImageOps.exif_transpose(original) as corrected:
                    if 'A' in corrected.getbands() or 'transparency' in corrected.info:
                        rgba = corrected.convert('RGBA')
                        with Image.new('RGBA', rgba.size, 'white') as background:
                            return Image.alpha_composite(background, rgba).convert('RGB')
                    return corrected.convert('RGB')
    except (ValueError, OSError, UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise UploadInputError(422, 'invalid_image', 'Invalid, animated, oversized or MIME-mismatched image') from exc
