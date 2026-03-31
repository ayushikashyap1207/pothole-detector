"""
tests/test_detector.py
-----------------------
Unit tests for the pothole detector core functions.
Run with: pytest tests/
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import numpy as np
import cv2
import pytest

from detector import (
    preprocess, build_damage_mask, extract_damages,
    annotate, _classify_severity, _classify_type,
    _overall_severity, DetectionResult, Damage
)


# ─────────────────────────────────────────────
#  Fixtures
# ─────────────────────────────────────────────

@pytest.fixture
def blank_road():
    """Uniform grey image — minimal damage expected."""
    return np.full((480, 640, 3), 110, dtype=np.uint8)


@pytest.fixture
def pothole_image():
    """Synthetic image with a clear dark pothole region."""
    img = np.full((480, 640, 3), 110, dtype=np.uint8)
    cv2.ellipse(img, (320, 240), (60, 45), 0, 0, 360, (30, 30, 30), -1)
    return img


@pytest.fixture
def crack_image():
    """Synthetic image with a long horizontal crack."""
    img = np.full((480, 640, 3), 110, dtype=np.uint8)
    for x in range(50, 590):
        y = 240 + int(5 * np.sin(x * 0.1))
        cv2.circle(img, (x, y), 2, (40, 40, 40), -1)
    return img


# ─────────────────────────────────────────────
#  Preprocessing Tests
# ─────────────────────────────────────────────

class TestPreprocess:
    def test_output_shapes(self, blank_road):
        gray, blurred = preprocess(blank_road)
        assert gray.shape == (480, 640)
        assert blurred.shape == (480, 640)

    def test_output_dtype(self, blank_road):
        gray, blurred = preprocess(blank_road)
        assert gray.dtype == np.uint8
        assert blurred.dtype == np.uint8

    def test_grayscale_range(self, blank_road):
        gray, _ = preprocess(blank_road)
        assert gray.min() >= 0 and gray.max() <= 255


# ─────────────────────────────────────────────
#  Mask Generation Tests
# ─────────────────────────────────────────────

class TestBuildDamageMask:
    def test_returns_binary(self, blank_road):
        gray, blurred = preprocess(blank_road)
        mask = build_damage_mask(gray, blurred)
        unique_vals = set(mask.flatten().tolist())
        assert unique_vals.issubset({0, 255})

    def test_shape(self, pothole_image):
        gray, blurred = preprocess(pothole_image)
        mask = build_damage_mask(gray, blurred)
        assert mask.shape == (480, 640)

    def test_detects_dark_region(self, pothole_image):
        gray, blurred = preprocess(pothole_image)
        mask = build_damage_mask(gray, blurred)
        # Mask should have significant white pixels in the pothole area
        region = mask[195:285, 260:380]
        assert region.sum() > 0, "Mask should detect the dark pothole region"


# ─────────────────────────────────────────────
#  Damage Extraction Tests
# ─────────────────────────────────────────────

class TestExtractDamages:
    def test_blank_has_few_damages(self, blank_road):
        gray, blurred = preprocess(blank_road)
        mask = build_damage_mask(gray, blurred)
        damages = extract_damages(mask, 480 * 640, min_area=1000)
        # Uniform image should produce little or no damage
        assert len(damages) <= 3

    def test_pothole_detected(self, pothole_image):
        gray, blurred = preprocess(pothole_image)
        mask = build_damage_mask(gray, blurred)
        damages = extract_damages(mask, 480 * 640, min_area=300)
        assert len(damages) >= 1

    def test_sorted_by_area(self, pothole_image):
        gray, blurred = preprocess(pothole_image)
        mask = build_damage_mask(gray, blurred)
        damages = extract_damages(mask, 480 * 640, min_area=100)
        if len(damages) >= 2:
            areas = [d.area for d in damages]
            assert areas == sorted(areas, reverse=True)

    def test_min_area_filter(self, pothole_image):
        gray, blurred = preprocess(pothole_image)
        mask = build_damage_mask(gray, blurred)
        damages_small = extract_damages(mask, 480 * 640, min_area=10)
        damages_large = extract_damages(mask, 480 * 640, min_area=5000)
        assert len(damages_small) >= len(damages_large)


# ─────────────────────────────────────────────
#  Severity & Type Classification
# ─────────────────────────────────────────────

class TestClassifiers:
    def test_severity_high(self):
        sev, conf = _classify_severity(10000, 50000)  # 20% of image
        assert sev == "High"
        assert 0.0 <= conf <= 1.0

    def test_severity_low(self):
        sev, conf = _classify_severity(100, 100000)   # tiny area
        assert sev == "Low"

    def test_severity_medium(self):
        sev, conf = _classify_severity(1000, 40000)   # ~2.5%
        assert sev == "Medium"

    def test_overall_severity_none(self):
        assert _overall_severity([]) == "None"

    def test_overall_severity_dominated_by_high(self):
        # One high damage should make overall = High
        cnt = np.array([[[0,0]],[[10,0]],[[10,10]],[[0,10]]], dtype=np.int32)
        dmg = Damage(cnt, (0,0,10,10), 100, "High", "Pothole", 0.8)
        assert _overall_severity([dmg]) == "High"


# ─────────────────────────────────────────────
#  Annotation Tests
# ─────────────────────────────────────────────

class TestAnnotate:
    def test_returns_same_shape(self, pothole_image):
        gray, blurred = preprocess(pothole_image)
        mask = build_damage_mask(gray, blurred)
        damages = extract_damages(mask, 480 * 640, min_area=200)
        annotated = annotate(pothole_image, damages)
        assert annotated.shape == pothole_image.shape

    def test_no_mutation_of_original(self, pothole_image):
        original_copy = pothole_image.copy()
        gray, blurred = preprocess(pothole_image)
        mask = build_damage_mask(gray, blurred)
        damages = extract_damages(mask, 480 * 640, min_area=200)
        annotate(pothole_image, damages)
        assert np.array_equal(pothole_image, original_copy)

    def test_empty_damages(self, blank_road):
        """Annotating with no damages should not raise an error."""
        result = annotate(blank_road, [])
        assert result is not None
