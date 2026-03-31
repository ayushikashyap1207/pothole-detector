"""
detector.py
-----------
Core pothole and road damage detection using classical Computer Vision.
Techniques used: Grayscale conversion, Gaussian blur, Canny edge detection,
morphological operations, contour analysis, and region segmentation.
"""

import cv2
import numpy as np
import os
from dataclasses import dataclass, field
from typing import List, Tuple


# ─────────────────────────────────────────────
#  Data Structures
# ─────────────────────────────────────────────

@dataclass
class Damage:
    """Represents a single detected damage region."""
    contour: np.ndarray
    bbox: Tuple[int, int, int, int]   # x, y, w, h
    area: float
    severity: str                      # 'Low', 'Medium', 'High'
    damage_type: str                   # 'Pothole', 'Crack', 'Surface Damage'
    confidence: float                  # 0.0 – 1.0

    @property
    def center(self) -> Tuple[int, int]:
        x, y, w, h = self.bbox
        return (x + w // 2, y + h // 2)


@dataclass
class DetectionResult:
    """Full result for one image."""
    image_path: str
    original_image: np.ndarray
    annotated_image: np.ndarray
    damage_mask: np.ndarray
    damages: List[Damage] = field(default_factory=list)
    total_damage_area_pct: float = 0.0
    overall_severity: str = "None"
    processing_notes: List[str] = field(default_factory=list)


# ─────────────────────────────────────────────
#  Severity & Type Helpers
# ─────────────────────────────────────────────

def _classify_severity(area: float, img_area: float) -> Tuple[str, float]:
    """
    Classify severity based on the fraction of image area the damage occupies.
    Returns (severity_label, confidence_score).
    """
    ratio = area / img_area
    if ratio > 0.05:
        return "High", min(0.95, 0.7 + ratio * 2)
    elif ratio > 0.015:
        return "Medium", 0.65 + ratio * 5
    else:
        return "Low", 0.5 + ratio * 10


def _classify_type(contour: np.ndarray, area: float) -> str:
    """
    Guess damage type from contour shape:
      - Elongated (high aspect ratio) → Crack
      - Roughly circular / blobby     → Pothole
      - Large irregular               → Surface Damage
    """
    x, y, w, h = cv2.boundingRect(contour)
    aspect_ratio = w / float(h) if h > 0 else 1.0
    hull = cv2.convexHull(contour)
    hull_area = cv2.contourArea(hull)
    solidity = area / hull_area if hull_area > 0 else 0

    if aspect_ratio > 3.0 or aspect_ratio < 0.33:
        return "Crack"
    elif solidity > 0.75 and area > 2000:
        return "Pothole"
    else:
        return "Surface Damage"


def _overall_severity(damages: List[Damage]) -> str:
    if not damages:
        return "None"
    counts = {"High": 0, "Medium": 0, "Low": 0}
    for d in damages:
        counts[d.severity] += 1
    if counts["High"] > 0:
        return "High"
    if counts["Medium"] > 0:
        return "Medium"
    return "Low"


# ─────────────────────────────────────────────
#  Preprocessing Pipeline
# ─────────────────────────────────────────────

def preprocess(image: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """
    Convert to grayscale, denoise, and sharpen.
    Returns (gray, blurred).
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    # Equalise histogram to handle varied lighting conditions
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    gray = clahe.apply(gray)

    # Mild Gaussian blur to reduce texture noise
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    return gray, blurred


# ─────────────────────────────────────────────
#  Damage Mask Generation
# ─────────────────────────────────────────────

def build_damage_mask(gray: np.ndarray, blurred: np.ndarray) -> np.ndarray:
    """
    Combines three cues into one binary mask:
      1. Canny edges          → outlines damage boundaries
      2. Dark-region thresholding → catches potholes (darker than surroundings)
      3. Texture variance     → identifies rough / broken surfaces
    """
    h, w = gray.shape
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))

    # --- Cue 1: Canny edges (tighter thresholds to avoid background noise) ---
    edges = cv2.Canny(blurred, threshold1=40, threshold2=110)
    edges_dilated = cv2.dilate(edges, kernel, iterations=2)

    # Fill enclosed regions so we get blobs not just outlines
    edges_filled = edges_dilated.copy()
    flood_mask = np.zeros((h + 2, w + 2), np.uint8)
    cv2.floodFill(edges_filled, flood_mask, (0, 0), 255)
    edges_filled = cv2.bitwise_not(edges_filled)
    edges_combined = cv2.bitwise_or(edges_dilated, edges_filled)

    # --- Cue 2: Local dark-region detection ---
    # Use local adaptive threshold so uniform bright road doesn't trigger
    local_thresh = cv2.adaptiveThreshold(
        blurred, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV,
        blockSize=51, C=10
    )
    dark_mask = cv2.morphologyEx(local_thresh, cv2.MORPH_OPEN,  kernel, iterations=1)
    dark_mask = cv2.morphologyEx(dark_mask,    cv2.MORPH_CLOSE, kernel, iterations=2)

    # --- Cue 3: Local texture variance (broken surfaces are rough) ---
    blur_strong = cv2.GaussianBlur(gray, (21, 21), 0)
    texture = cv2.absdiff(gray, blur_strong)
    _, texture_mask = cv2.threshold(texture, 18, 255, cv2.THRESH_BINARY)
    texture_mask = cv2.morphologyEx(texture_mask, cv2.MORPH_OPEN,  kernel, iterations=1)
    texture_mask = cv2.morphologyEx(texture_mask, cv2.MORPH_CLOSE, kernel, iterations=3)

    # --- Combine all three cues ---
    combined = cv2.bitwise_or(edges_combined, dark_mask)
    combined = cv2.bitwise_or(combined, texture_mask)

    # Remove blobs that are too large (>30% of image) — likely background artefacts
    clean = np.zeros_like(combined)
    img_area = h * w
    contours_tmp, _ = cv2.findContours(combined, cv2.RETR_EXTERNAL,
                                        cv2.CHAIN_APPROX_SIMPLE)
    for cnt in contours_tmp:
        if cv2.contourArea(cnt) < img_area * 0.30:
            cv2.drawContours(clean, [cnt], -1, 255, -1)

    # Final morphological cleanup
    clean = cv2.morphologyEx(clean, cv2.MORPH_OPEN,
                               cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)),
                               iterations=1)
    clean = cv2.morphologyEx(clean, cv2.MORPH_CLOSE,
                               cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)),
                               iterations=2)
    return clean


# ─────────────────────────────────────────────
#  Contour Filtering & Damage Extraction
# ─────────────────────────────────────────────

def extract_damages(mask: np.ndarray, img_area: float,
                    min_area: int = 500) -> List[Damage]:
    """
    Find contours in the mask and filter by minimum area.
    Returns a sorted list of Damage objects (largest first).
    """
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL,
                                    cv2.CHAIN_APPROX_SIMPLE)
    damages = []
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < min_area:
            continue
        bbox = cv2.boundingRect(cnt)
        severity, confidence = _classify_severity(area, img_area)
        dtype = _classify_type(cnt, area)
        damages.append(Damage(
            contour=cnt,
            bbox=bbox,
            area=area,
            severity=severity,
            damage_type=dtype,
            confidence=round(confidence, 2)
        ))

    damages.sort(key=lambda d: d.area, reverse=True)
    return damages


# ─────────────────────────────────────────────
#  Annotation Rendering
# ─────────────────────────────────────────────

SEVERITY_COLORS = {
    "High":   (0,   0,   220),   # Red
    "Medium": (0,  165,  255),   # Orange
    "Low":    (0,  200,   50),   # Green
}

DAMAGE_ICONS = {
    "Pothole":        "●",
    "Crack":          "—",
    "Surface Damage": "▣",
}


def annotate(image: np.ndarray, damages: List[Damage]) -> np.ndarray:
    """
    Draw bounding boxes, contour fills, severity labels, and a legend.
    """
    annotated = image.copy()
    overlay  = image.copy()

    for i, dmg in enumerate(damages, start=1):
        color = SEVERITY_COLORS[dmg.severity]
        x, y, w, h = dmg.bbox

        # Semi-transparent fill
        cv2.drawContours(overlay, [dmg.contour], -1, color, -1)

        # Bounding box
        cv2.rectangle(annotated, (x, y), (x + w, y + h), color, 2)

        # Label background
        label = f"#{i} {dmg.damage_type} [{dmg.severity}] {dmg.confidence:.0%}"
        (lw, lh), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
        label_y = max(y - 5, lh + 5)
        cv2.rectangle(annotated,
                       (x, label_y - lh - 4),
                       (x + lw + 4, label_y + 2),
                       color, -1)
        cv2.putText(annotated, label,
                     (x + 2, label_y),
                     cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                     (255, 255, 255), 1, cv2.LINE_AA)

    # Blend overlay
    cv2.addWeighted(overlay, 0.3, annotated, 0.7, 0, annotated)

    # ── Legend ──
    _draw_legend(annotated, damages)
    return annotated


def _draw_legend(img: np.ndarray, damages: List[Damage]) -> None:
    h, w = img.shape[:2]
    box_x, box_y = 10, 10
    box_w, box_h = 270, 22 + 18 * (len(damages) + 4)
    cv2.rectangle(img, (box_x, box_y), (box_x + box_w, box_y + box_h),
                   (30, 30, 30), -1)
    cv2.rectangle(img, (box_x, box_y), (box_x + box_w, box_y + box_h),
                   (200, 200, 200), 1)

    def txt(text, row, color=(230, 230, 230)):
        cv2.putText(img, text,
                     (box_x + 8, box_y + 20 + row * 18),
                     cv2.FONT_HERSHEY_SIMPLEX, 0.42, color, 1, cv2.LINE_AA)

    txt("Road Damage Report", 0, (100, 220, 255))
    txt(f"Detections: {len(damages)}", 1)
    txt(f"Overall: {_overall_severity(damages)}", 2,
         SEVERITY_COLORS.get(_overall_severity(damages), (230, 230, 230)))

    for i, dmg in enumerate(damages[:8], start=1):   # cap at 8 in legend
        col = SEVERITY_COLORS[dmg.severity]
        txt(f"  #{i} {dmg.damage_type:<15} {dmg.severity}", i + 3, col)


# ─────────────────────────────────────────────
#  Public API
# ─────────────────────────────────────────────

def detect(image_path: str, min_area: int = 500) -> DetectionResult:
    """
    Run the full detection pipeline on a single image file.

    Parameters
    ----------
    image_path : str
        Path to the input image (JPG, PNG, BMP …).
    min_area : int
        Minimum contour area (pixels²) to be considered damage.

    Returns
    -------
    DetectionResult
    """
    if not os.path.isfile(image_path):
        raise FileNotFoundError(f"Image not found: {image_path}")

    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"Could not read image: {image_path}")

    notes = []
    img_area = img.shape[0] * img.shape[1]

    gray, blurred = preprocess(img)
    notes.append("Preprocessing: CLAHE + Gaussian blur applied")

    mask = build_damage_mask(gray, blurred)
    notes.append("Mask: Canny + dark-region + texture cues combined")

    damages = extract_damages(mask, img_area, min_area=min_area)
    notes.append(f"Found {len(damages)} damage region(s) above area threshold {min_area}px²")

    total_dmg_px  = sum(d.area for d in damages)
    dmg_pct       = round(total_dmg_px / img_area * 100, 2)
    severity      = _overall_severity(damages)

    annotated = annotate(img, damages)

    return DetectionResult(
        image_path=image_path,
        original_image=img,
        annotated_image=annotated,
        damage_mask=mask,
        damages=damages,
        total_damage_area_pct=dmg_pct,
        overall_severity=severity,
        processing_notes=notes,
    )


def detect_from_array(image: np.ndarray, min_area: int = 500) -> DetectionResult:
    """
    Same as detect() but accepts a numpy BGR array directly (useful for video frames).
    """
    import tempfile, uuid
    tmp = os.path.join(tempfile.gettempdir(), f"frame_{uuid.uuid4().hex}.jpg")
    cv2.imwrite(tmp, image)
    result = detect(tmp, min_area=min_area)
    os.remove(tmp)
    result.image_path = "<array>"
    return result
