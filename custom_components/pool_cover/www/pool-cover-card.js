/*
 * Lovelace card for the pool_cover integration.
 *
 * Three things happen here, and nothing else: outlining the pool, picking the
 * reference colours by clicking the cover, and widening or tightening the
 * tolerance between a reference colour and what counts as a match. Every
 * decision is taken by the integration; the card only sends clicks and draws
 * what comes back.
 */

const CARD_VERSION = "0.2.0";

const MODES = [
  { id: "view", label: "View", hint: "The analysed frame: cover in magenta, water in green, rejected pixels in orange." },
  { id: "region", label: "Pool area", hint: "Click the corners of the water, then close the shape. Stay well inside the pool, away from the coping and from the band where the sky reflects." },
  { id: "colour", label: "Reference colour", hint: "Click the cover. Inside the pool area means it is lying on the water; outside means it is stored, and the bare water is learned at the same time." },
  { id: "probe", label: "Probe", hint: "Click anywhere to see how that spot is read and how close the call was." },
];

const STATE_LABEL = { true: "Deployed", false: "Stored", null: "Unknown" };

class PoolCoverCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._mode = "view";
    this._points = [];
    this._info = null;
    this._message = null;
    this._busy = false;
    this._built = false;
  }

  static getConfigElement() {
    return document.createElement("pool-cover-card-editor");
  }

  static getStubConfig() {
    return { entry_id: "" };
  }

  setConfig(config) {
    if (!config || !config.entry_id) {
      throw new Error("Pick a pool in the card options.");
    }
    this._config = config;
    this._info = null;
  }

  getCardSize() {
    return 8;
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this._refresh();
    this._render();
  }

  async _call(type, payload = {}) {
    return this._hass.callWS({ type: `pool_cover/${type}`, entry_id: this._config.entry_id, ...payload });
  }

  async _refresh() {
    try {
      this._info = await this._call("describe");
      this._message = null;
    } catch (err) {
      this._message = { level: "error", text: err.message || String(err) };
    }
    this._render();
  }

  /* ---------------------------------------------------------------- actions */

  async _guard(action) {
    if (this._busy) return;
    this._busy = true;
    this._render();
    try {
      await action();
    } catch (err) {
      this._message = { level: "error", text: err.message || String(err) };
    } finally {
      this._busy = false;
      await this._refresh();
    }
  }

  _closeRegion() {
    if (this._points.length < 3) {
      this._message = { level: "warn", text: "A region needs at least three points." };
      this._render();
      return;
    }
    const polygon = this._points.map((p) => [Number(p[0].toFixed(4)), Number(p[1].toFixed(4))]);
    this._points = [];
    this._guard(async () => {
      await this._call("set_regions", {
        regions: [{ name: "pool", role: "water", polygon }],
      });
      this._message = { level: "ok", text: "Pool area saved." };
      this._mode = "colour";
    });
  }

  _learn(point) {
    this._guard(async () => {
      const result = await this._call("learn", { point });
      this._message = {
        level: result.acceptable ? (result.stored ? "ok" : "warn") : "error",
        text: result.message,
        detail: result,
      };
    });
  }

  _probe(point) {
    this._guard(async () => {
      const report = await this._call("explain", { point });
      this._message = {
        level: "ok",
        text: `${report.verdict} — water ${report.to_water.toFixed(3)}, cover ${report.to_cover.toFixed(3)}`,
        detail: report,
      };
    });
  }

  _setTolerance(value) {
    this._guard(async () => {
      await this._call("set_tolerance", { tolerance: Number(value) });
      this._message = { level: "ok", text: `Tolerance set to ${Number(value).toFixed(3)}.` };
    });
  }

  _onImageClick(event) {
    const image = this.shadowRoot.querySelector(".frame img");
    if (!image || this._busy) return;
    const rect = image.getBoundingClientRect();
    const point = [(event.clientX - rect.left) / rect.width, (event.clientY - rect.top) / rect.height];
    if (point[0] < 0 || point[0] > 1 || point[1] < 0 || point[1] > 1) return;

    if (this._mode === "region") {
      this._points.push(point);
      this._render();
    } else if (this._mode === "colour") {
      this._learn(point);
    } else if (this._mode === "probe") {
      this._probe(point);
    }
  }

  /* ---------------------------------------------------------------- drawing */

  _imageUrl() {
    const info = this._info;
    if (!info) return null;
    // The annotated view only makes sense once there is something to annotate.
    const annotated = this._mode === "view" && info.debug_entity_id && info.model;
    const entity = annotated ? info.debug_entity_id : info.camera_entity_id;
    const state = this._hass.states[entity];
    if (!state || !state.attributes.access_token) return null;
    return `/api/camera_proxy/${entity}?token=${state.attributes.access_token}&_=${this._stamp || 0}`;
  }

  _paint() {
    const canvas = this.shadowRoot.querySelector("canvas");
    const image = this.shadowRoot.querySelector(".frame img");
    if (!canvas || !image || !image.clientWidth) return;
    canvas.width = image.clientWidth;
    canvas.height = image.clientHeight;
    const ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    const stored = (this._info && this._info.regions) || [];
    for (const region of stored) this._outline(ctx, region.polygon, "#ff5252", region.name);
    if (this._points.length) this._outline(ctx, this._points, "#ffd000", null);
  }

  _outline(ctx, polygon, colour, label) {
    if (!polygon.length) return;
    const canvas = ctx.canvas;
    ctx.lineWidth = 2;
    ctx.strokeStyle = colour;
    ctx.fillStyle = `${colour}22`;
    ctx.beginPath();
    polygon.forEach(([x, y], index) => {
      const px = x * canvas.width;
      const py = y * canvas.height;
      if (index) ctx.lineTo(px, py);
      else ctx.moveTo(px, py);
    });
    if (polygon.length > 2) {
      ctx.closePath();
      ctx.fill();
    }
    ctx.stroke();
    ctx.fillStyle = colour;
    for (const [x, y] of polygon) {
      ctx.beginPath();
      ctx.arc(x * canvas.width, y * canvas.height, 4, 0, 7);
      ctx.fill();
    }
    if (label) ctx.fillText(label, polygon[0][0] * canvas.width + 6, polygon[0][1] * canvas.height - 6);
  }

  /* ----------------------------------------------------------------- render */

  _build() {
    this.shadowRoot.innerHTML = `
      <style>
        ha-card { padding: 12px 12px 16px; }
        .head { display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; margin-bottom: 8px; }
        .title { font-size: 1.1rem; font-weight: 500; }
        .state { font-weight: 600; }
        .state.on { color: var(--state-binary_sensor-active-color, #3b82f6); }
        .state.off { color: var(--secondary-text-color); }
        .state.unknown { color: var(--warning-color, #f59e0b); }
        .score { color: var(--secondary-text-color); }
        .frame { position: relative; line-height: 0; border-radius: 8px; overflow: hidden; background: #0003; }
        .frame img { width: 100%; display: block; }
        .frame canvas { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }
        .frame.pick { cursor: crosshair; }
        .modes { display: flex; gap: 6px; flex-wrap: wrap; margin: 10px 0 6px; }
        button { font: inherit; border: 1px solid var(--divider-color); background: var(--card-background-color);
                 color: var(--primary-text-color); border-radius: 16px; padding: 5px 12px; cursor: pointer; }
        button[aria-pressed="true"] { background: var(--primary-color); color: var(--text-primary-color); border-color: transparent; }
        button:disabled { opacity: .5; cursor: default; }
        .hint { color: var(--secondary-text-color); font-size: .85rem; margin: 4px 0 8px; }
        .row { display: flex; align-items: center; gap: 10px; margin-top: 10px; flex-wrap: wrap; }
        input[type=range] { flex: 1 1 160px; }
        .msg { margin-top: 10px; padding: 8px 10px; border-radius: 6px; font-size: .9rem; }
        .msg.ok { background: #10b98122; }
        .msg.warn { background: #f59e0b22; }
        .msg.error { background: #ef444422; }
        .empty { padding: 18px 4px; color: var(--secondary-text-color); }
      </style>
      <ha-card>
        <div class="head">
          <span class="title"></span>
          <span class="state"></span>
          <span class="score"></span>
        </div>
        <div class="frame"><img alt=""><canvas></canvas></div>
        <div class="modes"></div>
        <div class="hint"></div>
        <div class="actions row"></div>
        <div class="tolerance row"></div>
        <div class="msg" hidden></div>
      </ha-card>
    `;
    this.shadowRoot.querySelector(".frame").addEventListener("click", (e) => this._onImageClick(e));
    const img = this.shadowRoot.querySelector(".frame img");
    img.addEventListener("load", () => this._paint());
    this._built = true;
  }

  _render() {
    if (!this._hass || !this._config) return;
    if (!this._built) this._build();
    const root = this.shadowRoot;
    const info = this._info;

    root.querySelector(".title").textContent =
      this._config.title || (info && info.camera_entity_id) || "Pool cover";

    const deployed = info ? info.deployed : undefined;
    const label = STATE_LABEL[String(deployed)] || "…";
    const stateEl = root.querySelector(".state");
    stateEl.textContent = label;
    stateEl.className = `state ${deployed === true ? "on" : deployed === false ? "off" : "unknown"}`;
    root.querySelector(".score").textContent =
      info && info.detection ? `score ${(info.detection.score * 100).toFixed(0)} %` : "";

    const url = this._imageUrl();
    const img = root.querySelector(".frame img");
    if (url && img.getAttribute("src") !== url) img.setAttribute("src", url);
    root.querySelector(".frame").classList.toggle("pick", this._mode !== "view");

    const modes = root.querySelector(".modes");
    modes.innerHTML = "";
    for (const mode of MODES) {
      const button = document.createElement("button");
      button.textContent = mode.label;
      button.setAttribute("aria-pressed", String(this._mode === mode.id));
      button.disabled = this._busy;
      button.addEventListener("click", () => {
        this._mode = mode.id;
        this._points = [];
        this._stamp = Date.now();
        this._render();
      });
      modes.appendChild(button);
    }
    root.querySelector(".hint").textContent = MODES.find((m) => m.id === this._mode).hint;

    this._renderActions(root.querySelector(".actions"));
    this._renderTolerance(root.querySelector(".tolerance"));

    const msg = root.querySelector(".msg");
    if (this._message) {
      msg.hidden = false;
      msg.className = `msg ${this._message.level}`;
      msg.textContent = this._message.text;
    } else {
      msg.hidden = true;
    }
    this._paint();
  }

  _renderActions(host) {
    host.innerHTML = "";
    if (this._mode !== "region") return;
    const add = (label, handler, disabled) => {
      const button = document.createElement("button");
      button.textContent = label;
      button.disabled = this._busy || disabled;
      button.addEventListener("click", handler);
      host.appendChild(button);
      return button;
    };
    add(`Close the area (${this._points.length} points)`, () => this._closeRegion(), this._points.length < 3);
    add("Undo point", () => {
      this._points.pop();
      this._render();
    }, !this._points.length);
    add("Clear", () => {
      this._points = [];
      this._guard(async () => {
        await this._call("set_regions", { regions: [] });
        this._message = { level: "warn", text: "Pool area cleared." };
      });
    });
  }

  _renderTolerance(host) {
    host.innerHTML = "";
    if (!this._info || this._mode === "region") return;
    const [min, max] = this._info.tolerance_range;
    const label = document.createElement("span");
    label.textContent = `Tolerance ${this._info.tolerance.toFixed(3)}`;
    const slider = document.createElement("input");
    slider.type = "range";
    slider.min = min;
    slider.max = max;
    slider.step = 0.005;
    slider.value = this._info.tolerance;
    slider.disabled = this._busy || !this._info.model;
    slider.addEventListener("input", () => {
      label.textContent = `Tolerance ${Number(slider.value).toFixed(3)}`;
    });
    slider.addEventListener("change", () => this._setTolerance(slider.value));
    host.append(label, slider);
    if (!this._info.model) {
      const note = document.createElement("span");
      note.className = "hint";
      note.textContent = "Pick a reference colour first.";
      host.appendChild(note);
    }
  }
}

