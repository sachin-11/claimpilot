"""Simulate a phone scan of a PDF page: slight rotation, blur, noise, low contrast."""

from __future__ import annotations

import random
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image, ImageEnhance, ImageFilter

DPI = 150


def render_page(pdf_path: Path, dpi: int = DPI) -> Image.Image:
    """Rasterise page 1 of a PDF."""
    with pymupdf.open(pdf_path) as doc:
        pix = doc[0].get_pixmap(dpi=dpi, alpha=False)
        return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def simulate_scan(image: Image.Image, rng: random.Random) -> Image.Image:
    angle = rng.choice([-1, 1]) * rng.uniform(0.8, 2.2)
    img = image.rotate(angle, resample=Image.BICUBIC, expand=True, fillcolor=(232, 230, 226))
    img = img.filter(ImageFilter.GaussianBlur(radius=rng.uniform(0.7, 1.3)))
    img = ImageEnhance.Contrast(img).enhance(rng.uniform(0.72, 0.85))
    img = ImageEnhance.Brightness(img).enhance(rng.uniform(0.92, 1.0))

    arr = np.asarray(img).astype(np.float32)
    np_rng = np.random.default_rng(rng.randint(0, 2**32 - 1))
    arr += np_rng.normal(0, rng.uniform(6, 12), arr.shape)  # sensor noise
    # soft shadow gradient across the page, like uneven lighting
    gradient = np.linspace(rng.uniform(0.9, 1.0), 1.0, arr.shape[1], dtype=np.float32)
    arr *= gradient[None, :, None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def scan_pdf(pdf_path: Path, out_path: Path, rng: random.Random) -> None:
    simulate_scan(render_page(pdf_path), rng).save(out_path, format="PNG")


# --------------------------------------------------------------------------- messy documents
# Three ways a paper bill reaches an insurer. `scan` is the mild one used for the golden claims.


def simulate_fax(image: Image.Image, rng: random.Random) -> Image.Image:
    """Low resolution, black and white only, faint or bleeding print, speckles, transport streaks."""
    np_rng = np.random.default_rng(rng.randint(0, 2**32 - 1))
    small = image.convert("L").resize(
        (int(image.width * 0.8), int(image.height * 0.8)), Image.Resampling.BILINEAR
    )
    small = small.rotate(rng.uniform(-1.2, 1.2), Image.Resampling.BICUBIC, fillcolor=255)
    arr = np.asarray(small).astype(np.float32) + np_rng.normal(0, 14, (small.height, small.width))
    arr = np.where(arr > rng.uniform(150, 185), 255, 0).astype(np.uint8)
    arr[np_rng.random(arr.shape) < 0.002] = 0
    for _ in range(rng.randint(1, 3)):  # a dirty roller leaves a thin line down the page
        arr[:, rng.randrange(arr.shape[1])] = 0
    return Image.fromarray(arr)


def _perspective(size: tuple[int, int], corners: list[tuple[float, float]]) -> list[float]:
    """Coefficients for Image.transform: output corner -> input corner."""
    w, h = size
    rows, rhs = [], []
    for (x, y), (u, v) in zip(corners, [(0, 0), (w, 0), (w, h), (0, h)], strict=True):
        rows += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        rhs += [u, v]
    return np.linalg.solve(np.array(rows, dtype=float), np.array(rhs, dtype=float)).tolist()


def simulate_photo(image: Image.Image, rng: random.Random) -> Image.Image:
    """Phone photo of a page on a desk: perspective, tilt, a hand's shadow, soft focus."""
    w, h = image.size
    corners = [
        (cx + rng.uniform(0.01, 0.05) * w * sx, cy + rng.uniform(0.01, 0.04) * h * sy)
        for cx, cy, sx, sy in [(0, 0, 1, 1), (w, 0, -1, 1), (w, h, -1, -1), (0, h, 1, -1)]
    ]
    desk = (92, 74, 58)
    img = image.transform(
        (w, h),
        Image.Transform.PERSPECTIVE,
        _perspective((w, h), corners),
        Image.Resampling.BICUBIC,
        fillcolor=desk,
    )
    img = img.rotate(rng.uniform(-3, 3), Image.Resampling.BICUBIC, expand=True, fillcolor=desk)
    img = img.filter(ImageFilter.GaussianBlur(radius=rng.uniform(0.6, 1.1)))
    arr = np.asarray(img).astype(np.float32)
    yy, xx = np.mgrid[0 : arr.shape[0], 0 : arr.shape[1]].astype(np.float32)
    light = 1.0 - rng.uniform(0.15, 0.35) * (xx / arr.shape[1])
    cx, cy = rng.uniform(0.2, 0.8) * arr.shape[1], rng.uniform(0.3, 0.9) * arr.shape[0]
    spread = 0.25 * arr.shape[1]
    light -= rng.uniform(0.2, 0.4) * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * spread**2))
    np_rng = np.random.default_rng(rng.randint(0, 2**32 - 1))
    arr = arr * light[..., None] + np_rng.normal(0, 5, arr.shape)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


MESSY = {"scan": simulate_scan, "fax": simulate_fax, "photo": simulate_photo}


def messy_copy(pdf_path: Path, folder: Path, kind: str, rng: random.Random) -> Path:
    """Write <name>_scanned.(png|jpg) next to the PDF. Fax pages compress well as 1-bit PNG."""
    img = MESSY[kind](render_page(pdf_path), rng)
    if kind == "fax":
        out = folder / f"{pdf_path.stem}_scanned.png"
        img.convert("1", dither=Image.Dither.NONE).save(out, optimize=True)
    else:
        out = folder / f"{pdf_path.stem}_scanned.jpg"
        img.save(out, quality=60)
    return out
