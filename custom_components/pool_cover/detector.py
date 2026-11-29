"""Colour based detection of the pool cover position on a camera snapshot.

The detector works on normalised chromaticity so that it stays insensitive to
the global exposure of the camera.  For every pixel::

    r, g, b = R, G, B / (R + G + B)

and the discriminating metric is::

    m = r - 2 * g + b

which is negative for green dominant surfaces (the pool water) and positive for
blue dominant ones (the blue bubble cover).  Measured on a night snapshot the
water sits at a median of -0.079 and the stored cover at +0.079, so the two
populations are cleanly separated around zero.

Two regions of interest are evaluated and they carry opposite signals:

``water``
    The pool surface.  Mostly cover pixels when the cover is rolled out.
``roller``
    The storage roller.  Mostly cover pixels when the cover is stored, mostly
    deck pixels otherwise.

Because the two regions disagree by construction, a contradiction between them
means something unexpected is in the frame (rain, frost, an object left on the
deck) and the caller can report an unknown state instead of guessing.

This module has no Home Assistant dependency on purpose: it is driven by the
integration at runtime and by ``tools/calibrate.py`` offline.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from .const import (
    DEFAULT_MAX_DISAGREEMENT,
    DEFAULT_MAX_LUMA,
    DEFAULT_METRIC_THRESHOLD,
    DEFAULT_MIN_LUMA,
    DEFAULT_MIN_PIXELS,
    DEFAULT_MIN_VALID_RATIO,
    ROLE_ROLLER,
    ROLE_WATER,
    ROLES,
)

Point = tuple[float, float]


class DetectorError(ValueError):
    """Raised when the detector is given an unusable configuration or frame."""


@dataclass(frozen=True)
class Roi:
    """A polygon expressed in relative coordinates (0..1) of the frame.

    Relative coordinates keep the configuration valid when the camera stream
    changes resolution, which happens as soon as one switches between the main
    and the sub stream.
    """

    name: str
    role: str
    polygon: tuple[Point, ...]

    def __post_init__(self) -> None:
        """Validate the polygon and its role."""
        if self.role not in ROLES:
            raise DetectorError(f"unknown ROI role {self.role!r}, expected one of {ROLES}")
        if len(self.polygon) < 3:
            raise DetectorError(f"ROI {self.name!r} needs at least three points")
        for x, y in self.polygon:
            if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
                raise DetectorError(f"ROI {self.name!r} has a point outside the frame: {(x, y)}")

    def mask(self, width: int, height: int) -> np.ndarray:
        """Return a boolean mask of the polygon for a frame of that size."""
        canvas = Image.new("L", (width, height), 0)
        pixels = [(x * (width - 1), y * (height - 1)) for x, y in self.polygon]
        ImageDraw.Draw(canvas).polygon(pixels, fill=255)
        return np.asarray(canvas) > 0

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON serialisable representation."""
        return {
            "name": self.name,
            "role": self.role,
            "polygon": [list(point) for point in self.polygon],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Roi:
        """Build a ROI from its JSON representation."""
        return cls(
            name=data["name"],
            role=data["role"],
            polygon=tuple((float(x), float(y)) for x, y in data["polygon"]),
        )


@dataclass(frozen=True)
class DetectorConfig:
    """Tunables of the detector, all overridable from the integration options."""

    rois: tuple[Roi, ...]
    metric_threshold: float = DEFAULT_METRIC_THRESHOLD
    min_luma: float = DEFAULT_MIN_LUMA
    max_luma: float = DEFAULT_MAX_LUMA
    min_valid_ratio: float = DEFAULT_MIN_VALID_RATIO
    min_pixels: int = DEFAULT_MIN_PIXELS
    max_disagreement: float = DEFAULT_MAX_DISAGREEMENT

    def __post_init__(self) -> None:
        """Validate the region set and the luminance band."""
        if not self.rois:
            raise DetectorError("at least one ROI is required")
        roles = {roi.role for roi in self.rois}
        if ROLE_WATER not in roles:
            raise DetectorError("a ROI with the 'water' role is required")
        if self.min_luma >= self.max_luma:
            raise DetectorError("min_luma must be lower than max_luma")

    def of_role(self, role: str) -> tuple[Roi, ...]:
        """Return every ROI carrying the given role."""
        return tuple(roi for roi in self.rois if roi.role == role)

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON serialisable representation."""
        return {
            "rois": [roi.as_dict() for roi in self.rois],
            "metric_threshold": self.metric_threshold,
            "min_luma": self.min_luma,
            "max_luma": self.max_luma,
            "min_valid_ratio": self.min_valid_ratio,
            "min_pixels": self.min_pixels,
            "max_disagreement": self.max_disagreement,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DetectorConfig:
        """Build a configuration from its JSON representation."""
        known = {f for f in cls.__dataclass_fields__ if f != "rois"}
        kwargs = {key: value for key, value in data.items() if key in known}
        return cls(rois=tuple(Roi.from_dict(r) for r in data["rois"]), **kwargs)


@dataclass(frozen=True)
class RoiResult:
    """Outcome of the analysis of a single region."""

    name: str
    role: str
    pixels: int
    valid_pixels: int
    cover_ratio: float
    metric_median: float

    @property
    def valid_ratio(self) -> float:
        """Fraction of the region that was usable (not burnt out, not black)."""
        return self.valid_pixels / self.pixels if self.pixels else 0.0

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON serialisable representation."""
        return {
            "name": self.name,
            "role": self.role,
            "pixels": self.pixels,
            "valid_pixels": self.valid_pixels,
            "valid_ratio": round(self.valid_ratio, 4),
            "cover_ratio": round(self.cover_ratio, 4),
            "metric_median": round(self.metric_median, 4),
        }


@dataclass(frozen=True)
class Detection:
    """Outcome of the analysis of a whole frame."""

    score: float
    deployed: bool | None
    reason: str
    regions: tuple[RoiResult, ...] = field(default_factory=tuple)

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON serialisable representation."""
        return {
            "score": round(self.score, 4),
            "deployed": self.deployed,
            "reason": self.reason,
            "regions": [region.as_dict() for region in self.regions],
        }


def decode(frame: bytes | Image.Image | np.ndarray) -> np.ndarray:
    """Return an ``(h, w, 3)`` float array of RGB values from any frame form."""
    if isinstance(frame, bytes):
        frame = Image.open(io.BytesIO(frame))
    if isinstance(frame, Image.Image):
        frame = np.asarray(frame.convert("RGB"))
    array = np.asarray(frame)
    if array.ndim != 3 or array.shape[2] < 3:
        raise DetectorError(f"expected an RGB frame, got shape {array.shape}")
    return array[:, :, :3].astype(np.float32)


def chromaticity_metric(rgb: np.ndarray) -> np.ndarray:
    """Return the ``r - 2g + b`` metric for an ``(n, 3)`` array of RGB values."""
    total = rgb.sum(axis=1)
    # A black pixel has no hue; its metric is forced to zero rather than NaN.
    total = np.where(total <= 0.0, 1.0, total)
    red, green, blue = rgb[:, 0] / total, rgb[:, 1] / total, rgb[:, 2] / total
    return red - 2.0 * green + blue


def analyse_roi(rgb: np.ndarray, roi: Roi, config: DetectorConfig) -> RoiResult:
    """Analyse a single region of the frame."""
    height, width = rgb.shape[:2]
    pixels = rgb[roi.mask(width, height)]

    luma = pixels.mean(axis=1)
    usable = (luma >= config.min_luma) & (luma <= config.max_luma)
    valid = pixels[usable]
    if valid.size == 0:
        return RoiResult(roi.name, roi.role, len(pixels), 0, 0.0, 0.0)

    metric = chromaticity_metric(valid)
    return RoiResult(
        name=roi.name,
        role=roi.role,
        pixels=len(pixels),
        valid_pixels=len(valid),
        cover_ratio=float((metric > config.metric_threshold).mean()),
        metric_median=float(np.median(metric)),
    )


def analyse(frame: bytes | Image.Image | np.ndarray, config: DetectorConfig) -> Detection:
    """Analyse a frame and return the raw, un-filtered detection.

    The returned ``deployed`` flag is ``None`` whenever the frame cannot be
    trusted: too few usable pixels, or regions that contradict each other.
    Hysteresis and confirmation counting are the tracker's job, not ours.
    """
    rgb = decode(frame)
    regions = tuple(analyse_roi(rgb, roi, config) for roi in config.rois)
    by_role = {role: [r for r in regions if r.role == role] for role in ROLES}

    degraded = [
        r.name
        for r in regions
        if r.pixels < config.min_pixels or r.valid_ratio < config.min_valid_ratio
    ]
    if degraded:
        return Detection(0.0, None, f"unusable regions: {', '.join(degraded)}", regions)

    # The water region votes directly, the roller region votes the other way
    # round: a well filled roller means the cover is stored.
    water = float(np.mean([r.cover_ratio for r in by_role[ROLE_WATER]]))
    rollers = by_role[ROLE_ROLLER]
    if not rollers:
        return Detection(water, water >= 0.5, "water region only", regions)

    roller = float(np.mean([r.cover_ratio for r in rollers]))
    disagreement = abs(water - (1.0 - roller))
    if disagreement > config.max_disagreement:
        return Detection(
            (water + 1.0 - roller) / 2.0,
            None,
            f"water and roller disagree by {disagreement:.2f}",
            regions,
        )

    score = (water + 1.0 - roller) / 2.0
    return Detection(score, score >= 0.5, "ok", regions)


def annotate(
    frame: bytes | Image.Image | np.ndarray,
    config: DetectorConfig,
    detection: Detection | None = None,
) -> Image.Image:
    """Return a debug image showing the regions and the classified pixels.

    Cover pixels are tinted magenta and water pixels green, which makes a
    mis-placed ROI or a stray reflection obvious at a glance.
    """
    rgb = decode(frame)
    height, width = rgb.shape[:2]
    out = rgb.copy()

    for roi in config.rois:
        mask = roi.mask(width, height)
        pixels = rgb[mask]
        luma = pixels.mean(axis=1)
        usable = (luma >= config.min_luma) & (luma <= config.max_luma)
        metric = np.zeros(len(pixels), dtype=np.float32)
        metric[usable] = chromaticity_metric(pixels[usable])
        is_cover = usable & (metric > config.metric_threshold)

        tint = np.zeros_like(pixels)
        tint[is_cover] = (255, 0, 255)
        tint[usable & ~is_cover] = (0, 255, 0)
        tinted = usable[:, None]
        pixels = np.where(tinted, 0.65 * pixels + 0.35 * tint, pixels)
        out[mask] = pixels

    image = Image.fromarray(out.clip(0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(image)
    for roi in config.rois:
        outline = (255, 0, 0) if roi.role == ROLE_WATER else (0, 128, 255)
        points = [(x * (width - 1), y * (height - 1)) for x, y in roi.polygon]
        draw.polygon(points, outline=outline, width=3)
        draw.text((points[0][0] + 4, points[0][1] + 4), roi.name, fill=outline)

    if detection is not None:
        state = {True: "DEPLOYED", False: "STORED", None: "UNKNOWN"}[detection.deployed]
        draw.text(
            (8, 8), f"{state}  score={detection.score:.2f}  {detection.reason}", fill=(255, 255, 0)
        )
    return image
