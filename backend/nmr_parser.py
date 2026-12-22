"""Lightweight local parser for 1D NMR text/CSV/TSV and JCAMP-DX (.jdx/.dx) spectra."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

import numpy as np


NMR_PREVIEW_EXTENSIONS = {".csv", ".tsv", ".txt", ".jdx", ".dx"}


def is_nmr_previewable(filename: str) -> bool:
    return Path(filename).suffix.lower() in NMR_PREVIEW_EXTENSIONS


def _downsample_peak_preserving(ppm: np.ndarray, intensity: np.ndarray, max_points: int = 8000) -> tuple[np.ndarray, np.ndarray]:
    """Reduce point count while preserving sharp NMR peaks (bucket min + max)."""
    n = len(ppm)
    if n <= max_points:
        return ppm, intensity
    buckets = max_points // 2
    edges = np.linspace(0, n, buckets + 1, dtype=int)
    out_x = []
    out_y = []
    for i in range(buckets):
        start, end = edges[i], edges[i + 1]
        if end <= start:
            continue
        seg_x = ppm[start:end]
        seg_y = intensity[start:end]
        i_min = int(np.argmin(seg_y))
        i_max = int(np.argmax(seg_y))
        if i_min <= i_max:
            out_x.extend([seg_x[i_min], seg_x[i_max]])
            out_y.extend([seg_y[i_min], seg_y[i_max]])
        else:
            out_x.extend([seg_x[i_max], seg_x[i_min]])
            out_y.extend([seg_y[i_max], seg_y[i_min]])
    return np.asarray(out_x, dtype=float), np.asarray(out_y, dtype=float)


def _auto_pick_peaks(ppm: np.ndarray, intensity: np.ndarray, min_rel_height: float = 4.0) -> list[dict]:
    """Simple local-maxima peak picker on normalized 0..100 NMR intensities."""
    if len(ppm) < 3:
        return []
    peaks: list[dict] = []
    for i in range(1, len(intensity) - 1):
        val = intensity[i]
        if val >= min_rel_height and val >= intensity[i - 1] and val > intensity[i + 1]:
            peaks.append({"ppm": round(float(ppm[i]), 4), "intensity": round(float(val), 2)})
    # Keep peaks sorted by descending intensity up to 120 peaks, then order by ppm desc
    peaks.sort(key=lambda p: p["intensity"], reverse=True)
    peaks = peaks[:120]
    peaks.sort(key=lambda p: p["ppm"], reverse=True)
    return peaks


def _parse_jcamp_dx(text: str, default_title: str) -> tuple[dict, np.ndarray, np.ndarray]:
    meta: dict[str, Optional[str | float]] = {
        "title": default_title,
        "nucleus": "1H",
        "frequency_mhz": None,
        "solvent": "",
    }
    firstx: Optional[float] = None
    lastx: Optional[float] = None
    xfactor = 1.0
    yfactor = 1.0
    npoints: Optional[int] = None
    mode = ""
    xs: list[float] = []
    ys: list[float] = []
    data_rows_y: list[float] = []
    xy_data_first_x: Optional[float] = None

    num_re = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("##"):
            parts = line[2:].split("=", 1)
            key = parts[0].strip().upper()
            val = parts[1].strip() if len(parts) > 1 else ""

            if key == "END":
                break
            elif key == "TITLE":
                meta["title"] = val or default_title
                mode = ""
            elif key == ".OBSERVE NUCLEUS":
                meta["nucleus"] = val.replace("^", "") or "1H"
                mode = ""
            elif key == ".OBSERVE FREQUENCY":
                try:
                    meta["frequency_mhz"] = float(num_re.search(val).group(0))  # type: ignore[union-attr]
                except Exception:
                    pass
                mode = ""
            elif key == ".SOLVENT NAME":
                meta["solvent"] = val
                mode = ""
            elif key == "FIRSTX":
                try:
                    firstx = float(val)
                except ValueError:
                    pass
            elif key == "LASTX":
                try:
                    lastx = float(val)
                except ValueError:
                    pass
            elif key == "NPOINTS":
                try:
                    npoints = int(float(val))
                except ValueError:
                    pass
            elif key == "XFACTOR":
                try:
                    xfactor = float(val)
                except ValueError:
                    pass
            elif key == "YFACTOR":
                try:
                    yfactor = float(val)
                except ValueError:
                    pass
            elif key == "XYDATA":
                mode = "xydata"
            elif key == "XYPOINTS":
                mode = "xypoints"
            else:
                mode = ""
            continue

        nums = [float(v) for v in num_re.findall(line)]
        if not nums:
            continue

        if mode == "xypoints":
            for i in range(0, len(nums) - 1, 2):
                xs.append(nums[i] * xfactor)
                ys.append(nums[i + 1] * yfactor)
        elif mode == "xydata":
            if xy_data_first_x is None:
                xy_data_first_x = nums[0] * xfactor
            data_rows_y.extend([v * yfactor for v in nums[1:]])

    if mode == "xydata" or (not xs and data_rows_y):
        y_arr = np.asarray(data_rows_y, dtype=float)
        if firstx is not None and lastx is not None and len(y_arr) > 1:
            x_arr = np.linspace(firstx * xfactor, lastx * xfactor, len(y_arr))
        elif firstx is not None and lastx is not None and npoints and npoints > 1:
            x_arr = np.linspace(firstx * xfactor, lastx * xfactor, len(y_arr))
        else:
            start = xy_data_first_x if xy_data_first_x is not None else 10.0
            x_arr = np.linspace(start, 0.0, len(y_arr))
        return meta, x_arr, y_arr

    return meta, np.asarray(xs, dtype=float), np.asarray(ys, dtype=float)


def _parse_delimited_xy(text: str, default_title: str) -> tuple[dict, np.ndarray, np.ndarray]:
    meta: dict[str, Optional[str | float]] = {
        "title": default_title,
        "nucleus": "1H",
        "frequency_mhz": None,
        "solvent": "",
    }
    xs: list[float] = []
    ys: list[float] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("#"):
            low = line.lower()
            if "solvent" in low and ":" in line:
                meta["solvent"] = line.split(":", 1)[1].strip()
            elif "freq" in low and ":" in line:
                m = re.search(r"([0-9]+(?:\.[0-9]+)?)", line.split(":", 1)[1])
                if m:
                    meta["frequency_mhz"] = float(m.group(1))
            elif "nucleus" in low and ":" in line:
                meta["nucleus"] = line.split(":", 1)[1].strip()
            elif "title" in low and ":" in line:
                meta["title"] = line.split(":", 1)[1].strip()
            continue

        parts = re.split(r"[\s,;]+", line)
        if len(parts) < 2:
            continue
        try:
            x_val = float(parts[0])
            y_val = float(parts[1])
            xs.append(x_val)
            ys.append(y_val)
        except ValueError:
            continue

    return meta, np.asarray(xs, dtype=float), np.asarray(ys, dtype=float)


def parse_nmr_text(text: str, fmt: str = "csv", title: str = "NMR Spectrum") -> dict:
    """Parse NMR spectrum text into normalized descending-ppm JSON structure."""
    fmt_l = fmt.lower().lstrip(".")
    if fmt_l in ("jdx", "dx") or text.lstrip().startswith("##TITLE="):
        meta, ppm, intensity = _parse_jcamp_dx(text, title)
        detected_fmt = "jcamp-dx"
    else:
        meta, ppm, intensity = _parse_delimited_xy(text, title)
        detected_fmt = fmt_l or "csv"

    if len(ppm) < 2 or len(intensity) < 2:
        raise ValueError("No valid (ppm, intensity) data points found in NMR file.")

    # Convert Hz x-axis to ppm if clearly in Hz and frequency is known
    freq = meta.get("frequency_mhz")
    if isinstance(freq, (int, float)) and freq > 0 and (np.max(np.abs(ppm)) > 500):
        ppm = ppm / float(freq)

    # Sort descending ppm (standard NMR convention: left = high ppm, right = low ppm)
    order = np.argsort(ppm)[::-1]
    ppm = ppm[order]
    intensity = intensity[order]

    # Normalize baseline shift and scale max peak to 100
    y_min = float(np.min(intensity))
    y_max = float(np.max(intensity))
    span = y_max - y_min
    if span > 1e-12:
        norm_y = (intensity - y_min) / span * 100.0
    else:
        norm_y = np.zeros_like(intensity)

    # If baseline is slightly negative relative to median, shift median close to 0
    med = float(np.median(norm_y))
    if med < 15.0:
        norm_y = np.clip(norm_y - med, -5.0, 100.0)
        peak_max = float(np.max(norm_y))
        if peak_max > 1e-12:
            norm_y = norm_y / peak_max * 100.0

    ds_ppm, ds_y = _downsample_peak_preserving(ppm, norm_y, max_points=8000)
    peaks = _auto_pick_peaks(ds_ppm, ds_y, min_rel_height=4.0)

    return {
        "format": detected_fmt,
        "title": str(meta.get("title") or title),
        "nucleus": str(meta.get("nucleus") or "1H"),
        "frequency_mhz": float(freq) if isinstance(freq, (int, float)) else None,
        "solvent": str(meta.get("solvent") or ""),
        "ppm_min": round(float(np.min(ds_ppm)), 4),
        "ppm_max": round(float(np.max(ds_ppm)), 4),
        "point_count": int(len(ds_ppm)),
        "ppm": [round(float(v), 5) for v in ds_ppm],
        "intensity": [round(float(v), 3) for v in ds_y],
        "peaks": peaks,
    }


def parse_nmr_file(filepath: Path) -> dict:
    text = filepath.read_text(encoding="utf-8", errors="replace")
    return parse_nmr_text(text, fmt=filepath.suffix, title=filepath.stem)
