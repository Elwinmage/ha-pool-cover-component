"""Tests of the interactive, click driven calibration."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from custom_components.pool_cover.detector import (
    ColourModel,
    DetectorConfig,
    DetectorError,
    Roi,
    analyse,
    annotate,
    chromaticity,
    disc_mask,
    explain,
    learn_from_click,
    region_at,
    summarise,
)

WATER = (60, 80, 78)
COVER = (50, 52, 70)
SHUTTER = (200, 205, 210)
DECK = (82, 75, 65)
DARK = (5, 5, 5)

POOL = Roi("pool", "water", ((0.0, 0.0), (0.5, 0.0), (0.5, 1.0), (0.0, 1.0)))
IN_POOL = (0.25, 0.5)
ON_COVER = (0.75, 0.5)
ON_DECK = (0.55, 0.5)
RADIUS = 0.03


def chroma_of(colour) -> tuple[float, float]:
    """Return the (r, g) chromaticity of a single RGB colour."""
    values = chromaticity(np.array([colour], dtype=np.float32))[0]
    return float(values[0]), float(values[1])


def frame(pool_colour, size=(120, 200)):
    """Build a frame with the pool painted as asked and a cover band aside."""
    img = np.zeros((size[0], size[1], 3), dtype=np.uint8)
    img[:, :] = DECK
    img[:, : size[1] // 2] = pool_colour
    img[:, int(0.6 * size[1]) : int(0.9 * size[1])] = COVER
    return img


def half_covered(size=(120, 200)):
    """Build a frame whose pool region is half bare water, half cover."""
    img = frame(WATER, size)
    img[: size[0] // 2, : size[1] // 2] = COVER
    return img


@pytest.fixture(name="blank")
def fixture_blank():
    """Return an uncalibrated configuration."""
    return DetectorConfig(rois=(POOL,))


@pytest.fixture(name="calibrated")
def fixture_calibrated():
    """Return a configuration that already knows both colours."""
    model = ColourModel(water=(chroma_of(WATER),), cover=(chroma_of(COVER),), reject_distance=0.06)
    return DetectorConfig(rois=(POOL,), model=model)


def test_uncalibrated_detector_decides_nothing(blank):
    """Without references there is nothing to compare pixels to."""
    result = analyse(frame(WATER), blank)
    assert result.deployed is None
    assert result.reason == "not calibrated"
    assert annotate(frame(WATER), blank) is not None
    assert blank.as_dict()["model"] is None
    assert DetectorConfig.from_dict(blank.as_dict()) == blank


def test_click_outside_learns_both_references(blank):
    """A click on the stored cover also certifies that the pool is bare."""
    result = learn_from_click(frame(WATER), ON_COVER, blank, radius=RADIUS)
    assert result.acceptable is True
    assert result.cover_on_water is False
    assert result.water.origin == "water regions"
    assert result.cover.origin == "disc around the click"
    # The water reference comes from the whole region, not from a small disc.
    assert result.water.pixels > 10 * result.cover.pixels
    assert "click again once it covers the pool" in result.message
    # The stored model keeps full precision; only the displayed samples are rounded.
    assert result.as_dict()["samples"] == {"water": 1, "cover": 1, "types": {"other": 1}}
    assert result.suggested_tolerance > 0


def test_click_inside_learns_the_cover_on_the_water(calibrated):
    """A click inside the pool means the cover is lying on it."""
    result = learn_from_click(frame(COVER), IN_POOL, calibrated, radius=RADIUS)
    assert result.acceptable is True
    assert result.cover_on_water is True
    assert result.water is None
    assert result.cover.origin == "region pool"
    # The click adds to what was already taught rather than replacing it.
    assert result.as_dict()["samples"] == {"water": 1, "cover": 2, "types": {"other": 2}}


def test_click_inside_needs_a_water_reference_first(blank):
    """Nothing in that frame says what bare water looks like."""
    result = learn_from_click(frame(COVER), IN_POOL, blank, radius=RADIUS)
    assert result.acceptable is False
    assert result.model is None
    assert "no water reference yet" in result.message


def test_click_on_an_unlit_spot(calibrated):
    """A click where no pixel is usable cannot teach anything."""
    result = learn_from_click(frame(DARK), IN_POOL, calibrated, radius=RADIUS)
    assert result.acceptable is False
    assert "nothing usable" in result.message


def test_click_on_the_water_itself_is_refused(calibrated):
    """Clicking bare water as if it were the cover is caught immediately."""
    result = learn_from_click(frame(WATER), IN_POOL, calibrated, radius=RADIUS)
    assert result.acceptable is False
    assert "identical" in result.message


def test_model_is_checked_against_its_own_frame(blank):
    """A half covered pool cannot certify a reference, and says so."""
    result = learn_from_click(half_covered(), ON_COVER, blank, radius=RADIUS)
    assert result.acceptable is False
    assert "should read bare water" in result.message
    assert result.check_score == pytest.approx(0.5, abs=0.1)


def test_unusable_frame_blocks_learning(blank):
    """If the frame cannot be analysed, the new model is not endorsed."""
    config = replace(blank, min_pixels=10**6)
    result = learn_from_click(frame(WATER), ON_COVER, config, radius=RADIUS)
    assert result.acceptable is False
    assert "does not hold on its own calibration frame" in result.message


@pytest.mark.parametrize(
    ("point", "verdict"),
    [(IN_POOL, "water"), (ON_COVER, "cover"), (ON_DECK, "rejected")],
)
def test_explain_a_spot(calibrated, point, verdict):
    """The pipette reports the call and how close it was."""
    report = explain(frame(WATER), point, calibrated, radius=RADIUS)
    assert report.verdict == verdict
    payload = report.as_dict()
    assert payload["to_water"] >= 0.0 and payload["to_cover"] >= 0.0
    assert payload["pixels"] > 0


def test_explain_needs_a_model(blank):
    """There is nothing to explain before calibration."""
    with pytest.raises(DetectorError):
        explain(frame(WATER), IN_POOL, blank, radius=RADIUS)


def test_explain_needs_usable_pixels(calibrated):
    """An unlit spot cannot be explained either."""
    with pytest.raises(DetectorError):
        explain(frame(DARK), IN_POOL, calibrated, radius=RADIUS)


def test_region_at_clamps_out_of_frame_points(calibrated):
    """A point beyond the frame is clamped instead of crashing."""
    assert region_at(calibrated, (2.0, 2.0), 200, 120) is None
    assert region_at(calibrated, IN_POOL, 200, 120).name == "pool"


def test_disc_mask_is_never_empty():
    """Even a sub-pixel radius samples something."""
    assert disc_mask(200, 120, (0.5, 0.5), 0.0).sum() >= 1


def test_summarise_trims_outliers():
    """A few foreign pixels must not move the reference."""
    pixels = np.tile(np.array(WATER, dtype=np.float32), (200, 1))
    pixels[:5] = DECK
    sample = summarise(pixels, "test")
    assert sample.chroma == pytest.approx(chroma_of(WATER), abs=1e-6)
    assert sample.pixels < 200


def test_summarise_of_nothing():
    """An empty set summarises to nothing at all."""
    assert summarise(np.zeros((0, 3), dtype=np.float32), "test") is None
