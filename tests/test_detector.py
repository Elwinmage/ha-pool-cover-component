"""Tests of the colour detector on synthetic frames."""

from __future__ import annotations

from io import BytesIO

import numpy as np
import pytest
from PIL import Image

from custom_components.pool_cover.detector import (
    ColourModel,
    Detection,
    DetectorConfig,
    DetectorError,
    Roi,
    analyse,
    annotate,
    chromaticity,
    decode,
)

WATER = (60, 80, 78)  # teal pool water
COVER = (50, 52, 70)  # blue bubble cover
SHUTTER = (200, 205, 210)  # white slatted shutter
DECK = (82, 75, 65)  # warm wood, matching neither reference
DARK = (5, 5, 5)  # unlit

POOL = Roi("pool", "water", ((0.0, 0.0), (0.5, 0.0), (0.5, 1.0), (0.0, 1.0)))
SAMPLE = Roi("roller", "cover_sample", ((0.6, 0.0), (0.9, 0.0), (0.9, 1.0), (0.6, 1.0)))


def chroma_of(colour) -> tuple[float, float]:
    """Return the (r, g) chromaticity of a single RGB colour."""
    values = chromaticity(np.array([colour], dtype=np.float32))[0]
    return float(values[0]), float(values[1])


def model_for(cover=COVER, reject=0.06) -> ColourModel:
    """Build a model telling water apart from the given cover colour."""
    return ColourModel(water=(chroma_of(WATER),), cover=(chroma_of(cover),), reject_distance=reject)


