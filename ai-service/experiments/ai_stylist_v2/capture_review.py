"""Validate image-bound capture observations, never anatomical shape labels."""
from copy import deepcopy
from pathlib import Path

from experiments.rgb_bodym_v1.pipeline import digest

CHOICES = {
    'view': {'unknown', 'front', 'side', 'back'},
    'clothing': {'unknown', 'fitted', 'loose'},
    'occlusion': {'unknown', 'none_or_minor', 'severe'},
    'shape_visibility': {'unknown', 'visible', 'partial', 'insufficient'},
}
PROVENANCE_FIELDS = {'pose_detail', 'registry_image_id', 'subject_id', 'independence_review_status'}
FIELDS = {'image_path', 'sha256', 'review_status', 'reviewer', 'reviewed_at', 'notes', *CHOICES, *PROVENANCE_FIELDS}


def validate_capture_review(source, row=None):
    """A direct-call guard as well as a CLI guard.

    Existing batch.capture_metadata validates selected paths and SHA when loading
    a review file. Validate again here so bypassing that CLI cannot apply stale
    or anonymous declarations. image_path is provenance, never an IO argument.
    shape_visibility concerns the VISIBLE clothed form, not true body anatomy.
    """
    if row is None:
        return None
    if not isinstance(row, dict) or set(row)-FIELDS:
        raise ValueError('Capture review accepts observations only; no body-shape labels or score overrides')
    review = deepcopy(row)
    if review.get('review_status') != 'reviewed' or not isinstance(review.get('reviewer'), str) or not review['reviewer'].strip():
        raise ValueError('Capture observations need reviewed status and a named reviewer')
    source = Path(source).resolve()
    if not source.is_file() or review.get('sha256') != digest(source):
        raise ValueError('Capture review/image checksum mismatch; do not apply observations')
    for field, choices in CHOICES.items():
        value = review.get(field, 'unknown')
        if not isinstance(value, str) or value not in choices:
            raise ValueError('Invalid capture observation: '+field)
        review[field] = value
    # Evaluation-side IDs/pose notes stay provenance only. They never enter the
    # classifier, determine a true body label, or override any model score.
    for field in ('image_path', 'reviewed_at', 'notes', *PROVENANCE_FIELDS):
        if field in review and not isinstance(review[field], str):
            raise ValueError('Capture review '+field+' must be text')
    if (review['shape_visibility'] != 'unknown' or review['occlusion'] == 'severe') and not review.get('notes', '').strip():
        raise ValueError('Visibility or severe-occlusion decisions need independent observation notes')
    review['reviewer'] = review['reviewer'].strip()
    review.setdefault('notes', '')
    return review
