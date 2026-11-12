"""Input and pose-quality checks; these do not classify body shape."""

import math

KEYPOINT_NAMES = (
    "nose", "left_eye", "right_eye", "left_ear", "right_ear",
    "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
    "left_wrist", "right_wrist", "left_hip", "right_hip",
    "left_knee", "right_knee", "left_ankle", "right_ankle",
)
# Joint centers, not silhouette edges or physical body measurements.
REQUIRED_KEYPOINTS = (
    "left_shoulder", "right_shoulder", "left_hip", "right_hip",
    "left_knee", "right_knee", "left_ankle", "right_ankle",
)


def validate_threshold(value: float, name: str) -> float:
    value = float(value)
    if not math.isfinite(value) or not 0 < value <= 1:
        raise ValueError(f"{name} must be greater than 0 and at most 1.")
    return value


def keypoint_is_reliable(x, y, confidence, width, height, threshold):
    values = (x, y, confidence)
    return (
        all(v is not None and math.isfinite(v) for v in values)
        and 0 <= x < width and 0 <= y < height
        and (x, y) != (0, 0)
        and threshold <= confidence <= 1
    )


def assess_pose(persons):
    """Return a status for all detections; never silently select one person."""
    for person in persons:
        reliable = {p["name"] for p in person["keypoints"] if p["reliable"]}
        person["missing_required_keypoints"] = [
            name for name in REQUIRED_KEYPOINTS if name not in reliable
        ]
    if not persons:
        return "no_person", "Không phát hiện người ở ngưỡng hiện tại."
    if len(persons) > 1:
        return "multiple_people", "Phát hiện nhiều người. Hãy chọn ảnh chỉ có một người."
    if persons[0]["missing_required_keypoints"]:
        return "insufficient_keypoints", "Thiếu hoặc độ tin cậy thấp ở các điểm quan trọng."
    return "pose_ready", "Một người có đủ các mốc pose yêu cầu; chưa phân loại dáng người."
