"""Tests of the colour detector on synthetic frames."""

from __future__ import annotations

import numpy as np
import pytest

from custom_components.pool_cover.detector import (
    Detection,
    DetectorConfig,
    DetectorError,
    Roi,
    analyse,
    annotate,
    chromaticity_metric,
    decode,
)

WATER = (60, 80, 78)  # teal, green dominant
COVER = (50, 52, 70)  # blue bubble cover
DECK = (82, 75, 65)  # warm wood
DARK = (5, 5, 5)  # unlit

POOL = Roi("pool", "water", ((0.0, 0.0), (0.5, 0.0), (0.5, 1.0), (0.0, 1.0)))
ROLLER = Roi("roller", "roller", ((0.6, 0.0), (0.9, 0.0), (0.9, 1.0), (0.6, 1.0)))


def frame(pool_colour, roller_colour, size=(120, 200)):
    """Build a synthetic frame with the two regions painted as requested."""
    img = np.zeros((size[0], size[1], 3), dtype=np.uint8)
    img[:, :] = DECK
    img[:, : size[1] // 2] = pool_colour
    img[:, int(0.6 * size[1]) : int(0.9 * size[1])] = roller_colour
    return img


@pytest.fixture(name="config")
def fixture_config():
    """Return a two region configuration using the default thresholds."""
    return DetectorConfig(rois=(POOL, ROLLER))


def test_metric_sign_separates_water_from_cover():
    """Water is green dominant (negative) and the cover blue (positive)."""
    values = chromaticity_metric(np.array([WATER, COVER, DECK], dtype=np.float32))
    assert values[0] < 0 < values[1]
    assert values[2] < 0


def test_metric_tolerates_black_pixels():
    """A pixel with no energy must not produce a NaN."""
    assert chromaticity_metric(np.zeros((1, 3), dtype=np.float32))[0] == 0.0


def test_cover_stored(config):
    """Water in the pool and cover on the roller means stored."""
    result = analyse(frame(WATER, COVER), config)
    assert result.deployed is False
    assert result.score < 0.2
    assert result.reason == "ok"


def test_cover_deployed(config):
    """Cover over the pool and a bare roller means deployed."""
    result = analyse(frame(COVER, DECK), config)
    assert result.deployed is True
    assert result.score > 0.8


def test_regions_disagreeing_give_unknown(config):
    """Cover seen in both regions at once cannot be trusted."""
    result = analyse(frame(COVER, COVER), config)
    assert result.deployed is None
    assert "disagree" in result.reason


def test_dark_frame_is_rejected(config):
    """A frame below the luminance floor yields no usable pixel."""
    result = analyse(frame(DARK, DARK), config)
    assert result.deployed is None
    assert "unusable" in result.reason


def test_water_only_configuration():
    """The roller region is optional."""
    config = DetectorConfig(rois=(POOL,))
    assert analyse(frame(COVER, DECK), config).deployed is True
    assert analyse(frame(WATER, DECK), config).reason == "water region only"


def test_roi_accepts_bytes_and_pil():
    """Any frame representation decodes to the same array."""
    from io import BytesIO

    from PIL import Image

    img = Image.fromarray(frame(WATER, COVER))
    buf = BytesIO()
    img.save(buf, format="PNG")
    assert np.array_equal(decode(buf.getvalue()), decode(img))


def test_decode_rejects_grayscale():
    """A two dimensional array is not a usable frame."""
    with pytest.raises(DetectorError):
        decode(np.zeros((4, 4), dtype=np.uint8))


@pytest.mark.parametrize(
    "kwargs",
    [
        {"role": "unknown"},
        {"polygon": ((0.0, 0.0), (1.0, 1.0))},
        {"polygon": ((0.0, 0.0), (1.2, 0.0), (1.0, 1.0))},
    ],
)
def test_invalid_roi(kwargs):
    """Malformed regions are refused at build time."""
    base = {"name": "x", "role": "water", "polygon": POOL.polygon}
    with pytest.raises(DetectorError):
        Roi(**{**base, **kwargs})


def test_invalid_configuration():
    """A configuration without a water region or with a broken band is refused."""
    with pytest.raises(DetectorError):
        DetectorConfig(rois=())
    with pytest.raises(DetectorError):
        DetectorConfig(rois=(ROLLER,))
    with pytest.raises(DetectorError):
        DetectorConfig(rois=(POOL,), min_luma=250.0, max_luma=10.0)


def test_serialisation_roundtrip(config):
    """A configuration survives a trip through JSON."""
    restored = DetectorConfig.from_dict(config.as_dict())
    assert restored == config
    assert config.of_role("roller") == (ROLLER,)


def test_result_dicts(config):
    """Results expose JSON friendly dictionaries."""
    result = analyse(frame(WATER, COVER), config)
    payload = result.as_dict()
    assert payload["deployed"] is False
    assert {r["name"] for r in payload["regions"]} == {"pool", "roller"}
    assert payload["regions"][0]["valid_ratio"] == 1.0


def test_tiny_region_is_reported():
    """A polygon too small to hold statistics is refused, not trusted."""
    tiny = Roi("tiny", "water", ((0.0, 0.0), (0.001, 0.0), (0.001, 0.001)))
    config = DetectorConfig(rois=(tiny,))
    result = analyse(frame(WATER, COVER), config)
    assert result.deployed is None


def test_annotate_returns_an_image(config):
    """The debug overlay keeps the frame size and accepts a detection."""
    img = frame(WATER, COVER)
    detection = analyse(img, config)
    for annotated in (annotate(img, config), annotate(img, config, detection)):
        assert annotated.size == (img.shape[1], img.shape[0])


def test_annotate_skips_empty_regions(config):
    """An out of frame region must not break the overlay."""
    tiny = Roi("tiny", "roller", ((0.0, 0.0), (0.001, 0.0), (0.001, 0.001)))
    cfg = DetectorConfig(rois=(*config.rois, tiny))
    assert annotate(frame(WATER, COVER), cfg) is not None


def test_detection_defaults():
    """A detection can be built without regions."""
    assert Detection(0.5, None, "x").as_dict()["regions"] == []
