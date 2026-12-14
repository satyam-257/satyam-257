"""Turn a photo into the grayscale cutout that render_profile.py turns into ASCII.

Usage: python scripts/prep_portrait.py work/avatar.png work/source-prepped.png

GitHub avatars usually sit on a flat backdrop, so instead of a segmentation
model we knock out every region of backdrop colour that touches the border,
keep the largest remaining blob and fill its holes. Pixels outside the
silhouette become pure black, which the ASCII ramp renders as spaces. For a
busier photo, swap in `rembg` (u2net_human_seg) as the original profile art
does and write the same grayscale PNG here.
"""
import sys

import numpy as np
from PIL import Image, ImageOps
from scipy import ndimage as ndi

SRC = sys.argv[1] if len(sys.argv) > 1 else "work/avatar.png"
OUT = sys.argv[2] if len(sys.argv) > 2 else "work/source-prepped.png"
TOLERANCE = int(sys.argv[3]) if len(sys.argv) > 3 else 30  # backdrop colour spread
PAD = 12


def backdrop_mask(arr, tol):
    """True where a pixel is close to the border colour and reachable from it."""
    border = np.concatenate([arr[0], arr[-1], arr[:, 0], arr[:, -1]])
    bg = np.median(border.reshape(-1, arr.shape[2]), axis=0)
    near = np.abs(arr - bg).max(axis=2) < tol
    lab, _ = ndi.label(near)
    edge_ids = set(lab[0]) | set(lab[-1]) | set(lab[:, 0]) | set(lab[:, -1])
    edge_ids.discard(0)
    return np.isin(lab, list(edge_ids))


def main():
    img = Image.open(SRC).convert("RGB")
    arr = np.asarray(img).astype(np.int16)

    fg = ~backdrop_mask(arr, TOLERANCE)
    fg = ndi.binary_closing(fg, np.ones((7, 7)))
    fg = ndi.binary_fill_holes(fg)
    fg = ndi.binary_opening(fg, np.ones((5, 5)))

    # Keep only the subject: largest connected blob.
    lab, n = ndi.label(fg)
    if n == 0:
        raise SystemExit("nothing left after background removal")
    sizes = ndi.sum(fg, lab, range(1, n + 1))
    fg = lab == (1 + int(np.argmax(sizes)))
    fg = ndi.binary_fill_holes(fg)

    gray = np.asarray(ImageOps.autocontrast(ImageOps.grayscale(img))).astype(np.float32) / 255.0
    out = (gray * fg * 255).astype(np.uint8)

    ys, xs = np.where(fg)
    y0, y1 = max(int(ys.min()) - PAD, 0), min(int(ys.max()) + PAD, out.shape[0])
    x0, x1 = max(int(xs.min()) - PAD, 0), min(int(xs.max()) + PAD, out.shape[1])
    out = out[y0:y1, x0:x1]
    Image.fromarray(out).save(OUT)
    print("wrote", OUT, out.shape, "bbox", x0, x1, y0, y1,
          "coverage", round(float(fg.mean()), 3))


if __name__ == "__main__":
    main()
