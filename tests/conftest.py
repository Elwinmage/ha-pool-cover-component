"""Shared fixtures for the pool_cover tests."""

from __future__ import annotations

import io
from collections.abc import Generator
from unittest.mock import AsyncMock, patch

import numpy as np
import pytest
from PIL import Image
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.pool_cover.const import (
    CONF_CAMERA,
    CONF_MODEL,
    CONF_REGIONS,
    DOMAIN,
)

CAMERA = "camera.pool"
LIGHT = "light.pool_spot"

WATER = (60, 80, 78)
COVER = (50, 52, 70)
DECK = (82, 75, 65)

POOL_REGION = {
    "name": "pool",
    "role": "water",
    "polygon": [[0.0, 0.0], [0.5, 0.0], [0.5, 1.0], [0.0, 1.0]],
}


def frame_bytes(pool_colour=WATER, size=(120, 200)) -> bytes:
    """Return a synthetic JPEG frame with the pool half painted as asked."""
    array = np.zeros((size[0], size[1], 3), dtype=np.uint8)
    array[:, :] = DECK
    array[:, : size[1] // 2] = pool_colour
    array[:, int(0.6 * size[1]) : int(0.9 * size[1])] = COVER
    buffer = io.BytesIO()
    Image.fromarray(array).save(buffer, format="PNG")
    return buffer.getvalue()


def chroma(colour) -> list[float]:
    """Return the (r, g) chromaticity of one colour."""
    total = sum(colour)
    return [colour[0] / total, colour[1] / total]


MODEL = {"water": chroma(WATER), "cover": chroma(COVER), "reject_distance": 0.06}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Let Home Assistant load the integration from custom_components."""
    return


@pytest.fixture(name="snapshot")
def fixture_snapshot(hass) -> Generator[AsyncMock]:
    """Patch the camera so every capture returns a synthetic frame."""
    # A real camera has a state; the coordinator checks it before asking for a
    # picture, so the fixture has to look like one.
    hass.states.async_set(CAMERA, "idle")
    hass.states.async_set("camera.spare", "idle")
    image = AsyncMock()
    image.content = frame_bytes()
    with patch(
        "custom_components.pool_cover.coordinator.camera.async_get_image",
        new=AsyncMock(return_value=image),
    ) as mocked:
        yield mocked


@pytest.fixture(name="entry")
def fixture_entry(hass) -> MockConfigEntry:
    """Return a configured entry with a region and a learned model."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Pool",
        unique_id=CAMERA,
        data={CONF_CAMERA: CAMERA},
        options={CONF_REGIONS: [POOL_REGION], CONF_MODEL: MODEL},
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture(name="blank_entry")
def fixture_blank_entry(hass) -> MockConfigEntry:
    """Return an entry with nothing configured beyond the camera."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Spare",
        unique_id="camera.spare",
        data={CONF_CAMERA: "camera.spare"},
        options={},
    )
    entry.add_to_hass(hass)
    return entry
