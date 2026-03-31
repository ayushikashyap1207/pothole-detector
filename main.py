

import argparse
import os
import sys

# Allow running from project root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

import cv2

from detector import detect, detect_from_array
from report  import generate_json_report, generate_text_report


# ─────────────────────────────────────────────
#  Constants
# ─────────────────────────────────────────────

SUPPORTED_IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".webp"}
SUPPORTED_VID_EXTS = {".mp4", ".avi", ".mov", ".mkv"}


# ─────────────────────────────────────────────
#  Image Processing
# ─────────────────────────────────────────────

def process_image(image_path: str, output_dir: str, display: bool,
                  min_area: int) -> None:
    """Run detection on a single image and save outputs."""
    print(f"\n[→] Processing: {image_path}")
    result = detect(image_path, min_area=min_area)

    base = os.path.splitext(os.path.basename(image_path))[0]
    os.makedirs(output_dir, exist_ok=True)

    # Save annotated image
    ann_path  = os.path.join(output_dir, f"{base}_annotated.jpg")
    mask_path = os.path.join(output_dir, f"{base}_mask.jpg")
    json_path = os.path.join(output_dir, f"{base}_report.json")
    txt_path  = os.path.join(output_dir, f"{base}_report.txt")

    cv2.imwrite(ann_path,  result.annotated_image)
    cv2.imwrite(mask_path, result.damage_mask)
    generate_json_report(result, json_path)
    text = generate_text_report(result, txt_path)

    # Console summary
    print(text)
    print(f"[✓] Saved: {ann_path}")
    print(f"[✓] Saved: {mask_path}")
    print(f"[✓] Saved: {json_path}")
    print(f"[✓] Saved: {txt_path}")

    if display:
        _show_result(result.original_image, result.annotated_image,
                     result.damage_mask, base)


def _show_result(original, annotated, mask, title: str) -> None:
    """Display results in OpenCV windows (press any key to continue)."""
    # Resize for display if image is large
    max_w = 800
    h, w  = annotated.shape[:2]
    if w > max_w:
        scale    = max_w / w
        new_size = (max_w, int(h * scale))
        original = cv2.resize(original, new_size)
        annotated = cv2.resize(annotated, new_size)
        mask_rgb  = cv2.resize(cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR), new_size)
    else:
        mask_rgb = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)

    combined = cv2.hconcat([original, annotated, mask_rgb])
    cv2.imshow(f"Original | Annotated | Mask — {title}", combined)
    cv2.waitKey(0)
    cv2.destroyAllWindows()


# ─────────────────────────────────────────────
#  Video Processing
# ─────────────────────────────────────────────

def process_video(video_path: str, output_dir: str, display: bool,
                  min_area: int, frame_skip: int = 5) -> None:
    """
    Run frame-by-frame detection on a video.
    Saves an annotated video and a per-frame JSON summary.
    """
    print(f"\n[→] Processing video: {video_path}")
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"[✗] Cannot open video: {video_path}")
        return

    fps    = cap.get(cv2.CAP_PROP_FPS) or 25
    width  = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total  = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    base      = os.path.splitext(os.path.basename(video_path))[0]
    os.makedirs(output_dir, exist_ok=True)
    out_path  = os.path.join(output_dir, f"{base}_annotated.mp4")
    fourcc    = cv2.VideoWriter_fourcc(*"mp4v")
    writer    = cv2.VideoWriter(out_path, fourcc, fps / frame_skip,
                                 (width, height))

    frame_idx = 0
    summaries = []

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        if frame_idx % frame_skip == 0:
            result = detect_from_array(frame, min_area=min_area)
            writer.write(result.annotated_image)
            summaries.append({
                "frame": frame_idx,
                "damages": len(result.damages),
                "severity": result.overall_severity,
                "damage_pct": result.total_damage_area_pct,
            })

            pct = int(frame_idx / total * 100) if total > 0 else 0
            print(f"\r  Frame {frame_idx}/{total} ({pct}%)  "
                  f"— {len(result.damages)} regions  [{result.overall_severity}]",
                  end="", flush=True)

            if display:
                cv2.imshow("Road Damage Detection", result.annotated_image)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break

        frame_idx += 1

    cap.release()
    writer.release()
    if display:
        cv2.destroyAllWindows()

    # Save summary JSON
    import json
    summary_path = os.path.join(output_dir, f"{base}_video_summary.json")
    with open(summary_path, "w") as f:
        json.dump({"source": video_path, "frames": summaries}, f, indent=2)

    print(f"\n[✓] Video saved : {out_path}")
    print(f"[✓] Summary     : {summary_path}")


# ─────────────────────────────────────────────
#  CLI Argument Parser
# ─────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Pothole & Road Damage Detector — OpenCV-based CV tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--input",  "-i", required=True,
                   help="Path to image file, image folder, or video file.")
    p.add_argument("--output", "-o", default="output",
                   help="Directory to save results (default: ./output).")
    p.add_argument("--video",  "-v", action="store_true",
                   help="Treat --input as a video file.")
    p.add_argument("--no-display", action="store_true",
                   help="Disable OpenCV GUI windows (headless / server mode).")
    p.add_argument("--min-area", type=int, default=500,
                   help="Minimum contour area in px² to count as damage (default: 500).")
    p.add_argument("--frame-skip", type=int, default=5,
                   help="Process every Nth video frame (default: 5).")
    return p


# ─────────────────────────────────────────────
#  Entry Point
# ─────────────────────────────────────────────

def main():
    parser = build_parser()
    args   = parser.parse_args()

    display = not args.no_display

    # ── Video mode ──
    if args.video:
        if not os.path.isfile(args.input):
            parser.error(f"Video file not found: {args.input}")
        process_video(args.input, args.output, display,
                      args.min_area, args.frame_skip)
        return

    # ── Single file ──
    if os.path.isfile(args.input):
        ext = os.path.splitext(args.input)[1].lower()
        if ext in SUPPORTED_IMG_EXTS:
            process_image(args.input, args.output, display, args.min_area)
        elif ext in SUPPORTED_VID_EXTS:
            process_video(args.input, args.output, display,
                          args.min_area, args.frame_skip)
        else:
            parser.error(f"Unsupported file type: {ext}")
        return

    # ── Folder mode ──
    if os.path.isdir(args.input):
        images = [
            os.path.join(args.input, f)
            for f in sorted(os.listdir(args.input))
            if os.path.splitext(f)[1].lower() in SUPPORTED_IMG_EXTS
        ]
        if not images:
            print(f"[!] No supported images found in: {args.input}")
            sys.exit(1)
        print(f"[i] Found {len(images)} image(s) in {args.input}")
        for img_path in images:
            process_image(img_path, args.output, display, args.min_area)
        return

    parser.error(f"Input path not found: {args.input}")


if __name__ == "__main__":
    main()
