#!/usr/bin/env python3
"""Run the detector on one snapshot and write an annotated debug image.

Usage::

    python3 tools/preview.py calibration/detector.json snapshot.jpg [out.png]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from custom_components.pool_cover.detector import (
    DetectorConfig,
    analyse,
    annotate,
)


def main(argv: list[str]) -> int:
    """Entry point."""
    if len(argv) < 3:
        print(__doc__)
        return 2

    config = DetectorConfig.from_dict(json.loads(Path(argv[1]).read_text()))
    frame = Path(argv[2]).read_bytes()
    detection = analyse(frame, config)
    print(json.dumps(detection.as_dict(), indent=2))

    out = Path(argv[3]) if len(argv) > 3 else Path(argv[2]).with_suffix(".debug.png")
    annotate(frame, config, detection).save(out)
    print(f"debug image written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
