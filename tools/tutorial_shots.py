#!/usr/bin/env python3
"""Regenerate the screenshots of the tutorial in the README.

The real card (``www/pool-cover-card.js``) is loaded in a headless Chrome,
next to a stand-in for Home Assistant: a small HTTP server answering the
card's websocket commands with the real detector, and serving the frames the
camera entities would. Every state, score, message and tinted view in the
screenshots is therefore what the integration computes on those photos --
nothing is drawn by hand except the ring marking where the click landed.

The three photos in ``doc/images/tutorial/`` are invented scenes (one pool,
three states: open water, slatted shutter closed, bubble cover over the
water); no real installation appears in them.

Usage::

    pip install playwright && playwright install chromium
    python3 tools/tutorial_shots.py [--chrome /usr/bin/google-chrome]
"""

from __future__ import annotations

import argparse
import importlib.util
import io
import json
import sys
import threading
import types
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "custom_components" / "pool_cover"
IMAGES = ROOT / "doc" / "images" / "tutorial"

# Load const.py and detector.py on their own: importing the package would pull
# Home Assistant in through __init__.py, and the detector does not need it.
for name in ("custom_components", "custom_components.pool_cover"):
    stub = types.ModuleType(name)
    stub.__path__ = [str(PACKAGE)]
    sys.modules[name] = stub
