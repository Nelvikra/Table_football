"""Orange ball detector using HSV masking and contour circularity filtering."""

import math
import cv2
import numpy as np

DEFAULT_HSV_LOWER = np.array([10, 85, 129], dtype=np.uint8)
DEFAULT_HSV_UPPER = np.array([40, 255, 255], dtype=np.uint8)

# Tuned for 384x216 frames; rejects noise and large objects like hands
_MIN_CONTOUR_AREA = 6.0
_MAX_CONTOUR_AREA = 180.0
_MIN_CIRCULARITY = 0.45
_MAX_MASK_PIXELS = 400


def detect_ball(
    rawframe_hsv,
    projection,
    fieldSize_mm=(1200, 680),
    hsv_lower=None,
    hsv_upper=None,
):
    """Return center-relative ball position (x_mm, y_mm) or None if not detected."""
    lower = DEFAULT_HSV_LOWER if hsv_lower is None else np.array(hsv_lower, dtype=np.uint8)
    upper = DEFAULT_HSV_UPPER if hsv_upper is None else np.array(hsv_upper, dtype=np.uint8)

    mask = cv2.inRange(rawframe_hsv, lower, upper)

    # Skip frame if large orange/skin region (e.g. hands) dominates the mask
    if cv2.countNonZero(mask) > _MAX_MASK_PIXELS:
        return None

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    best_center = None
    best_score = 0.0

    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < _MIN_CONTOUR_AREA or area > _MAX_CONTOUR_AREA:
            continue

        peri = cv2.arcLength(cnt, True)
        if peri <= 0.0:
            continue

        circularity = 4.0 * math.pi * area / (peri * peri)
        if circularity < _MIN_CIRCULARITY:
            continue

        m = cv2.moments(cnt)
        if m["m00"] <= 0.0:
            continue

        cx = m["m10"] / m["m00"]
        cy = m["m01"] / m["m00"]

        px, py, pz = projection @ [cx, cy, 1.0]
        if pz == 0.0:
            continue
        fx = px / pz
        fy = py / pz

        if fx < 0.0 or fx > fieldSize_mm[0] or fy < 0.0 or fy > fieldSize_mm[1]:
            continue

        score = circularity * area
        if score > best_score:
            best_score = score
            best_center = (fx - fieldSize_mm[0] / 2.0, fy - fieldSize_mm[1] / 2.0)

    return best_center
