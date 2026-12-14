"""Tests of the kind of cover: shutter, bubble cover, and the vote between them."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from custom_components.pool_cover.coordinator import PoolCoverCoordinator
from custom_components.pool_cover.detector import (
    ColourModel,
    Detection,
    DetectorConfig,
    DetectorError,
    Roi,
    analyse,
    annotate,
    chromaticity,
    explain,
    learn_from_click,
)
from custom_components.pool_cover.sensor import PoolCoverTypeSensor
from custom_components.pool_cover.tracker import CoverStateTracker

from .conftest import COVER, frame_bytes

WATER = (60, 80, 78)
BUBBLE = (50, 52, 70)
SHUTTER = (200, 205, 210)
DECK = (82, 75, 65)

POOL = Roi("pool", "water", ((0.0, 0.0), (0.5, 0.0), (0.5, 1.0), (0.0, 1.0)))
IN_POOL = (0.25, 0.5)

COVER_TYPE = "sensor.pool_cover_type"
BINARY = "binary_sensor.pool_cover_deployed"


def chroma_of(colour) -> tuple[float, float]:
    """Return the (r, g) chromaticity of a single RGB colour."""
    values = chromaticity(np.array([colour], dtype=np.float32))[0]
    return float(values[0]), float(values[1])


def frame(pool_colour, size=(120, 200)):
    """Build a frame with the pool painted as asked."""
    img = np.zeros((size[0], size[1], 3), dtype=np.uint8)
    img[:, :] = DECK
    img[:, : size[1] // 2] = pool_colour
    return img


@pytest.fixture(name="two_covers")
def fixture_two_covers():
    """Return a configuration knowing a shutter and a bubble cover."""
    model = ColourModel(
        water=(chroma_of(WATER),),
        cover=(chroma_of(SHUTTER), chroma_of(BUBBLE)),
        reject_distance=0.03,
        cover_types=("shutter", "bubble"),
    )
    return DetectorConfig(rois=(POOL,), model=model)


@pytest.fixture(name="bubble_only")
def fixture_bubble_only():
    """Return a configuration that knows the bubble cover only."""
    model = ColourModel(
        water=(chroma_of(WATER),),
        cover=(chroma_of(BUBBLE),),
        reject_distance=0.03,
        cover_types=("bubble",),
    )
    return DetectorConfig(rois=(POOL,), model=model)


# --- the model ---------------------------------------------------------------


def test_samples_without_a_kind_default_to_other():
    """A model stored before cover types existed still loads."""
    model = ColourModel.from_dict(
        {"water": chroma_of(WATER), "cover": [chroma_of(BUBBLE), chroma_of(SHUTTER)]}
    )
    assert model.cover_types == ("other", "other")
    assert model.type_counts == {"other": 2}


def test_kinds_survive_a_round_trip(two_covers):
    """The kinds are stored alongside the colours."""
    data = two_covers.model.as_dict()
    assert data["cover_types"] == ["shutter", "bubble"]
    assert ColourModel.from_dict(data) == two_covers.model


def test_one_kind_per_cover_sample():
    """A kind list that does not match the samples is refused."""
    with pytest.raises(DetectorError, match="exactly one cover type"):
        ColourModel(
            water=(chroma_of(WATER),),
            cover=(chroma_of(BUBBLE),),
            cover_types=("bubble", "shutter"),
        )


def test_unknown_kind_is_refused():
    """Only the kinds other components know how to draw are accepted."""
    with pytest.raises(DetectorError, match="unknown cover type: tarpaulin"):
        ColourModel(
            water=(chroma_of(WATER),), cover=(chroma_of(BUBBLE),), cover_types=("tarpaulin",)
        )


def test_adding_a_sample_records_its_kind(two_covers):
    """A new cover sample comes with its kind; a water sample adds none."""
    model = two_covers.model.with_samples(cover=chroma_of(BUBBLE), cover_type="bubble")
    assert model.type_counts == {"shutter": 1, "bubble": 2}
    assert model.with_samples(water=chroma_of(WATER)).cover_types == model.cover_types


def test_no_cover_pixel_no_vote(two_covers):
    """An empty set of cover pixels votes for nothing."""
    assert two_covers.model.cover_type_votes(np.zeros((0, 2))) == {}


# --- the vote ----------------------------------------------------------------


@pytest.mark.parametrize(("colour", "kind"), [(SHUTTER, "shutter"), (BUBBLE, "bubble")])
def test_the_frame_tells_which_cover_is_on(two_covers, colour, kind):
    """Cover pixels vote for the kind of their nearest reference."""
    result = analyse(frame(colour), two_covers)
    assert result.deployed is True
    assert result.cover_type == kind
    assert result.as_dict()["cover_type"] == kind
    assert set(result.regions[0].as_dict()["cover_types"]) == {kind}


def test_no_kind_while_the_pool_is_open(two_covers):
    """Bare water has no cover to name."""
    result = analyse(frame(WATER), two_covers)
    assert result.deployed is False
    assert result.cover_type is None


def test_annotated_frame_names_the_cover(two_covers):
    """The detection view writes the kind next to the state."""
    detection = analyse(frame(BUBBLE), two_covers)
    image = annotate(frame(BUBBLE), two_covers, detection)
    assert image.size == (200, 120)


def test_probe_names_the_nearest_cover(two_covers):
    """The probe says which cover a spot looks like."""
    report = explain(frame(SHUTTER), IN_POOL, two_covers, radius=0.03)
    assert report.verdict == "cover"
    assert report.cover_type == "shutter"
    assert report.as_dict()["cover_type"] == "shutter"


# --- teaching a second cover -------------------------------------------------


def test_teaching_a_second_kind(bubble_only):
    """The shutter, clicked on the water, joins the bubble cover."""
    result = learn_from_click(
        frame(SHUTTER), IN_POOL, bubble_only, radius=0.03, cover_type="shutter"
    )
    assert result.acceptable is True
    assert result.model.cover_types == ("bubble", "shutter")
    assert "(1 bubble, 1 shutter)" in result.message
    assert result.as_dict()["samples"]["types"] == {"bubble": 1, "shutter": 1}


def test_first_click_records_its_kind():
    """The very first click already labels the cover it sampled."""
    blank = DetectorConfig(rois=(POOL,))
    img = frame(WATER)
    img[:, int(0.6 * 200) : int(0.9 * 200)] = SHUTTER
    result = learn_from_click(img, (0.75, 0.5), blank, radius=0.03, cover_type="shutter")
    assert result.acceptable is True
    assert result.model.cover_types == ("shutter",)


def test_a_kind_too_close_to_another_is_refused(bubble_only):
    """Labelling the bubble cover as a shutter would only ever be outvoted."""
    result = learn_from_click(
        frame(BUBBLE), IN_POOL, bubble_only, radius=0.03, cover_type="shutter"
    )
    assert result.acceptable is False
    assert "reads as bubble rather than shutter" in result.message


# --- the filtered state -------------------------------------------------------


def covered(kind: str | None) -> Detection:
    """Build a detection of a covered pool."""
    return Detection(0.9, True, "ok", cover_type=kind)


def test_tracker_follows_the_kind_of_cover():
    """The kind is kept while the pool stays covered, and dropped once open."""
    tracker = CoverStateTracker(confirmations=2)
    tracker.update(Detection(0.0, False, "ok"))
    tracker.update(covered("bubble"))
    assert tracker.cover_type is None  # not confirmed yet
    tracker.update(covered("bubble"))
    assert tracker.cover_type == "bubble"
    assert tracker.as_dict()["cover_type"] == "bubble"

    tracker.update(Detection(0.0, None, "unusable"))
    assert tracker.state is True
    assert tracker.cover_type == "bubble"

    tracker.update(covered("shutter"))
    assert tracker.cover_type == "shutter"

    tracker.update(Detection(0.0, False, "ok"))
    tracker.update(Detection(0.0, False, "ok"))
    assert tracker.state is False
    assert tracker.cover_type is None

    deployed = CoverStateTracker(confirmations=1)
    deployed.update(covered("winter"))
    deployed.reset()
    assert deployed.cover_type is None


# --- entities and card commands -------------------------------------------------


async def test_cover_type_sensor(hass, entry, snapshot):
    """A covered pool reports its kind; a legacy model answers "other"."""
    coordinator = PoolCoverCoordinator(hass, entry)
    assert PoolCoverTypeSensor(coordinator).native_value is None

    snapshot.return_value.content = frame_bytes(COVER)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()

    state = hass.states.get(COVER_TYPE)
    assert state.state == "other"
    assert state.attributes["options"] == ["shutter", "bubble", "winter", "other"]
    assert hass.states.get(BINARY).attributes["cover_type"] == "other"


async def test_learn_with_a_kind(hass, entry, snapshot, hass_ws_client):
    """The card sends the kind of the clicked cover along with the click."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)

    await client.send_json_auto_id(
        {
            "type": "pool_cover/learn",
            "entry_id": entry.entry_id,
            "point": [0.75, 0.5],
            "radius": 0.03,
            "cover_type": "bubble",
        }
    )
    msg = await client.receive_json()
    await hass.async_block_till_done()
    assert msg["success"]
    assert msg["result"]["samples"]["types"] == {"other": 1, "bubble": 1}

    await client.send_json_auto_id({"type": "pool_cover/describe", "entry_id": entry.entry_id})
    described = (await client.receive_json())["result"]
    assert described["samples"]["types"] == {"other": 1, "bubble": 1}
    assert described["cover_types"] == ["shutter", "bubble", "winter", "other"]
    assert described["cover_type"] is None

    await client.send_json_auto_id(
        {
            "type": "pool_cover/learn",
            "entry_id": entry.entry_id,
            "point": [0.75, 0.5],
            "cover_type": "tarpaulin",
        }
    )
    refused = await client.receive_json()
    assert not refused["success"]
    assert refused["error"]["code"] == "invalid_format"


def test_detection_replace_keeps_the_kind(two_covers):
    """The kind is a plain field of the detection, carried by replace()."""
    detection = analyse(frame(BUBBLE), two_covers)
    assert replace(detection, reason="x").cover_type == "bubble"