class PoolCoverCardEditor extends HTMLElement {
  setConfig(config) {
    this._config = { ...config };
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  async _render() {
    if (!this._hass || !this._config) return;
    if (!this._entries) {
      this._entries = await this._hass.callWS({ type: "pool_cover/entries" });
    }
    this.innerHTML = "";
    const select = document.createElement("select");
    const none = document.createElement("option");
    none.value = "";
    none.textContent = "Pick a pool…";
    select.appendChild(none);
    for (const entry of this._entries) {
      const option = document.createElement("option");
      option.value = entry.entry_id;
      option.textContent = `${entry.title} (${entry.camera_entity_id})`;
      option.selected = entry.entry_id === this._config.entry_id;
      select.appendChild(option);
    }
    select.addEventListener("change", () => {
      this._config = { ...this._config, entry_id: select.value };
      this.dispatchEvent(
        new CustomEvent("config-changed", { detail: { config: this._config }, bubbles: true, composed: true })
      );
    });
    this.appendChild(select);
  }
}

customElements.define("pool-cover-card", PoolCoverCard);
customElements.define("pool-cover-card-editor", PoolCoverCardEditor);

window.customCards = window.customCards || [];
window.customCards.push({
  type: "pool-cover-card",
  name: "Pool Cover",
  description: "Outline the pool, pick the reference colours, tune the tolerance.",
  preview: false,
  documentationURL: "https://github.com/elwinmage/ha-pool-cover-component",
});

console.info(`%c POOL-COVER-CARD %c ${CARD_VERSION} `, "color:#fff;background:#0e7490", "color:#0e7490;background:#fff");
