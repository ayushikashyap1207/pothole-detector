"""
report.py
---------
Generates a structured JSON + human-readable text report from DetectionResult.
"""

import json
import os
from datetime import datetime
from typing import List

from detector import DetectionResult, Damage


# ─────────────────────────────────────────────
#  Helpers
# ─────────────────────────────────────────────

def _damage_to_dict(d: Damage, idx: int) -> dict:
    x, y, w, h = d.bbox
    return {
        "id": idx,
        "type": d.damage_type,
        "severity": d.severity,
        "confidence": d.confidence,
        "area_px2": round(d.area, 1),
        "bounding_box": {"x": x, "y": y, "width": w, "height": h},
        "center": {"x": d.center[0], "y": d.center[1]},
    }


def _recommendation(severity: str) -> str:
    recs = {
        "High":   ("Immediate repair recommended. High-severity damage poses significant "
                   "risk to vehicles and pedestrians. Report to municipal road authority."),
        "Medium": ("Schedule repair within 1–2 weeks. Damage is progressing and may worsen "
                   "with rain or heavy traffic."),
        "Low":    ("Monitor the area. Minor damage detected — preventive maintenance "
                   "can avoid escalation."),
        "None":   "No significant road damage detected. Road surface appears acceptable.",
    }
    return recs.get(severity, "Severity unknown.")


# ─────────────────────────────────────────────
#  JSON Report
# ─────────────────────────────────────────────

def generate_json_report(result: DetectionResult, output_path: str) -> dict:
    """
    Write a machine-readable JSON report and return the dict.
    """
    report = {
        "report_generated_at": datetime.now().isoformat(),
        "source_image": os.path.basename(result.image_path),
        "summary": {
            "total_damage_regions": len(result.damages),
            "overall_severity": result.overall_severity,
            "damage_area_percent": result.total_damage_area_pct,
            "recommendation": _recommendation(result.overall_severity),
        },
        "damage_breakdown": {
            "High":   sum(1 for d in result.damages if d.severity == "High"),
            "Medium": sum(1 for d in result.damages if d.severity == "Medium"),
            "Low":    sum(1 for d in result.damages if d.severity == "Low"),
        },
        "type_breakdown": {
            "Pothole":        sum(1 for d in result.damages if d.damage_type == "Pothole"),
            "Crack":          sum(1 for d in result.damages if d.damage_type == "Crack"),
            "Surface Damage": sum(1 for d in result.damages if d.damage_type == "Surface Damage"),
        },
        "damages": [_damage_to_dict(d, i + 1) for i, d in enumerate(result.damages)],
        "processing_notes": result.processing_notes,
    }

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(report, f, indent=2)

    return report


# ─────────────────────────────────────────────
#  Text Report
# ─────────────────────────────────────────────

def generate_text_report(result: DetectionResult, output_path: str) -> str:
    """
    Write a human-readable plain-text report and return the string.
    """
    sep  = "=" * 60
    sep2 = "-" * 60

    lines = [
        sep,
        "        ROAD DAMAGE DETECTION REPORT",
        sep,
        f"  Generated : {datetime.now().strftime('%Y-%m-%d  %H:%M:%S')}",
        f"  Image     : {os.path.basename(result.image_path)}",
        sep2,
        "",
        "  SUMMARY",
        sep2,
        f"  Overall Severity    : {result.overall_severity}",
        f"  Total Damage Area   : {result.total_damage_area_pct:.2f}% of image",
        f"  Damage Regions Found: {len(result.damages)}",
        "",
        "  Breakdown by severity:",
        f"    High   : {sum(1 for d in result.damages if d.severity=='High')}",
        f"    Medium : {sum(1 for d in result.damages if d.severity=='Medium')}",
        f"    Low    : {sum(1 for d in result.damages if d.severity=='Low')}",
        "",
        "  Breakdown by type:",
        f"    Pothole        : {sum(1 for d in result.damages if d.damage_type=='Pothole')}",
        f"    Crack          : {sum(1 for d in result.damages if d.damage_type=='Crack')}",
        f"    Surface Damage : {sum(1 for d in result.damages if d.damage_type=='Surface Damage')}",
        "",
        sep2,
        "  RECOMMENDATION",
        sep2,
        "",
        f"  {_recommendation(result.overall_severity)}",
        "",
    ]

    if result.damages:
        lines += [sep2, "  INDIVIDUAL DAMAGE REGIONS", sep2, ""]
        for i, d in enumerate(result.damages, start=1):
            x, y, w, h = d.bbox
            lines += [
                f"  Region #{i}",
                f"    Type       : {d.damage_type}",
                f"    Severity   : {d.severity}",
                f"    Confidence : {d.confidence:.0%}",
                f"    Area       : {d.area:.0f} px²",
                f"    Location   : x={x}, y={y}  (w={w}, h={h})",
                "",
            ]

    lines += [
        sep2,
        "  PROCESSING NOTES",
        sep2,
    ]
    for note in result.processing_notes:
        lines.append(f"  • {note}")

    lines += ["", sep, "  END OF REPORT", sep]

    text = "\n".join(lines)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w") as f:
        f.write(text)

    return text
