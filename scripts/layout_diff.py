#!/usr/bin/env python3
"""Numeric layout-diff harness: compare generated documents against genuine
references by measured geometry and ink density — no vision required.

For each pair (reference PDF, generated PDF) it reports:
  - per-page ink coverage (fraction of dark pixels) and its delta
  - ink-row profile: the y-positions of the top text bands / rules
  - text-line count and column x-offsets from `pdftotext -bbox`
  - an overall similarity score (0-1) blending profile correlation and
    line-position agreement

Usage:
  .venv/bin/python scripts/layout_diff.py REF.pdf GEN.pdf [--dpi 100]
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image


def _render(pdf: str, dpi: int, outdir: str) -> list[Image.Image]:
    prefix = str(Path(outdir) / Path(pdf).stem)
    subprocess.run(["pdftoppm", "-png", "-r", str(dpi), pdf, prefix],
                   check=True, capture_output=True)
    imgs = []
    for p in sorted(Path(outdir).glob(Path(pdf).stem + "*.png")):
        imgs.append(Image.open(p).convert("L"))
    return imgs


def _ink_profile(img: Image.Image) -> np.ndarray:
    """Row-wise ink density (fraction of dark pixels per pixel row)."""
    a = np.asarray(img, dtype=np.float32)
    dark = (a < 160).astype(np.float32)
    return dark.mean(axis=1)


def _ink_coverage(img: Image.Image) -> float:
    a = np.asarray(img, dtype=np.float32)
    return float((a < 160).mean())


def _profile_corr(a: np.ndarray, b: np.ndarray) -> float:
    n = min(len(a), len(b))
    if n == 0:
        return 0.0
    x, y = a[:n], b[:n]
    x = x - x.mean(); y = y - y.mean()
    denom = (np.linalg.norm(x) * np.linalg.norm(y))
    return float((x @ y) / denom) if denom else 0.0


def _band_positions(profile: np.ndarray, thresh: float = 0.02,
                    gap: int = 6) -> list[int]:
    """Y positions where ink bands start (text lines / rules)."""
    bands = []
    above = profile > thresh
    in_band = False
    gap_count = 0
    for i, flag in enumerate(above):
        if flag:
            if not in_band:
                bands.append(i)
                in_band = True
            gap_count = 0
        elif in_band:
            gap_count += 1
            if gap_count >= gap:
                in_band = False
    return bands


def _text_lines(pdf: str) -> list[tuple[float, float]]:
    """(x, y) top-left of each extracted text line via pdftotext -bbox."""
    out = subprocess.run(["pdftotext", "-bbox-layout", pdf, "-"],
                         capture_output=True, text=True).stdout
    lines = []
    for m in re.finditer(r'<line xMin="([\d.]+)" yMin="([\d.]+)"', out):
        lines.append((float(m.group(1)), float(m.group(2))))
    return lines


def _metrics(r_prof, g_img, g_pdf: str, ref_ink: float,
             ref_bands: list, ref_lines: int, ref_pages: int) -> dict:
    g_prof = _ink_profile(g_img)
    n = min(len(r_prof), len(g_prof))
    corr = _profile_corr(np.asarray(r_prof[:n], dtype=np.float32),
                         g_prof[:n])
    g_bands = _band_positions(g_prof)
    return {
        "ref_pages": ref_pages, "gen_pages": 1,
        "ref_ink": round(ref_ink, 4),
        "gen_ink": round(_ink_coverage(g_img), 4),
        "profile_corr": round(corr, 3),
        "ref_bands": len(ref_bands), "gen_bands": len(g_bands),
        "band_match": round(
            sum(1 for b in g_bands if any(abs(b - r) <= 12 for r in ref_bands))
            / max(1, len(g_bands)), 3),
        "ref_text_lines": ref_lines,
        "gen_text_lines": len(_text_lines(g_pdf)),
    }


def compare(ref_pdf: str, gen_pdf: str, dpi: int = 100) -> dict:
    with tempfile.TemporaryDirectory() as td:
        r_imgs = _render(ref_pdf, dpi, td)
        g_imgs = _render(gen_pdf, dpi, td)
    if not r_imgs or not g_imgs:
        raise SystemExit("could not render PDFs")
    r_prof = _ink_profile(r_imgs[0])
    return _metrics(r_prof, g_imgs[0], gen_pdf, _ink_coverage(r_imgs[0]),
                    _band_positions(r_prof), len(_text_lines(ref_pdf)),
                    len(r_imgs))


def compare_baseline(gen_pdf: str, ref_base: dict, dpi: int = 100) -> dict:
    """Compare a generated PDF against a stored reference profile (JSON baseline)."""
    with tempfile.TemporaryDirectory() as td:
        g_imgs = _render(gen_pdf, dpi, td)
    if not g_imgs:
        raise SystemExit("could not render PDF")
    return _metrics(ref_base["profile"], g_imgs[0], gen_pdf,
                    ref_base["ref_ink"], ref_base["bands"],
                    ref_base.get("text_lines", 0), 1)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dpi = 100
    for i, a in enumerate(sys.argv):
        if a == "--dpi" and i + 1 < len(sys.argv):
            dpi = int(sys.argv[i + 1])
    if len(args) < 2:
        print(__doc__)
        raise SystemExit(2)
    import json
    print(json.dumps(compare(args[0], args[1], dpi), indent=2))


if __name__ == "__main__":
    main()
