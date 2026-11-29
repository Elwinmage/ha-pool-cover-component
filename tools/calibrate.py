#!/usr/bin/env python3
"""Learn the two reference colours of the detector from labelled snapshots.

Images must be named ``<state>_<moment>_<whatever>.jpg`` where ``state`` is
``on`` (cover rolled out over the pool) or ``off`` (cover stored away), and
``moment`` is ``day`` or ``night``.  Example::

    on_day_01.jpg  off_day_01.jpg  on_night_01.jpg  off_night_01.jpg

Water samples are taken from the ``water`` regions of the ``off`` images, cover
samples from the ``water`` regions of the ``on`` images.  As long as no ``on``
image exists, any ``cover_sample`` region of the ``off`` images is used instead
to bootstrap the model -- useful to get started, but a cover seen rolled up is
not lit like a cover lying flat, so replace it as soon as you can.

Usage::

    python3 tools/calibrate.py calibration/detector.json calibration/samples/
    python3 tools/calibrate.py calibration/detector.json calibration/samples/ --write
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from custom_components.pool_cover.const import ROLE_COVER_SAMPLE, ROLE_WATER
from custom_components.pool_cover.detector import (
    ColourModel,
    DetectorConfig,
    analyse,
    chromaticity,
    decode,
    usable_pixels,
)

SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def label_of(path: Path) -> tuple[str, str] | None:
    """Return the ``(state, moment)`` pair encoded in a file name."""
    parts = path.stem.lower().split("_")
    if len(parts) < 2 or parts[0] not in ("on", "off") or parts[1] not in ("day", "night"):
        return None
    return parts[0], parts[1]


def samples_of(path: Path, config: DetectorConfig, state: str) -> dict[str, list[np.ndarray]]:
    """Return the labelled chromaticity samples carried by one image."""
    rgb = decode(path.read_bytes())
    out: dict[str, list[np.ndarray]] = defaultdict(list)
    for roi in config.rois:
        valid, _ = usable_pixels(rgb, roi, config)
        if len(valid) == 0:
            continue
        chroma = chromaticity(valid)
        if roi.role == ROLE_WATER:
            out["cover" if state == "on" else "water"].append(chroma)
        elif roi.role == ROLE_COVER_SAMPLE:
            out["bootstrap"].append(chroma)
    return out


def describe(name: str, values: np.ndarray) -> None:
    """Print the centroid and the spread of a labelled sample population."""
    centre = np.median(values, axis=0)
    spread = np.linalg.norm(values - centre, axis=1)
    print(
        f"  {name:<10} n={len(values):8d}  centroid=({centre[0]:.4f}, {centre[1]:.4f})  "
        f"spread p50={np.percentile(spread, 50):.4f} p97.5={np.percentile(spread, 97.5):.4f}"
    )


def main(argv: list[str]) -> int:
    """Entry point."""
    if len(argv) < 3:
        print(__doc__)
        return 2

    config_path = Path(argv[1])
    config = DetectorConfig.from_dict(json.loads(config_path.read_text()))
    images = sorted(p for p in Path(argv[2]).iterdir() if p.suffix.lower() in SUFFIXES)
    if not images:
        print(f"no image found in {argv[2]}")
        return 1

    pools: dict[str, list[np.ndarray]] = defaultdict(list)
    unlabelled: list[Path] = []
    for path in images:
        label = label_of(path)
        if label is None:
            unlabelled.append(path)
            continue
        for key, values in samples_of(path, config, label[0]).items():
            pools[key].extend(values)

    if unlabelled:
        print("ignored, name does not follow <state>_<moment>_*:")
        for path in unlabelled:
            print(f"  {path.name}")
        print()

    merged = {key: np.concatenate(values) for key, values in pools.items()}
    if "water" not in merged:
        print("no 'off' image: cannot learn what bare water looks like")
        return 1

    cover_key = "cover" if "cover" in merged else "bootstrap"
    if cover_key not in merged:
        print("no 'on' image and no cover_sample region: cannot learn the cover colour")
        return 1
    if cover_key == "bootstrap":
        print("warning: no 'on' image, learning the cover from the cover_sample region\n")

    print("learned samples in the (r, g) chromaticity plane")
    describe("water", merged["water"])
    describe(cover_key, merged[cover_key])

    model = ColourModel.from_samples(merged["water"], merged[cover_key])
    print(f"\n  separation = {model.separation:.4f}")
    print(f"  reject_distance = {model.reject_distance:.4f}")
    if model.separation < 2 * model.reject_distance:
        print("  warning: the two references are close compared to their own spread")

    tuned = DetectorConfig.from_dict({**config.as_dict(), "model": model.as_dict()})
    print("\nper image, using the learned model:")
    failures = 0
    for path in images:
        label = label_of(path)
        detection = analyse(path.read_bytes(), tuned)
        expected = {"on": True, "off": False}.get(label[0]) if label else None
        if expected is None:
            verdict = "    "
        elif detection.deployed is expected:
            verdict = " ok "
        else:
            verdict = "FAIL"
            failures += 1
        print(
            f"  {verdict} {path.name:<28} score={detection.score:.4f} "
            f"deployed={detection.deployed}  {detection.reason}"
        )

    if "--write" in argv:
        config_path.write_text(json.dumps(tuned.as_dict(), indent=2) + "\n")
        print(f"\nmodel written to {config_path}")
    else:
        print("\nre-run with --write to store this model in the configuration")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