for name in ("const", "detector"):
    spec = importlib.util.spec_from_file_location(
        f"custom_components.pool_cover.{name}", PACKAGE / f"{name}.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

from custom_components.pool_cover.const import (
    COVER_TYPES,
    DEFAULT_COVER_TYPE,
    DEFAULT_REJECT_DISTANCE,
    MAX_REJECT_DISTANCE,
    MIN_REJECT_DISTANCE,
)
from custom_components.pool_cover.detector import (
    DetectorConfig,
    analyse,
    annotate,
    explain,
    learn_from_click,
)

# Frame size of the photos, used to turn pixel coordinates into the
# normalised ones the card sends.
WIDTH, HEIGHT = 1344, 756

# The pool area clicked in the tutorial, kept well inside the coping.
POOL = [(215, 395), (560, 352), (1300, 548), (1300, 582), (1100, 725), (605, 735)]
ROLLER = (380, 315)  # the stored shutter, on its roller
ON_WATER = (800, 600)  # the middle of the pool
DEEP_END = (1150, 640)  # dark water at the deep end, read in the probe step

ENTITIES = {
    "camera": "camera.pool",
    "frame": "camera.pool_cover_analysed_frame",
    "debug": "camera.pool_cover_detection_view",
}


class FakeHome:
    """The slice of the integration the card talks to, around the real detector."""

    def __init__(self) -> None:
        """Start with an open pool, no region and no reference colour."""
        self.photos = {
            name: (IMAGES / f"photo_{name}.webp").read_bytes()
            for name in ("open", "shutter", "bubble")
        }
        self.scene = "open"
        self.frame: bytes | None = None
        self.regions: list[dict[str, Any]] = []
        self.model: dict[str, Any] | None = None
        self.tolerance = DEFAULT_REJECT_DISTANCE
        self.detection = None

    def config(self) -> DetectorConfig | None:
        """Build the detector configuration the way the coordinator does."""
        if not self.regions:
            return None
        payload: dict[str, Any] = {"rois": self.regions, "tolerance_hint": self.tolerance}
        if self.model:
            payload["model"] = {**self.model, "reject_distance": self.tolerance}
        return DetectorConfig.from_dict(payload)

    def take_frame(self) -> bytes:
        """Grab what the camera sees now."""
        self.frame = self.photos[self.scene]
        return self.frame

    def reanalyse(self) -> None:
        """Analyse the current frame, as the coordinator does after a change."""
        config = self.config()
        self.detection = analyse(self.frame, config) if self.frame and config else None

    # --- websocket commands ---------------------------------------------------

    def describe(self, _msg: dict[str, Any]) -> dict[str, Any]:
        """Answer pool_cover/describe."""
        samples = None
        if self.model:
            types: dict[str, int] = {}
            for kind in self.model["cover_types"]:
                types[kind] = types.get(kind, 0) + 1
            samples = {
                "water": len(self.model["water"]),
                "cover": len(self.model["cover"]),
                "types": types,
            }
        detection = self.detection.as_dict() if self.detection else None
        return {
            "camera_entity_id": ENTITIES["camera"],
            "frame_entity_id": ENTITIES["frame"],
            "debug_entity_id": ENTITIES["debug"],
            "light_entity_id": None,
            "has_frame": self.frame is not None,
            "regions": self.regions,
            "model": self.model,
            "samples": samples,
            "tolerance": self.tolerance,
            "tolerance_range": [MIN_REJECT_DISTANCE, MAX_REJECT_DISTANCE],
            "detection": detection,
            # Shown as confirmed: the hysteresis filter is not part of the tour.
            "deployed": detection["deployed"] if detection else None,
            "cover_type": detection["cover_type"] if detection else None,
            "cover_types": list(COVER_TYPES),
            "at_night": False,
            "tracker": {},
        }

    def capture(self, _msg: dict[str, Any]) -> dict[str, Any]:
        """Answer pool_cover/capture."""
        self.take_frame()
        self.reanalyse()
        detection = self.detection.as_dict() if self.detection else None
        return {
            "lit": False,
            "deployed": detection and detection["deployed"],
            "detection": detection,
        }

    def set_regions(self, msg: dict[str, Any]) -> dict[str, Any]:
        """Answer pool_cover/set_regions."""
        self.regions = msg["regions"]
        self.reanalyse()
        return {"regions": self.regions}

    def set_tolerance(self, msg: dict[str, Any]) -> dict[str, Any]:
        """Answer pool_cover/set_tolerance."""
        self.tolerance = float(msg["tolerance"])
        self.reanalyse()
        return {"tolerance": self.tolerance}

    def learn(self, msg: dict[str, Any]) -> dict[str, Any]:
        """Answer pool_cover/learn."""
        result = learn_from_click(
            self.take_frame(),
            tuple(msg["point"]),
            self.config(),
            cover_type=msg.get("cover_type", DEFAULT_COVER_TYPE),
        )
        stored = bool(result.acceptable and result.model is not None)
        if stored:
            self.model = result.model.as_dict()
        self.reanalyse()
        return {**result.as_dict(), "stored": stored}

    def explain(self, msg: dict[str, Any]) -> dict[str, Any]:
        """Answer pool_cover/explain."""
        return explain(self.frame, tuple(msg["point"]), self.config()).as_dict()

    def forget_colours(self, _msg: dict[str, Any]) -> dict[str, Any]:
        """Answer pool_cover/forget_colours."""
        self.model = None
        self.reanalyse()
        return {"model": None}

    def camera(self, entity_id: str) -> tuple[bytes, str]:
        """Return the image a camera entity serves."""
        frame = self.frame or self.photos[self.scene]
        if entity_id == ENTITIES["debug"] and (config := self.config()) and self.model:
            buffer = io.BytesIO()
            annotate(frame, replace(config), self.detection).save(buffer, format="PNG")
            return buffer.getvalue(), "image/png"
        return frame, "image/webp"


PAGE = """<!doctype html>
<html><head><meta charset="utf-8">
<style>
  :root {
    --primary-color: #03a9f4; --text-primary-color: #fff;
    --primary-text-color: #212121; --secondary-text-color: #727272;
    --card-background-color: #fff; --divider-color: rgba(0, 0, 0, .12);
    --warning-color: #ff9800; --state-binary_sensor-active-color: #3b82f6;
  }
  body { margin: 0; padding: 16px; background: #fafafa; width: 680px;
         font-family: Roboto, "Noto Sans", "DejaVu Sans", sans-serif; font-size: 14px;
         color: var(--primary-text-color); }
</style>
<script>
  // Minimal ha-card, so the card is laid out as in a dashboard.
  customElements.define("ha-card", class extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" }).innerHTML =
        "<style>:host{display:block;background:var(--card-background-color);" +
        "border-radius:12px;border:1px solid var(--divider-color)}</style><slot></slot>";
    }
  });
  // The part of the hass object the card uses: camera tokens and callWS.
  window.makeHass = () => ({
    states: Object.fromEntries(ENTITIES.map((id) => [id, { attributes: { access_token: "t" } }])),
    callWS: (msg) =>
      fetch("/ws", { method: "POST", body: JSON.stringify(msg) })
        .then((r) => r.json())
        .then((j) => (j.error ? Promise.reject(j.error) : j.result)),
  });
</script>
<script src="/card.js"></script>
</head><body><pool-cover-card></pool-cover-card>
<script>
  const card = document.querySelector("pool-cover-card");
  card.setConfig({ entry_id: "demo", title: "Pool" });
  card.hass = makeHass();
</script>
</body></html>
"""


def serve(home: FakeHome) -> ThreadingHTTPServer:
    """Start the stand-in for Home Assistant on a free local port."""
    card = (PACKAGE / "www" / "pool-cover-card.js").read_bytes()
    page = PAGE.replace("ENTITIES", json.dumps(list(ENTITIES.values()))).encode()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args: Any) -> None:
            """Keep the console quiet."""

        def reply(self, body: bytes, kind: str) -> None:
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            path = self.path.split("?")[0]
            if path == "/":
                self.reply(page, "text/html")
            elif path == "/card.js":
                self.reply(card, "text/javascript")
            elif path.startswith("/api/camera_proxy/"):
                self.reply(*home.camera(path.rsplit("/", 1)[1]))
            else:
                self.send_error(404)

        def do_POST(self) -> None:
            msg = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            command = msg["type"].split("/", 1)[1]
            try:
                answer = {"result": getattr(home, command)(msg)}
            except Exception as err:  # reported to the card as HA would
                answer = {"error": {"code": "command_failed", "message": str(err)}}
            self.reply(json.dumps(answer).encode(), "application/json")

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


