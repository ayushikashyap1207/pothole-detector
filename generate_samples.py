"""
generate_samples.py
--------------------
Generates synthetic road images with artificial potholes, cracks, and surface
damage for testing the detector without needing real photographs.

Run:
    python generate_samples.py
"""

import cv2
import numpy as np
import os
import random

OUTPUT_DIR = "samples"
os.makedirs(OUTPUT_DIR, exist_ok=True)

RNG = np.random.default_rng(42)


def road_base(h=480, w=640) -> np.ndarray:
    """Create a grey asphalt-like road texture."""
    base  = np.full((h, w, 3), 110, dtype=np.uint8)
    noise = RNG.integers(0, 30, (h, w, 3), dtype=np.uint8)
    road  = cv2.add(base, noise)
    # Subtle horizontal lane lines
    for y in [h // 2]:
        cv2.line(road, (0, y), (w, y), (200, 200, 200), 2)
    return road


def add_pothole(img, cx, cy, rx=40, ry=28, depth=60) -> None:
    """Draw an elliptical pothole."""
    cv2.ellipse(img, (cx, cy), (rx, ry), 0, 0, 360, (50 - depth // 3, 50 - depth // 3, 50 - depth // 3), -1)
    # Shadow / depth rim
    cv2.ellipse(img, (cx + 3, cy + 3), (rx, ry), 0, 0, 360, (30, 30, 30), 3)


def add_crack(img, x1, y1, x2, y2, width=2, jitter=6) -> None:
    """Draw a jagged crack between two points."""
    pts = [(x1, y1)]
    steps = 12
    for i in range(1, steps):
        t  = i / steps
        mx = int(x1 + (x2 - x1) * t + random.randint(-jitter, jitter))
        my = int(y1 + (y2 - y1) * t + random.randint(-jitter, jitter))
        pts.append((mx, my))
    pts.append((x2, y2))
    for i in range(len(pts) - 1):
        cv2.line(img, pts[i], pts[i + 1], (40, 40, 40), width)


def add_surface_damage(img, cx, cy, radius=60) -> None:
    """Draw a rough, broken surface patch."""
    for _ in range(25):
        px = cx + random.randint(-radius, radius)
        py = cy + random.randint(-radius, radius)
        r  = random.randint(5, 20)
        cv2.circle(img, (px, py), r, (70, 70, 70), -1)
    cv2.circle(img, (cx, cy), radius, (50, 50, 50), 2)


# ─── Sample 1: Multiple potholes ───────────────────────────────────────────
img1 = road_base()
add_pothole(img1, 160, 240, 50, 35)
add_pothole(img1, 400, 150, 35, 25)
add_pothole(img1, 500, 340, 55, 40)
cv2.imwrite(os.path.join(OUTPUT_DIR, "sample_potholes.jpg"), img1)
print("✓ sample_potholes.jpg")

# ─── Sample 2: Cracks ──────────────────────────────────────────────────────
img2 = road_base()
add_crack(img2, 50,  100, 300, 380, width=3)
add_crack(img2, 400,  50, 600, 200, width=2)
add_crack(img2, 200, 300, 550, 400, width=2, jitter=4)
cv2.imwrite(os.path.join(OUTPUT_DIR, "sample_cracks.jpg"), img2)
print("✓ sample_cracks.jpg")

# ─── Sample 3: Surface damage ──────────────────────────────────────────────
img3 = road_base()
add_surface_damage(img3, 200, 240, 80)
add_surface_damage(img3, 460, 180, 60)
cv2.imwrite(os.path.join(OUTPUT_DIR, "sample_surface.jpg"), img3)
print("✓ sample_surface.jpg")

# ─── Sample 4: Mixed damage (worst case) ──────────────────────────────────
img4 = road_base()
add_pothole(img4, 150, 200, 45, 30)
add_pothole(img4, 480, 300, 60, 42)
add_crack(img4, 0,   380, 640, 420, width=3, jitter=8)
add_crack(img4, 200, 50,  400, 350, width=2)
add_surface_damage(img4, 320, 160, 70)
cv2.imwrite(os.path.join(OUTPUT_DIR, "sample_mixed.jpg"), img4)
print("✓ sample_mixed.jpg")

# ─── Sample 5: Good road (control) ────────────────────────────────────────
img5 = road_base()
cv2.imwrite(os.path.join(OUTPUT_DIR, "sample_good_road.jpg"), img5)
print("✓ sample_good_road.jpg")

print(f"\nAll samples saved to '{OUTPUT_DIR}/'")
