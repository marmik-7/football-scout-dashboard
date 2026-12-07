"""
Compute face-region focal coordinates (focal_x, focal_y in 0..100%) and
aspect metadata for all cached player portraits in app/assets/players/metadata.json.
Uses Pillow YCbCr skin-chroma likelihood combined with an upper-body spatial prior.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PORTRAITS_DIR = PROJECT_ROOT / "app" / "assets" / "players"
METADATA_FILE = PORTRAITS_DIR / "metadata.json"


def _compute_focal_point(img_path: Path):
    with Image.open(img_path) as pil_img:
        w, h = pil_img.size
        ycbcr = np.array(pil_img.convert("YCbCr"), dtype=np.float32)

    cb = ycbcr[:, :, 1]
    cr = ycbcr[:, :, 2]
    skin = ((cr >= 133.0) & (cr <= 175.0) & (cb >= 75.0) & (cb <= 128.0)).astype(np.float32)

    yy, xx = np.mgrid[0:h, 0:w]
    prior = np.exp(-((yy / max(1, h) - 0.25) ** 2) / (2.0 * 0.18 ** 2) - ((xx / max(1, w) - 0.5) ** 2) / (2.0 * 0.28 ** 2))
    score = skin * prior

    if float(score.sum()) > 15.0:
        cx_pct = int(round(float((xx * score).sum() / score.sum()) / max(1, w) * 100.0))
        cy_pct = int(round(float((yy * score).sum() / score.sum()) / max(1, h) * 100.0))
        # Slight upward bias to keep crown/hair inside 4:5 cover framing
        return (
            w,
            h,
            max(18, min(82, cx_pct)),
            max(10, min(48, cy_pct - 4)),
            True,
        )

    default_y = 24 if w > h else 16
    return w, h, 50, default_y, False


def main():
    if not METADATA_FILE.exists():
        raise FileNotFoundError(f"Missing {METADATA_FILE}")

    with open(METADATA_FILE, "r", encoding="utf-8") as f:
        metadata = json.load(f)

    detected = 0
    processed = 0
    missing = 0

    for _, rec in metadata.items():
        fname = rec.get("filename")
        if not fname:
            continue
        img_path = PORTRAITS_DIR / fname
        if not img_path.exists():
            missing += 1
            continue

        w, h, fx, fy, found_region = _compute_focal_point(img_path)
        rec["width"] = w
        rec["height"] = h
        rec["aspect_ratio"] = round(w / max(1, h), 3)
        rec["focal_x"] = fx
        rec["focal_y"] = fy
        rec["face_detected"] = found_region
        processed += 1
        if found_region:
            detected += 1

    with open(METADATA_FILE, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)

    print(
        f"Processed {processed} portraits ({detected} focal regions computed, "
        f"{processed - detected} aspect-heuristic fallbacks, {missing} missing files)."
    )


if __name__ == "__main__":
    main()