class Tour:
    """Drive the card in the browser and save one screenshot per step."""

    def __init__(self, page: Any, home: FakeHome, out: Path) -> None:
        """Keep the page and the fake home together."""
        self.page, self.home, self.out = page, home, out

    def card(self, selector: str) -> Any:
        """Return an element inside the card's shadow root."""
        return self.page.locator(f"pool-cover-card {selector}").first

    def settle(self) -> None:
        """Wait for the card to finish its call and its image to load."""
        self.page.wait_for_function(
            """() => {
              const card = document.querySelector("pool-cover-card");
              const img = card.shadowRoot.querySelector(".frame img");
              return !card._busy && card._info && img && img.complete && img.naturalWidth > 0;
            }"""
        )
        self.page.wait_for_timeout(150)

    def mode(self, label: str) -> None:
        """Switch the card to one of its modes."""
        self.card(f".modes button:text-is('{label}')").click()
        self.settle()

    def button(self, label: str) -> None:
        """Press a button of the card by its label."""
        self.card(f"button:text-is('{label}')").click()
        self.settle()

    def cover_type(self, kind: str) -> None:
        """Pick the kind of cover the next click teaches."""
        self.card(".kind select").select_option(kind)

    def click_frame(self, point: tuple[int, int]) -> tuple[float, float]:
        """Click the frame at a pixel of the photo; return where, in the page."""
        box = self.card(".frame img").bounding_box()
        x = box["x"] + point[0] / WIDTH * box["width"]
        y = box["y"] + point[1] / HEIGHT * box["height"]
        self.page.mouse.click(x, y)
        return x, y

    def shot(self, name: str, marks: tuple[tuple[float, float], ...] = ()) -> None:
        """Save the card as a WebP, with a ring where each click landed."""
        self.settle()
        element = self.page.locator("pool-cover-card")
        box = element.bounding_box()
        image = Image.open(io.BytesIO(element.screenshot())).convert("RGB")
        scale = image.width / box["width"]
        draw = ImageDraw.Draw(image)
        for x, y in marks:
            cx, cy, r = (x - box["x"]) * scale, (y - box["y"]) * scale, 11 * scale
            draw.ellipse(
                (cx - r, cy - r, cx + r, cy + r), outline=(255, 214, 0), width=round(3 * scale)
            )
            draw.ellipse(
                (cx - 2.5 * scale, cy - 2.5 * scale, cx + 2.5 * scale, cy + 2.5 * scale),
                fill=(255, 214, 0),
            )
        image.save(self.out / f"{name}.webp", quality=82, method=6)
        print(f"  {name}.webp")

    def run(self) -> None:
        """Play the tutorial from an empty setup to a calibrated pool."""
        home = self.home

        # 1. A first frame, then the outline of the water.
        home.scene = "open"
        self.button("Measure now")
        self.mode("Pool area")
        marks = tuple(self.click_frame(point) for point in POOL)
        self.settle()
        self.shot("01_pool_area")
        self.card(".actions button").first.click()  # Close the area
        self.settle()

        # 2. The stored shutter, clicked outside the area: water and cover at once.
        self.cover_type("shutter")
        mark = self.click_frame(ROLLER)
        self.settle()
        self.shot("02_colour_stored", (mark,))

        # 3. The shutter closed over the water, clicked on the water.
        home.scene = "shutter"
        mark = self.click_frame(ON_WATER)
        self.settle()
        self.shot("03_colour_shutter", (mark,))

        # 4. The bubble cover, never taught yet: nothing matches.
        home.scene = "bubble"
        self.button("Measure now")
        self.mode("View")
        self.shot("04_bubble_unknown")

        # 5. Taught by one click, it becomes a second kind of cover.
        self.mode("Reference colour")
        self.cover_type("bubble")
        mark = self.click_frame(ON_WATER)
        self.settle()
        self.shot("05_colour_bubble", (mark,))

        # 6. The three states in the detection view.
        for scene in ("open", "shutter", "bubble"):
            home.scene = scene
            self.button("Measure now")
            self.mode("View")
            self.shot(f"06_view_{scene}")

        # 7. Probing the dark water at the deep end.
        home.scene = "open"
        self.button("Measure now")
        self.mode("Probe")
        mark = self.click_frame(DEEP_END)
        self.settle()
        self.shot("07_probe_deep_end", (mark,))
        del marks


def main() -> int:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--chrome", help="Chrome or Chromium binary, instead of Playwright's")
    parser.add_argument("--out", type=Path, default=IMAGES)
    args = parser.parse_args()

    from playwright.sync_api import sync_playwright

    args.out.mkdir(parents=True, exist_ok=True)
    home = FakeHome()
    server = serve(home)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chrome)
        page = browser.new_page(viewport={"width": 712, "height": 900}, device_scale_factor=1.5)
        page.goto(f"http://127.0.0.1:{server.server_port}/")
        Tour(page, home, args.out).run()
        browser.close()
    server.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
