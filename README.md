# 🕳️ Pothole & Road Damage Detector

A lightweight, **GPU-free** computer vision tool that automatically detects and classifies road damage (potholes, cracks, surface deterioration) in images and videos using classical OpenCV techniques — no deep learning required.

Built as a social-good CV project to help communities document and report road damage more systematically.

---

## 📸 What It Does

| Input | Output |
|-------|--------|
| Road photograph or video | Annotated image with colour-coded bounding boxes |
| — | Damage severity labels (High / Medium / Low) |
| — | Damage type labels (Pothole / Crack / Surface Damage) |
| — | JSON machine-readable report |
| — | Human-readable plain-text report |
| — | Binary damage mask image |

### Detection Pipeline

```
Image → CLAHE Equalisation → Gaussian Blur
      → Canny Edge Detection  ┐
      → Dark-Region Thresholding (Otsu) ┼─→ Combined Mask → Contour Extraction → Classification
      → Local Texture Variance ┘
```

---

## 🚀 Quick Start

### 1. Clone the repository

```bash
git clone https://github.com/<your-username>/pothole-detector.git
cd pothole-detector
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

> Requires Python 3.8+. No GPU needed.

### 3. Generate sample test images

```bash
python generate_samples.py
```

This creates five synthetic road images in `samples/`.

### 4. Run detection

```bash
# Single image
python main.py --input samples/sample_mixed.jpg

# All images in a folder
python main.py --input samples/ --output output/

# Video file
python main.py --input road_video.mp4 --video

# Headless (no GUI windows)
python main.py --input samples/ --no-display
```

---

## 📁 Project Structure

```
pothole-detector/
│
├── main.py                  # CLI entry point
├── generate_samples.py      # Synthetic test image generator
├── requirements.txt
│
├── src/
│   ├── detector.py          # Core CV pipeline
│   └── report.py            # JSON + text report generation
│
├── tests/
│   └── test_detector.py     # pytest unit tests
│
├── samples/                 # Test images (generated)
├── output/                  # Results saved here
└── docs/
    └── project_report.docx  # Full project report
```

---

## 🖥️ CLI Options

| Flag | Default | Description |
|------|---------|-------------|
| `--input` / `-i` | *(required)* | Image file, folder, or video path |
| `--output` / `-o` | `output/` | Directory to save results |
| `--video` / `-v` | false | Treat input as a video file |
| `--no-display` | false | Disable OpenCV GUI (headless mode) |
| `--min-area` | `500` | Minimum contour area in px² |
| `--frame-skip` | `5` | Process every Nth video frame |

---

## 📊 Output Files

For each processed image `road1.jpg`, the tool produces:

| File | Description |
|------|-------------|
| `road1_annotated.jpg` | Original image with coloured damage annotations |
| `road1_mask.jpg` | Binary damage mask |
| `road1_report.json` | Machine-readable structured report |
| `road1_report.txt` | Human-readable report with recommendation |

### Sample JSON Output

```json
{
  "report_generated_at": "2025-01-15T14:30:00",
  "source_image": "road1.jpg",
  "summary": {
    "total_damage_regions": 3,
    "overall_severity": "High",
    "damage_area_percent": 6.4,
    "recommendation": "Immediate repair recommended..."
  },
  "damage_breakdown": { "High": 1, "Medium": 1, "Low": 1 },
  "type_breakdown": { "Pothole": 1, "Crack": 1, "Surface Damage": 1 },
  "damages": [...]
}
```

---

## 🧪 Running Tests

```bash
pytest tests/ -v
```

---

## 🔬 CV Techniques Used

| Technique | Purpose |
|-----------|---------|
| CLAHE (Contrast Limited Adaptive Histogram Equalisation) | Handle varied lighting / shadows |
| Gaussian Blur | Reduce texture noise before edge detection |
| Canny Edge Detection | Detect boundaries of damage regions |
| Otsu Thresholding | Isolate dark pothole regions automatically |
| Morphological Operations (Open / Close / Dilate) | Clean up mask noise and fill gaps |
| Contour Detection (`findContours`) | Extract individual damage regions |
| Bounding Rect + Convex Hull | Shape-based type classification |
| Weighted Image Blending (`addWeighted`) | Semi-transparent overlay rendering |

---

## 🌍 Real-World Use

This tool can be integrated into a **citizen reporting workflow**:

1. Resident photographs a damaged road
2. Tool analyses the image and generates a severity report + JSON
3. JSON data is submitted to a municipal portal or GIS system
4. Road authority prioritises repairs based on severity

---

## 📋 Limitations

- Works best on clear daytime photographs taken from ~1–3m height
- Heavily shadowed or rain-wet roads may produce false positives
- Does not use GPS data — location tagging requires external integration
- Not a deep-learning model; complex damage patterns may be missed

---

## 📄 License

MIT License — free to use, modify, and distribute.

---

## 👤 Author

Developed as a Computer Vision course project — VIT Bhopal University.
