"""Local, non-destructive print-readiness checks for raster artwork."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from statistics import pvariance

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_PIXELS = 35_000_000
MAX_SAMPLE_SIDE = 768
ALLOWED_FORMATS = {"JPEG", "PNG", "TIFF", "WEBP"}
Image.MAX_IMAGE_PIXELS = MAX_PIXELS


def blur_measure(image: Image.Image) -> tuple[float, float]:
    """Return (variance of Laplacian, grayscale standard deviation)."""
    sample = ImageOps.grayscale(image)
    sample.thumbnail((MAX_SAMPLE_SIDE, MAX_SAMPLE_SIDE), Image.Resampling.LANCZOS)
    w, h = sample.size
    if w < 3 or h < 3:
        return 0.0, 0.0
    px = sample.tobytes()
    responses = (
        4 * px[i] - px[i - 1] - px[i + 1] - px[i - w] - px[i + w]
        for row in range(1, h - 1)
        for i in range(row * w + 1, (row + 1) * w - 1)
    )
    return pvariance(responses), math.sqrt(pvariance(px))


def inspect(
    path: Path, width_cm: float = 30, height_cm: float = 40,
    ppi_target: float = 300, ratio_tolerance: float = 0.01,
    blur_threshold: float = 45,
) -> dict:
    values = width_cm, height_cm, ppi_target, ratio_tolerance, blur_threshold
    if not all(math.isfinite(v) for v in values):
        raise ValueError("Settings must be finite numbers.")
    if width_cm <= 0 or height_cm <= 0 or ppi_target <= 0:
        raise ValueError("Print dimensions and target PPI must be positive.")
    if not 0 <= ratio_tolerance < 1 or blur_threshold < 0:
        raise ValueError("Ratio tolerance must be in [0, 1) and blur threshold nonnegative.")

    with Image.open(path) as opened:
        if opened.format not in ALLOWED_FORMATS:
            raise ValueError("Use a JPEG, PNG, TIFF, or WebP raster file.")
        if opened.width * opened.height > MAX_PIXELS:
            raise ValueError("Image exceeds the 35 megapixel limit.")
        if getattr(opened, "n_frames", 1) != 1:
            raise ValueError("Multi-frame files are not supported.")
        image = ImageOps.exif_transpose(opened)
        w, h = image.size
        has_transparency = (
            "A" in image.getbands() or "transparency" in image.info
        )
        if has_transparency:
            # Alpha is visually meaningful. Analyze the image on white paper.
            rgba = image.convert("RGBA")
            image = Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba)
        sharpness, contrast = blur_measure(image)

    min_w = round(ppi_target * width_cm / 2.54)
    min_h = round(ppi_target * height_cm / 2.54)
    effective_ppi = min(w * 2.54 / width_cm, h * 2.54 / height_cm)
    ratio_error = abs((w / h) / (width_cm / height_cm) - 1)
    geometry_ok = w >= min_w and h >= min_h and ratio_error <= ratio_tolerance
    if contrast < 8:
        blur = "inconclusive"
    else:
        blur = "review" if sharpness < blur_threshold else "pass"
    reasons = []
    if w < min_w or h < min_h:
        reasons.append("below_target_resolution")
    if ratio_error > ratio_tolerance:
        reasons.append("aspect_ratio_mismatch")
    if blur == "inconclusive":
        reasons.append("low_contrast_blur_inconclusive")
    if blur == "review":
        reasons.append("low_edge_sharpness_review")
    if has_transparency:
        reasons.append("transparency_present")
    return {
        "file": path.name,
        "status": "pass" if geometry_ok and blur == "pass" and not has_transparency else "review",
        "pixels": {"width": w, "height": h},
        "target": {"width_cm": width_cm, "height_cm": height_cm, "ppi": ppi_target,
                   "nominal_minimum_pixels": {"width": min_w, "height": min_h}},
        "effective_ppi": round(effective_ppi, 2),
        "aspect_ratio_error_pct": round(ratio_error * 100, 3),
        "blur": {"status": blur, "laplacian_variance": round(sharpness, 2),
                 "grayscale_stddev": round(contrast, 2), "threshold": blur_threshold},
        "review_reasons": reasons,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--width-cm", type=float, default=30)
    parser.add_argument("--height-cm", type=float, default=40)
    parser.add_argument("--ppi", type=float, default=300)
    parser.add_argument("--ratio-tolerance", type=float, default=0.01,
                        help="fraction; default 0.01 means 1%%")
    parser.add_argument("--blur-threshold", type=float, default=45)
    args = parser.parse_args(argv)
    try:
        result = inspect(args.image, args.width_cm, args.height_cm,
                         args.ppi, args.ratio_tolerance, args.blur_threshold)
    except (ValueError, UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
        print(f"Print Vision QA: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    return 0 if result["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
