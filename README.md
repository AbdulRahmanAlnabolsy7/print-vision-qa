# Print Vision QA

A local computer vision prototype for checking raster artwork before printing. It inspects the source pixels and reports three common issues: insufficient resolution, mismatched aspect ratio, and likely soft edges. It does not modify files or send images anywhere.

## Run locally

Requires Python 3.10+ and Pillow.

```bash
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python generate_fixtures.py
python print_qa.py fixtures/sharp-poster.png
python print_qa.py fixtures/blurred-poster.png
python -m unittest -v
```

The generator draws original fictional poster art. Expected results: `sharp-poster.png` passes; `blurred-poster.png` flags edge sharpness at the same dimensions; `small-square.png` flags resolution and aspect ratio; flat art gets an inconclusive blur reading. The output is JSON and exit status is **0** (pass), **1** (review), or **2** (invalid input).

For other sizes:

```bash
python print_qa.py artwork.jpg --width-cm 65 --height-cm 160 --ppi 150
```

## How it works

- Reads the actual pixel dimensions after correcting EXIF orientation. Computes the limiting-axis pixels per inch from the requested dimensions; changing the embedded DPI tag alone cannot improve that number. The default target is 30 × 40 cm at nominal 300 PPI (rounded to 3,543 × 4,724 px).
- Measures relative aspect-ratio error and flags mismatches beyond a configurable tolerance (1% by default).
- Converts the image to grayscale, caps the analysis preview at a 768-pixel long edge, applies a four-neighbor discrete Laplacian, and computes the variance of its response. Low detail at a measurable contrast triggers review; very low contrast is explicitly inconclusive. Transparent files trigger review and are measured against a white background.
- Accepts single-frame JPEG, PNG, WebP, and TIFF up to 35 megapixels. The input path is never written to.

## Limitations

This is classical image processing, not a trained model. The default threshold was chosen using simple synthetic fixtures and is not calibrated for a printer or substrate. Noise and JPEG artifacts can inflate the sharpness score; naturally soft art can be flagged. Treat it as a screening aid and inspect the artwork at print size. It does not validate crop, bleed, perspective/skew, color profiles, color accuracy, physical defects, or whether higher pixel dimensions came from upscaling. No real customer images are bundled.