def frame(pool_colour, size=(120, 200)):
    """Build a synthetic frame with the pool half painted as requested."""
    img = np.zeros((size[0], size[1], 3), dtype=np.uint8)
    img[:, :] = DECK
    img[:, : size[1] // 2] = pool_colour
    img[:, int(0.6 * size[1]) : int(0.9 * size[1])] = COVER
    return img


@pytest.fixture(name="config")
def fixture_config():
    """Return a configuration with one voting region and one sample region."""
    return DetectorConfig(rois=(POOL, SAMPLE), model=model_for())


def test_chromaticity_tolerates_black_pixels():
    """A pixel with no energy falls back to neutral grey instead of a NaN."""
    assert chromaticity(np.zeros((1, 3), dtype=np.float32))[0] == pytest.approx([1 / 3, 1 / 3])


def test_cover_stored(config):
    """Bare water in the pool region means the cover is stored."""
    result = analyse(frame(WATER), config)
    assert result.deployed is False
    assert result.score < 0.05
    assert result.reason == "ok"


def test_cover_deployed(config):
    """Cover colour over the pool region means the cover is deployed."""
    result = analyse(frame(COVER), config)
    assert result.deployed is True
    assert result.score > 0.95


def test_sample_region_does_not_vote(config):
    """Only water regions are analysed; the sample region is calibration data."""
    result = analyse(frame(WATER), config)
    assert [region.name for region in result.regions] == ["pool"]


def test_white_shutter_generalises():
    """The same machinery separates a white shutter from the same water."""
    config = DetectorConfig(rois=(POOL,), model=model_for(cover=SHUTTER, reject=0.08))
    assert analyse(frame(SHUTTER), config).deployed is True
    assert analyse(frame(WATER), config).deployed is False


def test_dark_frame_is_rejected(config):
    """A frame below the luminance floor leaves no usable pixel."""
    result = analyse(frame(DARK), config)
    assert result.deployed is None
    assert "too dark" in result.reason
    assert result.regions[0].rejected_ratio == 1.0
    assert result.regions[0].valid_ratio == 0.0


def test_unmatched_colour_is_rejected(config):
    """A pool full of something matching neither reference decides nothing."""
    result = analyse(frame(DECK), config)
    assert result.deployed is None
    assert "matches neither reference" in result.reason
    assert result.regions[0].rejected_ratio == 1.0
    assert result.regions[0].cover_ratio == 0.0


def test_tiny_region_is_reported():
    """A region too small to hold statistics is refused, not trusted."""
    tiny = Roi("tiny", "water", ((0.0, 0.0), (0.01, 0.0), (0.01, 0.01)))
    config = DetectorConfig(rois=(tiny,), model=model_for())
    result = analyse(frame(WATER), config)
    assert result.deployed is None
    assert "too small" in result.reason


def test_decode_accepts_bytes_and_pil():
    """Any frame representation decodes to the same array."""
    img = Image.fromarray(frame(WATER))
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


def test_invalid_model():
    """A model needs a positive radius and two distinguishable references."""
    with pytest.raises(DetectorError):
        ColourModel(water=((0.3, 0.3),), cover=((0.2, 0.3),), reject_distance=0.0)
    with pytest.raises(DetectorError):
        ColourModel(water=((0.3, 0.3),), cover=((0.3, 0.3),))
    with pytest.raises(DetectorError):
        ColourModel(water=(), cover=((0.3, 0.3),))


def test_invalid_configuration():
    """A configuration needs a water region and a sane luminance band."""
    with pytest.raises(DetectorError):
        DetectorConfig(rois=(SAMPLE,), model=model_for())
    with pytest.raises(DetectorError):
        DetectorConfig(rois=(POOL,), model=model_for(), min_luma=250.0, max_luma=10.0)


def test_model_learned_from_samples():
    """Centroids are medians, and the radius never exceeds the separation."""
    water = np.tile(np.array(chroma_of(WATER)), (100, 1))
    cover = np.tile(np.array(chroma_of(COVER)), (100, 1))
    water[0] = (0.9, 0.05)  # a stray pixel must not drag the centroid
    model = ColourModel.from_samples(water, cover)
    assert model.water[0] == pytest.approx(chroma_of(WATER), abs=1e-6)
    assert model.cover[0] == pytest.approx(chroma_of(COVER), abs=1e-6)
    assert model.separation > 0.0


def test_model_needs_both_samples():
    """Learning requires samples of both surfaces."""
    with pytest.raises(DetectorError):
        ColourModel.from_samples(np.zeros((0, 2)), np.ones((3, 2)))


def test_serialisation_roundtrip(config):
    """A configuration survives a trip through JSON."""
    assert DetectorConfig.from_dict(config.as_dict()) == config
    assert config.of_role("cover_sample") == (SAMPLE,)


def test_result_dicts(config):
    """Results expose JSON friendly dictionaries."""
    payload = analyse(frame(WATER), config).as_dict()
    assert payload["deployed"] is False
    assert payload["regions"][0]["valid_ratio"] == 1.0


def test_detection_defaults():
    """A detection can be built without regions."""
    assert Detection(0.5, None, "x").as_dict()["regions"] == []


def test_annotate_returns_an_image(config):
    """The debug overlay keeps the frame size and accepts a detection."""
    img = frame(WATER)
    detection = analyse(img, config)
    for annotated in (annotate(img, config), annotate(img, config, detection)):
        assert annotated.size == (img.shape[1], img.shape[0])


def test_annotate_handles_an_unlit_region(config):
    """A region with no usable pixel must not break the overlay."""
    assert annotate(frame(DARK), config, analyse(frame(DARK), config)) is not None


def test_several_samples_cover_several_conditions():
    """One sample per surface cannot span dawn, daylight and spotlight.

    This is the failure the multi-sample model exists for: a pool taught at
    night is unrecognisable in the morning until the morning is taught too.
    """
    morning_water = (90, 110, 70)  # greener, as the pool reads at dawn
    night = model_for()
    assert analyse(frame(morning_water), DetectorConfig(rois=(POOL,), model=night)).deployed is None

    taught = night.with_samples(water=chroma_of(morning_water))
    result = analyse(frame(morning_water), DetectorConfig(rois=(POOL,), model=taught))
    assert result.deployed is False
    assert result.reason == "ok"
    # The night reference still works; samples add up, they do not replace.
    assert analyse(frame(WATER), DetectorConfig(rois=(POOL,), model=taught)).deployed is False


def test_a_refusal_says_how_far_off_the_colour_is():
    """The reason carries the numbers needed to fix it."""
    config = DetectorConfig(rois=(POOL,), model=model_for())
    reason = analyse(frame((90, 110, 70)), config).reason
    assert "from water" in reason and "from cover" in reason and "tolerance" in reason
