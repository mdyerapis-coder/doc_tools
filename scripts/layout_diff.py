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
  .venv/bin/python scripts/layout_diff.py --save-baseline REF.pdf OUT.json [--dpi 100]
"""
import hashlib
import json
import math
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image

BASELINE_SCHEMA = 3
# Vertical profiles are resampled to this many points before correlation, so
# documents on different page sizes (A4 vs Letter) stay comparable.
PROFILE_POINTS = 600
# Bands match when within 1% of page height.
BAND_TOL_FRAC = 0.01


def _render(pdf: str, dpi: int, outdir: str) -> list[Image.Image]:
    """Render every page of *pdf* into its own subdirectory.

    Each PDF gets a fresh prefix directory so two files that share a stem
    (e.g. ref/statement.pdf and gen/statement.pdf) cannot overwrite or mix
    each other's pages.
    """
    sub = tempfile.mkdtemp(dir=outdir)
    prefix = str(Path(sub) / "page")
    # -cropbox: render the visible CropBox (some genuine statements carry a
    # wider MediaBox, e.g. Up/Bendigo 560x792 inside a 612x792 MediaBox).
    subprocess.run(["pdftoppm", "-png", "-r", str(dpi), "-cropbox", pdf, prefix],
                   check=True, capture_output=True)
    imgs = []
    for p in sorted(Path(sub).glob("page*.png")):
        img = Image.open(p)
        img.load()
        imgs.append(img.convert("L"))
    return imgs


def _ink_profile(img: Image.Image) -> np.ndarray:
    """Row-wise ink density (fraction of dark pixels per pixel row)."""
    a = np.asarray(img, dtype=np.float32)
    dark = (a < 160).astype(np.float32)
    return dark.mean(axis=1)


def _ink_coverage(img: Image.Image) -> float:
    a = np.asarray(img, dtype=np.float32)
    return float((a < 160).mean())


def _resample(profile: np.ndarray, n: int = PROFILE_POINTS) -> np.ndarray:
    """Resample a vertical profile to *n* points (page height normalised)."""
    arr = np.asarray(profile, dtype=np.float32)
    if arr.size == 0:
        return np.zeros(n, dtype=np.float32)
    if arr.size == n:
        return arr
    src = np.linspace(0.0, 1.0, arr.size, dtype=np.float32)
    dst = np.linspace(0.0, 1.0, n, dtype=np.float32)
    return np.interp(dst, src, arr).astype(np.float32)


def _profile_corr(a: np.ndarray, b: np.ndarray) -> float:
    x = _resample(a)
    y = _resample(b)
    x = x - x.mean()
    y = y - y.mean()
    denom = np.linalg.norm(x) * np.linalg.norm(y)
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


def _band_match(g_bands: list[int], g_h: int, r_bands: list[int],
                r_h: int) -> float:
    if not g_bands:
        return 0.0
    tol = max(0.004, BAND_TOL_FRAC)
    gf = [b / max(g_h, 1) for b in g_bands]
    rf = [b / max(r_h, 1) for b in r_bands]
    return round(sum(1 for b in gf if any(abs(b - r) <= tol for r in rf))
                 / len(gf), 3)


def _ink_closeness(gen_ink: float, ref_ink: float) -> float:
    """1.0 when ink coverage matches, decaying to 0 at a 3x ratio either way."""
    if ref_ink <= 0:
        return 0.0
    ratio = max(gen_ink / ref_ink, 1e-6)
    return max(0.0, 1.0 - abs(math.log(ratio)) / math.log(3.0))


def _metrics(r_prof, g_img, g_pdf: str, ref_ink: float,
             ref_bands: list, ref_lines: int, ref_pages: int,
             gen_pages: int = 1) -> dict:
    g_prof = _ink_profile(g_img)
    r_h, g_h = len(r_prof), len(g_prof)
    g_bands = _band_positions(g_prof)
    gen_ink = _ink_coverage(g_img)
    band_match = _band_match(g_bands, g_h, ref_bands, r_h)
    ink_ratio = gen_ink / max(ref_ink, 1e-6)
    # Overall structural score: band alignment dominates (0.6), ink density
    # closeness is a secondary sanity check on page "weight" (0.4).
    # Rationale: missing/misplaced sections (a band miss) matter more than a
    # slightly heavier or lighter page; ink alone can be matched by any dense
    # page, so it never dominates.
    score = 0.6 * band_match + 0.4 * _ink_closeness(gen_ink, ref_ink)
    return {
        "ref_pages": ref_pages, "gen_pages": gen_pages,
        "ref_ink": round(ref_ink, 4),
        "gen_ink": round(gen_ink, 4),
        "ink_ratio": round(ink_ratio, 3),
        "profile_corr": round(_profile_corr(np.asarray(r_prof, dtype=np.float32),
                                            g_prof), 3),
        "ref_bands": len(ref_bands), "gen_bands": len(g_bands),
        "band_match": band_match,
        "layout_score": round(score, 3),
        "ref_text_lines": ref_lines,
        "gen_text_lines": len(_text_lines(g_pdf)),
        "gen_page_size": [g_img.width, g_img.height],
    }


def compare(ref_pdf: str, gen_pdf: str, dpi: int = 100) -> dict:
    with tempfile.TemporaryDirectory() as td:
        r_imgs = _render(ref_pdf, dpi, td)
        g_imgs = _render(gen_pdf, dpi, td)
    if not r_imgs or not g_imgs:
        raise SystemExit("could not render PDFs")
    r_prof = _ink_profile(r_imgs[0])
    m = _metrics(r_prof, g_imgs[0], gen_pdf, _ink_coverage(r_imgs[0]),
                 _band_positions(r_prof), len(_text_lines(ref_pdf)),
                 len(r_imgs), gen_pages=len(g_imgs))
    m["ref_page_size"] = [r_imgs[0].width, r_imgs[0].height]
    return m


def _validate_baseline(ref_base: dict) -> None:
    if not isinstance(ref_base, dict):
        raise ValueError("baseline must be a JSON object")
    for key in ("profile", "ref_ink", "bands"):
        if key not in ref_base:
            raise ValueError(f"baseline missing key: {key}")
    if not ref_base["profile"]:
        raise ValueError("baseline profile is empty")


def compare_baseline(gen_pdf: str, ref_base: dict, dpi: int = 100) -> dict:
    """Compare a generated PDF against a stored reference profile (JSON baseline)."""
    _validate_baseline(ref_base)
    base_dpi = int(ref_base.get("dpi", dpi))
    with tempfile.TemporaryDirectory() as td:
        g_imgs = _render(gen_pdf, base_dpi, td)
    if not g_imgs:
        raise SystemExit("could not render PDF")
    return _metrics(ref_base["profile"], g_imgs[0], gen_pdf,
                    ref_base["ref_ink"], ref_base["bands"],
                    ref_base.get("text_lines", 0), 1, gen_pages=len(g_imgs))


def save_overlay(ref_base: dict, gen_pdf: str, out_png: str,
                 dpi: int = 100) -> dict:
    """Write a visual diff artifact: reference vs generated ink-profile chart.

    The left pane is the measured reference profile (blue), the right pane is
    the generated document's profile (red); both are page-height normalised so
    a human can eyeball where sections shifted. Returns the compare metrics.
    """
    from PIL import ImageDraw
    _validate_baseline(ref_base)
    base_dpi = int(ref_base.get("dpi", dpi))
    with tempfile.TemporaryDirectory() as td:
        imgs = _render(gen_pdf, base_dpi, td)
    if not imgs:
        raise SystemExit("could not render PDF")
    img = imgs[0]
    g_prof = _ink_profile(img)
    metrics = _metrics(ref_base["profile"], img, gen_pdf, ref_base["ref_ink"],
                       ref_base["bands"], ref_base.get("text_lines", 0), 1,
                       gen_pages=len(imgs))
    W, H, pad = 900, 420, 20
    canvas = Image.new("RGB", (W, H), "white")
    draw = ImageDraw.Draw(canvas)
    n = 420
    ref_pts = _resample(np.asarray(ref_base["profile"], dtype=np.float32), n)
    gen_pts = _resample(g_prof, n)
    scale = max(float(ref_pts.max()), float(gen_pts.max()), 1e-6)

    def _plot(pts, x0, colour, label):
        w = (W - 3 * pad) // 2
        h = H - 2 * pad - 20
        draw.text((x0, 6), label, fill="black")
        prev = None
        for i, v in enumerate(pts):
            x = x0 + int(i / (n - 1) * w)
            y = pad + 20 + h - int(min(1.0, v / scale) * h)
            if prev:
                draw.line((prev[0], prev[1], x, y), fill=colour)
            prev = (x, y)

    _plot(ref_pts, pad, (30, 90, 200), "reference profile (height-normalised)")
    _plot(gen_pts, 2 * pad + (W - 3 * pad) // 2, (200, 50, 40),
          "generated profile (height-normalised)")
    draw.text((pad, H - 18),
              f"band_match={metrics['band_match']} corr={metrics['profile_corr']} "
              f"ink_ratio={metrics['ink_ratio']} score={metrics['layout_score']}",
              fill="black")
    canvas.save(out_png)
    return metrics


def save_baseline(ref_pdf: str, out_path: str, dpi: int = 100,
                  source_url: str = "", thresholds: dict | None = None) -> dict:
    """Measure *ref_pdf* and write a schema-3 baseline JSON with provenance.

    Provenance is verifiable: the vendored reference PDF's sha256 is stored so
    ``check_baselines`` can confirm the baseline was measured from that exact
    file. Thresholds (if given) are stored with the baseline so review/tests
    do not hardcode hand-set numbers.
    """
    with tempfile.TemporaryDirectory() as td:
        imgs = _render(ref_pdf, dpi, td)
    if not imgs:
        raise SystemExit("could not render PDF")
    img = imgs[0]
    prof = _ink_profile(img)
    data = {
        "schema": BASELINE_SCHEMA,
        "source": Path(ref_pdf).name,
        "source_sha256": hashlib.sha256(Path(ref_pdf).read_bytes()).hexdigest(),
        "source_url": source_url,
        "created": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "dpi": dpi,
        "page_size": [img.width, img.height],
        "page_aspect": round(img.width / img.height, 4),
        "ref_ink": round(_ink_coverage(img), 4),
        "profile": [round(float(v), 5) for v in prof],
        "bands": _band_positions(prof),
        "text_lines": len(_text_lines(ref_pdf)),
    }
    if thresholds:
        data["thresholds"] = thresholds
    Path(out_path).write_text(json.dumps(data, indent=1) + "\n")
    return data


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dpi = 100
    for i, a in enumerate(sys.argv):
        if a == "--dpi" and i + 1 < len(sys.argv):
            dpi = int(sys.argv[i + 1])
    if "--save-baseline" in sys.argv:
        if len(args) < 2:
            print(__doc__)
            raise SystemExit(2)
        url = ""
        if "--source-url" in sys.argv:
            i = sys.argv.index("--source-url")
            url = sys.argv[i + 1] if i + 1 < len(sys.argv) else ""
        print(json.dumps(save_baseline(args[0], args[1], dpi, url), indent=2)[:400])
        return
    if len(args) < 2:
        print(__doc__)
        raise SystemExit(2)
    print(json.dumps(compare(args[0], args[1], dpi), indent=2))


if __name__ == "__main__":
    main()
