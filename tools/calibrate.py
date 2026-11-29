#!/usr/bin/env python3
"""Derive the detector thresholds from a set of labelled snapshots.

Images must be named ``<state>_<moment>_<whatever>.jpg`` where ``state`` is
``on`` (cover rolled out over the pool) or ``off`` (cover stored on the
roller), and ``moment`` is ``day`` or ``night``.  Example::

    on_day_01.jpg  off_day_01.jpg  on_night_01.jpg  off_night_01.jpg

Usage::

    python3 tools/calibrate.py calibration/rois.json calibration/samples/
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from custom_components.pool_cover.const import ROLE_ROLLER, ROLE_WATER
from custom_components.pool_cover.detector import (
    DetectorConfig,
    analyse,
    chromaticity_metric,
    decode,
)

SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def label_of(path: Path) -> tuple[str, str] | None:
    """Return the ``(state, moment)`` pair encoded in a file name."""
    parts = path.stem.lower().split("_")
    if len(parts) < 2 or parts[0] not in ("on", "off") or parts[1] not in ("day", "night"):
        return None
    return parts[0], parts[1]


def surface_pixels(path: Path, config: DetectorConfig, state: str) -> dict[str, np.ndarray]:
    """Return the metric values of the known cover and water surfaces.

    The labelling is what makes this possible: when the cover is rolled out the
    water region shows cover, and the roller region shows bare deck; when it is
    stored the opposite holds.
    """
    rgb = decode(path.read_bytes())
    height, width = rgb.shape[:2]
    out: dict[str, list[np.ndarray]] = defaultdict(list)

    for roi in config.rois:
        pixels = rgb[roi.mask(width, height)]
        luma = pixels.mean(axis=1)
        usable = (luma >= config.min_luma) & (luma <= config.max_luma)
        if not usable.any():
            continue
        metric = chromaticity_metric(pixels[usable])
        if roi.role == ROLE_WATER:
            out["cover" if state == "on" else "water"].append(metric)
        elif roi.role == ROLE_ROLLER:
            out["cover" if state == "off" else "deck"].append(metric)

    return {key: np.concatenate(values) for key, values in out.items()}


def best_threshold(cover: np.ndarray, water: np.ndarray) -> tuple[float, float]:
    """Return the threshold maximising balanced accuracy, and that accuracy."""
    candidates = np.linspace(-0.40, 0.40, 161)
    scores = [((cover > t).mean() + (water <= t).mean()) / 2.0 for t in candidates]
    index = int(np.argmax(scores))
    return float(candidates[index]), float(scores[index])


def describe(name: str, values: np.ndarray) -> None:
    """Print the distribution of a labelled pixel population."""
    q = np.percentile(values, [5, 25, 50, 75, 95])
    print(
        f"  {name:<6} n={len(values):8d}  p5={q[0]:+.3f} p25={q[1]:+.3f} "
        f"median={q[2]:+.3f} p75={q[3]:+.3f} p95={q[4]:+.3f}"
    )


def main(argv: list[str]) -> int:
    """Entry point."""
    if len(argv) < 3:
        print(__doc__)
        return 2

    config = DetectorConfig.from_dict(json.loads(Path(argv[1]).read_text()))
    images = sorted(p for p in Path(argv[2]).iterdir() if p.suffix.lower() in SUFFIXES)
    if not images:
        print(f"no image found in {argv[2]}")
        return 1

    populations: dict[str, dict[str, list[np.ndarray]]] = defaultdict(lambda: defaultdict(list))
    unlabelled: list[Path] = []

    for path in images:
        label = label_of(path)
        if label is None:
            unlabelled.append(path)
            continue
        state, moment = label
        for key, values in surface_pixels(path, config, state).items():
            populations[moment][key].append(values)
            populations["all"][key].append(values)

    if unlabelled:
        print("ignored, name does not follow <state>_<moment>_*:")
        for path in unlabelled:
            print(f"  {path.name}")
        print()

    for moment in ("day", "night", "all"):
        groups = populations.get(moment)
        if not groups or "cover" not in groups or "water" not in groups:
            continue
        merged = {k: np.concatenate(v) for k, v in groups.items()}
        print(f"[{moment}] chromaticity metric r - 2g + b")
        for key in ("water", "cover", "deck"):
            if key in merged:
                describe(key, merged[key])
        threshold, accuracy = best_threshold(merged["cover"], merged["water"])
        print(f"  -> metric_threshold = {threshold:+.3f}  (pixel accuracy {accuracy:.1%})\n")

    print("per image, using the current configuration:")
    for path in images:
        label = label_of(path)
        detection = analyse(path.read_bytes(), config)
        expected = {"on": True, "off": False}.get(label[0]) if label else None
        verdict = (
            "    " if expected is None else (" ok " if detection.deployed is expected else "FAIL")
        )
        print(
            f"  {verdict} {path.name:<28} score={detection.score:.3f} "
            f"deployed={detection.deployed}  {detection.reason}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
