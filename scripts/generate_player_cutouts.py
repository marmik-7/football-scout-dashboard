"""
Offline generator for transparent RGBA WebP player cutouts in
app/assets/players/cutouts/ with metadata.json integration.

Usage (requires network once to download segmentation weights or rembg model):
    python scripts/generate_player_cutouts.py --limit 50
    python scripts/generate_player_cutouts.py --players "Florian Wirtz" "Erling Haaland"
    python scripts/generate_player_cutouts.py --all
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PORTRAITS_DIR = PROJECT_ROOT / "app" / "assets" / "players"
CUTOUTS_DIR = PORTRAITS_DIR / "cutouts"
METADATA_FILE = PORTRAITS_DIR / "metadata.json"


def _segment_person_torchvision(img: Image.Image):
    import torch
    from torchvision import transforms
    from torchvision.models.segmentation import DeepLabV3_ResNet50_Weights, deeplabv3_resnet50

    if not hasattr(_segment_person_torchvision, "_model"):
        weights = DeepLabV3_ResNet50_Weights.DEFAULT
        model = deeplabv3_resnet50(weights=weights).eval()
        _segment_person_torchvision._model = model
        _segment_person_torchvision._preprocess = weights.transforms()

    model = _segment_person_torchvision._model
    preprocess = _segment_person_torchvision._preprocess

    rgb = img.convert("RGB")
    inp = preprocess(rgb).unsqueeze(0)
    with torch.no_grad():
        out = model(inp)["out"][0]
    probs = torch.softmax(out, dim=0)
    # COCO/VOC class 15 == person
    person_prob = probs[15].cpu().numpy()
    mask_img = Image.fromarray((person_prob * 255.0).clip(0, 255).astype(np.uint8), mode="L")
    mask_img = mask_img.resize(rgb.size, Image.Resampling.BILINEAR)
    return mask_img


def _segment_person_rembg(img: Image.Image):
    from rembg import remove

    cut = remove(img.convert("RGBA"))
    return cut.split()[3]


def _extract_cutout(img_path: Path):
    import cv2

    with Image.open(img_path) as raw:
        rgb = raw.convert("RGB")

    try:
        alpha = _segment_person_rembg(rgb)
        alpha_arr = np.array(alpha, dtype=np.float32) / 255.0
    except ImportError:
        prob_img = _segment_person_torchvision(rgb)
        prob_arr = np.array(prob_img, dtype=np.float32) / 255.0

        # Strict threshold + erode BEFORE connected-components to break stray background bridges
        binary = (prob_arr >= 0.62).astype(np.uint8)
        kernel = np.ones((3, 3), np.uint8)
        binary = cv2.erode(binary, kernel, iterations=1)

        # Keep only the primary central player component (anchor to lower/center torso & face)
        num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(binary, connectivity=8)
        if num_labels > 1:
            h, w = binary.shape
            best_label = 0
            best_score = -1.0
            for lbl in range(1, num_labels):
                area = float(stats[lbl, cv2.CC_STAT_AREA])
                if area < 0.06 * w * h:
                    continue
                top_y = float(stats[lbl, cv2.CC_STAT_TOP])
                bot_y = top_y + float(stats[lbl, cv2.CC_STAT_HEIGHT])
                cx, _ = centroids[lbl]
                center_dist = abs(cx - w * 0.5) / max(1.0, w)
                # Prefer components extending into the lower half (torso) and centered horizontally
                torso_bonus = 1.4 if bot_y > h * 0.72 else 0.7
                score = area * torso_bonus * (1.25 - center_dist)
                if score > best_score:
                    best_score = score
                    best_label = lbl
            if best_label > 0:
                binary = (labels == best_label).astype(np.uint8)

        # Restore 1px shoulder/hair edge after isolated component filtering
        binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel, iterations=1)
        alpha_arr = binary.astype(np.float32)

    fg_ratio = float((alpha_arr > 0.5).mean())

    # Reject empty masks or full-frame crowd shots where cutout isn't clean
    if fg_ratio < 0.14 or fg_ratio > 0.84:
        return None

    # Soft 1px feather only along silhouette boundary, zeroing background RGB cleanly
    feathered = Image.fromarray((alpha_arr * 255.0).clip(0, 255).astype(np.uint8), mode="L").filter(
        ImageFilter.GaussianBlur(radius=0.9)
    )
    f_arr = np.array(feathered, dtype=np.uint8)
    f_arr[f_arr < 18] = 0

    rgb_arr = np.array(rgb, dtype=np.uint8)
    rgb_arr[f_arr == 0] = 0
    rgba = Image.fromarray(np.dstack([rgb_arr, f_arr]), mode="RGBA")
    return rgba


def main():
    parser = argparse.ArgumentParser(description="Generate transparent RGBA player cutouts.")
    parser.add_argument("--limit", type=int, default=25, help="Maximum portraits to process (default: 25)")
    parser.add_argument("--all", action="store_true", help="Process all verified portraits in metadata.json")
    parser.add_argument("--skip-existing", action="store_true", help="Skip players whose cutout WebP already exists")
    parser.add_argument("--top-minutes", action="store_true", help="Prioritize highest-minutes players from players_clustered.csv")
    parser.add_argument("--players", nargs="*", help="Specific player keys in metadata.json")
    args = parser.parse_args()

    if not METADATA_FILE.exists():
        raise FileNotFoundError(f"Missing {METADATA_FILE}")

    CUTOUTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(METADATA_FILE, "r", encoding="utf-8") as f:
        metadata = json.load(f)

    if args.players:
        keys = args.players
    elif args.top_minutes:
        import pandas as pd

        csv_path = PROJECT_ROOT / "data" / "processed" / "players_clustered.csv"
        df = pd.read_csv(csv_path)
        name_counts = df["Player"].value_counts()
        dup_names = set(name_counts[name_counts > 1].index)
        df["Player_Unique"] = df.apply(
            lambda r: f"{r['Player']} ({r['Squad']})" if r["Player"] in dup_names else r["Player"],
            axis=1,
        )
        ordered = []
        seen = set()
        for _, r in df.sort_values("Min", ascending=False).iterrows():
            for cand in (r["Player_Unique"], r["Player"]):
                if cand in metadata and cand not in seen:
                    ordered.append(cand)
                    seen.add(cand)
                    break
        for k in metadata:
            if k not in seen:
                ordered.append(k)
        keys = ordered
    else:
        keys = list(metadata.keys())

    if not args.all and not args.players:
        keys = keys[: max(1, args.limit)]

    created = 0
    skipped = 0
    for key in keys:
        rec = metadata.get(key)
        if not rec or not rec.get("filename"):
            continue
        src_path = PORTRAITS_DIR / rec["filename"]
        if not src_path.exists():
            continue

        cutout_name = f"{src_path.stem}.webp"
        out_path = CUTOUTS_DIR / cutout_name
        if args.skip_existing and out_path.exists():
            rec["cutout"] = cutout_name
            continue

        rgba = _extract_cutout(src_path)
        if rgba is None:
            if out_path.exists():
                out_path.unlink()
            rec.pop("cutout", None)
            skipped += 1
            continue

        rgba.save(out_path, format="WEBP", quality=92, method=6)
        rec["cutout"] = cutout_name
        created += 1

    with open(METADATA_FILE, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)

    print(f"Generated {created} cutouts in {CUTOUTS_DIR} ({skipped} skipped due to foreground ratio).")


if __name__ == "__main__":
    main()
