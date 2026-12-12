"""Colour based detection of the pool cover position on a camera snapshot.

The detector classifies every pixel of the pool surface against two reference
colours learned during calibration: the bare water, and the cover.  Both are
expressed as centroids in the normalised chromaticity plane::

    r, g = R, G / (R + G + B)

Normalising by the total energy makes the comparison insensitive to the global
exposure of the camera, which is what lets a single pair of references serve
both daylight and a spotlit night frame.  On the reference pool, centroids
learned from a daylight frame classify a night frame with no false positive at
all.

Learning the reference colours instead of hard-coding a formula is what makes
the detector usable beyond one pool: a white slatted shutter sits 0.121 away
from that water in the chromaticity plane, twice as far as the blue bubble
cover does, so it separates at least as well.

A pixel further than ``reject_distance`` from both centroids belongs to neither
surface: floating leaves, foam, the reflection of a bright sky.  Those pixels
are counted out of the vote, and a region where too many of them pile up is
declared unusable rather than decided on the remainder.

Each reference colour of the cover also carries the kind of cover it was
learned on.  Once the frame reads as covered, every cover pixel votes for the
kind of its nearest reference, which tells a slatted shutter from a bubble
cover on a pool closed both ways.

This module has no Home Assistant dependency on purpose: it is driven by the
integration at runtime and by ``tools/calibrate.py`` offline.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from .const import (
    COVER_TYPES,
    DEFAULT_COVER_TYPE,
    DEFAULT_MAX_LUMA,
    DEFAULT_MAX_REJECTED_RATIO,
    DEFAULT_MIN_LUMA,
    DEFAULT_MIN_PIXELS,
    DEFAULT_MIN_VALID_RATIO,
    DEFAULT_REJECT_DISTANCE,
    DEFAULT_SAMPLE_RADIUS,
    DEFAULT_SCORE_HIGH,
    DEFAULT_SCORE_LOW,
    MAX_REJECT_DISTANCE,
    MIN_REJECT_DISTANCE,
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
        return {"name": self.name, "role": self.role, "polygon": [list(p) for p in self.polygon]}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Roi:
        """Build a ROI from its JSON representation."""
        return cls(
            name=data["name"],
            role=data["role"],
            polygon=tuple((float(x), float(y)) for x, y in data["polygon"]),
        )


@dataclass(frozen=True)
class ColourModel:
    """The reference colours the detector tells apart.

    Each surface is described by a *set* of samples rather than a single
    centroid: water looks different at dawn, under a grey sky, in full sun and
    under the camera spotlight, and one point cannot stand for all of them.  A
    pixel belongs to the surface whose nearest sample is nearest, and every new
    calibration click adds to the set instead of replacing it.

    ``cover_types`` runs alongside ``cover``: the kind of cover each sample was
    learned on. Left empty, every cover sample is of the default kind, which
    is how a model stored before cover types existed loads.
    """

    water: tuple[Point, ...]
    cover: tuple[Point, ...]
    reject_distance: float = DEFAULT_REJECT_DISTANCE
    cover_types: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        """Validate that the two sets are usable and distinguishable."""
        if self.reject_distance <= 0.0:
            raise DetectorError("reject_distance must be positive")
        if not self.water or not self.cover:
            raise DetectorError("both surfaces need at least one sample")
        if not self.cover_types:
            # Frozen dataclass: the default is filled in once, at creation.
            object.__setattr__(self, "cover_types", (DEFAULT_COVER_TYPE,) * len(self.cover))
        if len(self.cover_types) != len(self.cover):
            raise DetectorError("every cover sample needs exactly one cover type")
        if unknown := set(self.cover_types) - set(COVER_TYPES):
            raise DetectorError(f"unknown cover type: {', '.join(sorted(unknown))}")
        if self.separation <= 0.0:
            raise DetectorError("the water and cover references are identical")

    @property
    def type_counts(self) -> dict[str, int]:
        """Return how many cover samples each kind of cover holds."""
        counts: dict[str, int] = {}
        for kind in self.cover_types:
            counts[kind] = counts.get(kind, 0) + 1
        return counts

    @property
    def separation(self) -> float:
        """Smallest distance between a water sample and a cover sample."""
        water = np.asarray(self.water)[:, None, :]
        cover = np.asarray(self.cover)[None, :, :]
        return float(np.linalg.norm(water - cover, axis=2).min())

    def distances(self, chroma: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Return the distance of each pixel to the nearest sample of each set."""

        def nearest(samples: tuple[Point, ...]) -> np.ndarray:
            points = np.asarray(samples)[None, :, :]
            return np.linalg.norm(chroma[:, None, :] - points, axis=2).min(axis=1)

        return nearest(self.water), nearest(self.cover)

    def nearest_cover_type(self, chroma: np.ndarray) -> list[str]:
        """Return, for each pixel, the kind of its nearest cover sample."""
        points = np.asarray(self.cover)[None, :, :]
        index = np.linalg.norm(chroma[:, None, :] - points, axis=2).argmin(axis=1)
        return [self.cover_types[i] for i in index]

    def cover_type_votes(self, chroma: np.ndarray) -> dict[str, int]:
        """Count the pixels nearest to each kind of cover."""
        if len(chroma) == 0:
            return {}
        points = np.asarray(self.cover)[None, :, :]
        index = np.linalg.norm(chroma[:, None, :] - points, axis=2).argmin(axis=1)
        per_sample = np.bincount(index, minlength=len(self.cover))
        votes: dict[str, int] = {}
        for kind, count in zip(self.cover_types, per_sample, strict=True):
            if count:
                votes[kind] = votes.get(kind, 0) + int(count)
        return votes

    def classify(self, chroma: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Return the ``(is_cover, accepted)`` masks for ``(n, 2)`` chromaticities."""
        to_water, to_cover = self.distances(chroma)
        accepted = np.minimum(to_water, to_cover) <= self.reject_distance
        return to_cover < to_water, accepted

    @classmethod
    def from_samples(
        cls,
        water: np.ndarray,
        cover: np.ndarray,
        reject_distance: float = DEFAULT_REJECT_DISTANCE,
    ) -> ColourModel:
        """Build a one-sample-per-surface model from labelled chromaticities.

        Medians rather than means, so that a few stray pixels -- the metal end
        caps of the roller, a leaf -- do not drag a reference away from the
        surface it is meant to describe.
        """
        if len(water) == 0 or len(cover) == 0:
            raise DetectorError("both a water and a cover sample are required")
        water_c = np.median(water, axis=0)
        cover_c = np.median(cover, axis=0)
        return cls(
            water=((float(water_c[0]), float(water_c[1])),),
            cover=((float(cover_c[0]), float(cover_c[1])),),
            reject_distance=reject_distance,
        )

    def with_samples(
        self,
        water: Point | None = None,
        cover: Point | None = None,
        cover_type: str = DEFAULT_COVER_TYPE,
    ) -> ColourModel:
        """Return a copy carrying one more sample of each surface given."""
        return ColourModel(
            water=(*self.water, water) if water else self.water,
            cover=(*self.cover, cover) if cover else self.cover,
            reject_distance=self.reject_distance,
            cover_types=(*self.cover_types, cover_type) if cover else self.cover_types,
        )

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON serialisable representation."""
        return {
            "water": [list(point) for point in self.water],
            "cover": [list(point) for point in self.cover],
            "cover_types": list(self.cover_types),
            "reject_distance": self.reject_distance,
        }

    @staticmethod
    def _points(value: Any) -> tuple[Point, ...]:
        """Read one point or a list of them, so older models still load."""
        if value and not isinstance(value[0], (list, tuple)):
            value = [value]
        return tuple((float(x), float(y)) for x, y in value)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ColourModel:
        """Build a model from its JSON representation."""
        return cls(
            water=cls._points(data["water"]),
            cover=cls._points(data["cover"]),
            reject_distance=float(data.get("reject_distance", DEFAULT_REJECT_DISTANCE)),
            cover_types=tuple(str(kind) for kind in data.get("cover_types") or ()),
        )


@dataclass(frozen=True)
class DetectorConfig:
    """Tunables of the detector, all overridable from the integration options."""

    rois: tuple[Roi, ...]
    model: ColourModel | None = None
    min_luma: float = DEFAULT_MIN_LUMA
    max_luma: float = DEFAULT_MAX_LUMA
    min_valid_ratio: float = DEFAULT_MIN_VALID_RATIO
    max_rejected_ratio: float = DEFAULT_MAX_REJECTED_RATIO
    min_pixels: int = DEFAULT_MIN_PIXELS
    tolerance_hint: float = DEFAULT_REJECT_DISTANCE
    """Radius to give a model built from scratch, from the stored options."""

    def __post_init__(self) -> None:
        """Validate the region set and the luminance band."""
        if not self.of_role(ROLE_WATER):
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
            "model": None if self.model is None else self.model.as_dict(),
            "min_luma": self.min_luma,
            "max_luma": self.max_luma,
            "min_valid_ratio": self.min_valid_ratio,
            "max_rejected_ratio": self.max_rejected_ratio,
            "min_pixels": self.min_pixels,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DetectorConfig:
        """Build a configuration from its JSON representation."""
        known = {f for f in cls.__dataclass_fields__ if f not in ("rois", "model")}
        kwargs = {key: value for key, value in data.items() if key in known}
        model = data.get("model")
        return cls(
            rois=tuple(Roi.from_dict(r) for r in data["rois"]),
            model=None if model is None else ColourModel.from_dict(model),
            **kwargs,
        )


@dataclass(frozen=True)
class RoiResult:
    """Outcome of the analysis of a single region."""

    name: str
    role: str
    pixels: int
    valid_pixels: int
    accepted_pixels: int
    cover_ratio: float
    to_water: float = 0.0
    to_cover: float = 0.0
    cover_types: dict[str, int] = field(default_factory=dict)
    """Cover pixels of the region, counted by the kind of their nearest sample."""

    @property
    def valid_ratio(self) -> float:
        """Fraction of the region that was usable (not burnt out, not black)."""
        return self.valid_pixels / self.pixels if self.pixels else 0.0

    @property
    def rejected_ratio(self) -> float:
        """Fraction of the usable pixels matching neither reference colour."""
        if not self.valid_pixels:
            return 1.0
        return 1.0 - self.accepted_pixels / self.valid_pixels

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON serialisable representation."""
        return {
            "name": self.name,
            "role": self.role,
            "pixels": self.pixels,
            "valid_pixels": self.valid_pixels,
            "valid_ratio": round(self.valid_ratio, 4),
            "rejected_ratio": round(self.rejected_ratio, 4),
            "cover_ratio": round(self.cover_ratio, 4),
            "to_water": round(self.to_water, 4),
            "to_cover": round(self.to_cover, 4),
            "cover_types": dict(self.cover_types),
        }


@dataclass(frozen=True)
class Detection:
    """Outcome of the analysis of a whole frame."""

    score: float
    deployed: bool | None
    reason: str
    regions: tuple[RoiResult, ...] = field(default_factory=tuple)
    cover_type: str | None = None
    """Kind of cover on the water, only when the frame reads as covered."""

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON serialisable representation."""
        return {
            "score": round(self.score, 4),
            "deployed": self.deployed,
            "reason": self.reason,
            "cover_type": self.cover_type,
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


def chromaticity(rgb: np.ndarray) -> np.ndarray:
    """Return the ``(n, 2)`` normalised ``(r, g)`` of an ``(n, 3)`` RGB array."""
    total = rgb.sum(axis=1, keepdims=True)
    # A black pixel has no hue; neutral grey is the least wrong answer.
    total = np.where(total <= 0.0, 1.0, total)
    normalised = np.where(rgb.sum(axis=1, keepdims=True) <= 0.0, 1.0 / 3.0, rgb / total)
    return normalised[:, :2]


def pixels_within_band(rgb: np.ndarray, mask: np.ndarray, config: DetectorConfig) -> np.ndarray:
    """Return the pixels under a mask whose luminance is inside the usable band."""
    pixels = rgb[mask]
    luma = pixels.mean(axis=1)
    return pixels[(luma >= config.min_luma) & (luma <= config.max_luma)]


def usable_pixels(rgb: np.ndarray, roi: Roi, config: DetectorConfig) -> tuple[np.ndarray, int]:
    """Return the pixels of a region within the luminance band, and its size."""
    mask = roi.mask(rgb.shape[1], rgb.shape[0])
    return pixels_within_band(rgb, mask, config), int(mask.sum())


def analyse_roi(rgb: np.ndarray, roi: Roi, config: DetectorConfig) -> RoiResult:
    """Analyse a single region of the frame."""
    valid, total = usable_pixels(rgb, roi, config)
    if len(valid) == 0:
        return RoiResult(roi.name, roi.role, total, 0, 0, 0.0)

    chroma = chromaticity(valid)
    to_water, to_cover = config.model.distances(chroma)
    is_cover, accepted = config.model.classify(chroma)
    kept = int(accepted.sum())
    ratio = float(is_cover[accepted].mean()) if kept else 0.0
    return RoiResult(
        roi.name,
        roi.role,
        total,
        len(valid),
        kept,
        ratio,
        float(np.median(to_water)),
        float(np.median(to_cover)),
        config.model.cover_type_votes(chroma[accepted & is_cover]),
    )


def leading_cover_type(regions: tuple[RoiResult, ...]) -> str | None:
    """Return the kind of cover most cover pixels vote for, over all regions."""
    votes: dict[str, int] = {}
    for region in regions:
        for kind, count in region.cover_types.items():
            votes[kind] = votes.get(kind, 0) + count
    return max(votes, key=lambda kind: votes[kind], default=None)


def analyse(frame: bytes | Image.Image | np.ndarray, config: DetectorConfig) -> Detection:
    """Analyse a frame and return the raw, un-filtered detection.

    The returned ``deployed`` flag is ``None`` whenever the frame cannot be
    trusted.  Hysteresis and confirmation counting are the tracker's job, not
    ours.
    """
    if config.model is None:
        return Detection(0.0, None, "not calibrated")

    rgb = decode(frame)
    regions = tuple(analyse_roi(rgb, roi, config) for roi in config.of_role(ROLE_WATER))

    for region in regions:
        if region.pixels < config.min_pixels:
            return Detection(0.0, None, f"{region.name}: too small to measure", regions)
        if region.valid_ratio < config.min_valid_ratio:
            return Detection(
                0.0,
                None,
                f"{region.name}: too dark or too washed out to read",
                regions,
            )
        if region.rejected_ratio > config.max_rejected_ratio:
            # The colours moved away from everything that was taught: say how
            # far, so the fix is obvious -- add a sample, or widen tolerance.
            return Detection(
                0.0,
                None,
                f"{region.name}: colour matches neither reference "
                f"({region.to_water:.3f} from water, {region.to_cover:.3f} from cover, "
                f"tolerance {config.model.reject_distance:.3f})",
                regions,
            )

    score = float(np.mean([region.cover_ratio for region in regions]))
    deployed = score >= 0.5
    cover_type = leading_cover_type(regions) if deployed else None
    return Detection(score, deployed, "ok", regions, cover_type)


def annotate(
    frame: bytes | Image.Image | np.ndarray,
    config: DetectorConfig,
    detection: Detection | None = None,
) -> Image.Image:
    """Return a debug image showing the regions and the classified pixels.

    Cover pixels are tinted magenta, water pixels green and rejected ones
    orange, which makes a mis-placed region or a stray reflection obvious at a
    glance.
    """
    rgb = decode(frame)
    height, width = rgb.shape[:2]
    out = rgb.copy()

    for roi in config.of_role(ROLE_WATER) if config.model else ():
        mask = roi.mask(width, height)
        pixels = rgb[mask]
        luma = pixels.mean(axis=1)
        within = (luma >= config.min_luma) & (luma <= config.max_luma)
        tint = np.zeros_like(pixels)
        if within.any():
            is_cover, accepted = config.model.classify(chromaticity(pixels[within]))
            colours = np.where(
                accepted[:, None],
                np.where(is_cover[:, None], (255, 0, 255), (0, 255, 0)),
                (255, 160, 0),
            )
            tint[within] = colours
        blended = np.where(within[:, None], 0.65 * pixels + 0.35 * tint, pixels)
        out[mask] = blended

    image = Image.fromarray(out.clip(0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(image)
    for roi in config.rois:
        outline = (255, 0, 0) if roi.role == ROLE_WATER else (0, 128, 255)
        points = [(x * (width - 1), y * (height - 1)) for x, y in roi.polygon]
        draw.polygon(points, outline=outline, width=3)
        draw.text((points[0][0] + 4, points[0][1] + 4), roi.name, fill=outline)

    if detection is not None:
        state = {True: "DEPLOYED", False: "STORED", None: "UNKNOWN"}[detection.deployed]
        if detection.cover_type:
            state = f"{state} ({detection.cover_type})"
        draw.text(
            (8, 8),
            f"{state}  score={detection.score:.3f}  {detection.reason}",
            fill=(255, 255, 0),
        )
    return image


@dataclass(frozen=True)
class Sample:
    """A set of pixels taken from a frame, summarised by its centroid."""

    chroma: Point
    pixels: int
    spread: float
    origin: str

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON serialisable representation."""
        return {
            "chroma": [round(value, 4) for value in self.chroma],
            "pixels": self.pixels,
            "spread": round(self.spread, 4),
            "origin": self.origin,
        }


@dataclass(frozen=True)
class LearnResult:
    """Outcome of a calibration click."""

    model: ColourModel | None
    water: Sample | None
    cover: Sample | None
    cover_on_water: bool
    acceptable: bool
    message: str
    check_score: float | None = None
    suggested_tolerance: float | None = None

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON serialisable representation."""
        return {
            "model": None if self.model is None else self.model.as_dict(),
            "water": None if self.water is None else self.water.as_dict(),
            "cover": None if self.cover is None else self.cover.as_dict(),
            "cover_on_water": self.cover_on_water,
            "acceptable": self.acceptable,
            "message": self.message,
            "check_score": None if self.check_score is None else round(self.check_score, 4),
            "suggested_tolerance": (
                None if self.suggested_tolerance is None else round(self.suggested_tolerance, 3)
            ),
            "samples": (
                None
                if self.model is None
                else {
                    "water": len(self.model.water),
                    "cover": len(self.model.cover),
                    "types": self.model.type_counts,
                }
            ),
        }


@dataclass(frozen=True)
class PixelReport:
    """Why the detector classifies a given spot the way it does."""

    chroma: Point
    pixels: int
    to_water: float
    to_cover: float
    verdict: str
    cover_type: str | None = None
    """Kind of the nearest cover sample, whatever the verdict."""

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON serialisable representation."""
        return {
            "chroma": [round(value, 4) for value in self.chroma],
            "pixels": self.pixels,
            "to_water": round(self.to_water, 4),
            "to_cover": round(self.to_cover, 4),
            "verdict": self.verdict,
            "cover_type": self.cover_type,
        }


def disc_mask(width: int, height: int, point: Point, radius: float) -> np.ndarray:
    """Return a boolean mask of a disc centred on a relative point."""
    centre_x, centre_y = point[0] * (width - 1), point[1] * (height - 1)
    pixels = max(1.0, radius * width)
    rows, columns = np.ogrid[:height, :width]
    return (columns - centre_x) ** 2 + (rows - centre_y) ** 2 <= pixels**2


def region_at(config: DetectorConfig, point: Point, width: int, height: int) -> Roi | None:
    """Return the water region containing a relative point, if any."""
    x = min(max(round(point[0] * (width - 1)), 0), width - 1)
    y = min(max(round(point[1] * (height - 1)), 0), height - 1)
    for roi in config.of_role(ROLE_WATER):
        if roi.mask(width, height)[y, x]:
            return roi
    return None


def summarise(pixels: np.ndarray, origin: str, trim: float = 2.5) -> Sample | None:
    """Reduce a set of pixels to a centroid and a spread, or nothing.

    A single trimming pass drops the pixels furthest from the median before
    the reference is computed: a click near an edge always catches a little
    background, and a handful of foreign pixels must not get to define a
    reference colour, nor to inflate the rejection radius derived from it.
    """
    if len(pixels) == 0:
        return None
    chroma = chromaticity(pixels)
    centre = np.median(chroma, axis=0)
    distance = np.linalg.norm(chroma - centre, axis=1)
    keep = distance <= max(trim * float(np.median(distance)), 1e-6)
    chroma = chroma[keep]
    centre = np.median(chroma, axis=0)
    distance = np.linalg.norm(chroma - centre, axis=1)
    spread = float(np.percentile(distance, 97.5))
    return Sample((float(centre[0]), float(centre[1])), len(chroma), spread, origin)


def learn_from_click(
    frame: bytes | Image.Image | np.ndarray,
    point: Point,
    config: DetectorConfig,
    radius: float = DEFAULT_SAMPLE_RADIUS,
    cover_type: str = DEFAULT_COVER_TYPE,
) -> LearnResult:
    """Add a reference colour from a single click on the cover.

    The click carries its own label.  Landing inside a water region means the
    cover is lying on the water; landing outside means it is stored away -- and
    in that second case the water region of this very frame is bare water, so
    both surfaces are sampled at once, the water one from tens of thousands of
    pixels rather than from a disc.

    Samples accumulate.  Water at dawn, water under a grey sky and water lit by
    the spotlight are three different colours, and a model holding all three
    recognises the pool in all three conditions; a model rebuilt from the last
    click only ever knows the last one.

    ``cover_type`` is the kind of cover clicked. On a frame where the cover
    lies on the water, the frame must also read as that kind: a colour too
    close to the reference of another kind to be told apart from it would
    only ever be outvoted, and is refused rather than stored.

    The result is checked against the frame it came from, which is the one
    frame whose answer is known: a model that cannot classify its own
    calibration image is reported as unacceptable rather than stored.
    """
    rgb = decode(frame)
    height, width = rgb.shape[:2]
    region = region_at(config, point, width, height)
    on_water = region is not None

    if region is not None:
        cover = summarise(
            pixels_within_band(rgb, region.mask(width, height), config),
            f"region {region.name}",
        )
        water = None
    else:
        cover = summarise(
            pixels_within_band(rgb, disc_mask(width, height, point, radius), config),
            "disc around the click",
        )
        masks = [roi.mask(width, height) for roi in config.of_role(ROLE_WATER)]
        water = summarise(
            pixels_within_band(rgb, np.logical_or.reduce(masks), config),
            "water regions",
        )

    if cover is None:
        return LearnResult(
            config.model,
            water,
            None,
            on_water,
            False,
            "nothing usable under the click: too dark or burnt out",
        )
    if water is None and config.model is None:
        return LearnResult(
            None,
            None,
            cover,
            on_water,
            False,
            "no water reference yet: click the stored cover first, "
            "which also samples the bare water",
        )

    try:
        if config.model is None:
            model = ColourModel(
                water=(water.chroma,),
                cover=(cover.chroma,),
                reject_distance=config.tolerance_hint,
                cover_types=(cover_type,),
            )
        else:
            model = config.model.with_samples(
                water=water.chroma if water else None,
                cover=cover.chroma,
                cover_type=cover_type,
            )
    except DetectorError as err:
        return LearnResult(config.model, water, cover, on_water, False, str(err))

    suggested = min(max(model.separation / 2, MIN_REJECT_DISTANCE), MAX_REJECT_DISTANCE)
    detection = analyse(rgb, replace(config, model=model))

    if detection.deployed is None:
        return LearnResult(
            model,
            water,
            cover,
            on_water,
            False,
            f"the model does not hold on its own calibration frame: {detection.reason}",
            detection.score,
            suggested,
        )
    decisive = (
        detection.score >= DEFAULT_SCORE_HIGH if on_water else detection.score <= DEFAULT_SCORE_LOW
    )
    if not decisive:
        expected = "covered" if on_water else "bare water"
        return LearnResult(
            model,
            water,
            cover,
            on_water,
            False,
            f"the pool should read {expected} on this frame, but it scores "
            f"{detection.score:.2f}: pick a spot more representative of the cover",
            detection.score,
            suggested,
        )

    if on_water and detection.cover_type != cover_type:
        return LearnResult(
            model,
            water,
            cover,
            on_water,
            False,
            f"the pool reads as {detection.cover_type} rather than {cover_type} on this "
            f"frame: this colour is too close to the {detection.cover_type} references "
            "to tell the two covers apart",
            detection.score,
            suggested,
        )

    kinds = ", ".join(f"{count} {kind}" for kind, count in model.type_counts.items())
    counts = f"{len(model.water)} water, {len(model.cover)} cover ({kinds})"
    message = f"ok — {counts} samples"
    if not on_water:
        message = (
            f"{counts} samples. The cover was sampled away from the water: good "
            "enough to start with, but a rolled up cover is not lit like a flat "
            "one, so click again once it covers the pool"
        )
    return LearnResult(model, water, cover, on_water, True, message, detection.score, suggested)


def explain(
    frame: bytes | Image.Image | np.ndarray,
    point: Point,
    config: DetectorConfig,
    radius: float = DEFAULT_SAMPLE_RADIUS,
) -> PixelReport:
    """Report how the detector reads one spot, and how close the call was."""
    if config.model is None:
        raise DetectorError("the detector is not calibrated yet")

    rgb = decode(frame)
    height, width = rgb.shape[:2]
    sample = summarise(
        pixels_within_band(rgb, disc_mask(width, height, point, radius), config),
        "disc around the click",
    )
    if sample is None:
        raise DetectorError("nothing usable under the click: too dark or burnt out")

    chroma = np.array([sample.chroma])
    water, cover = config.model.distances(chroma)
    to_water, to_cover = float(water[0]), float(cover[0])
    if min(to_water, to_cover) > config.model.reject_distance:
        verdict = "rejected"
    else:
        verdict = "cover" if to_cover < to_water else "water"
    kind = config.model.nearest_cover_type(chroma)[0]
    return PixelReport(sample.chroma, sample.pixels, to_water, to_cover, verdict, kind)
