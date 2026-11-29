# Pool Cover Detection

Tell Home Assistant whether the blue bubble cover is **rolled out over the
pool** or **stored on the roller**, using nothing but a snapshot from a camera
that already watches the pool.

No extra hardware, no contact sensor on the roller: the decision is made on the
colour of the water surface.

## How it works

The detector works on normalised chromaticity, so it does not care about the
global exposure of the camera. For every pixel `r, g, b = R, G, B / (R+G+B)`,
and the discriminating metric is:

```
m = r - 2g + b
```

Negative for green dominant surfaces (the pool water), positive for blue
dominant ones (the cover). Measured on a night snapshot of the real pool:

| surface | p5 | median | p95 |
|---|---|---|---|
| water | −0.127 | **−0.079** | −0.003 |
| cover | −0.038 | **+0.079** | +0.217 |

The two populations sit on either side of zero, which is why the test is *green
versus blue* rather than *blue versus not blue*: the water of an outdoor pool is
teal, and plain "is it blue" confuses it with the cover as soon as the sky is
reflected in it.

Two regions of interest are evaluated, and they carry **opposite** signals:

- `water` — the pool surface: mostly cover pixels when the cover is rolled out;
- `roller` — the storage roller: mostly cover pixels when the cover is stored,
  mostly bare deck otherwise.

Because they disagree by construction, a contradiction between the two means
something unexpected is in the frame (rain, frost, an object on the deck) and
the state is reported as unknown instead of guessed.

Pixels that are burnt out (specular reflection of the spotlight on the water) or
unlit are dropped before the vote, and a region with too few usable pixels left
invalidates the whole frame.

On top of the per-frame detection, `tracker.py` applies a two-threshold
hysteresis plus a confirmation count, so a bird or a wave cannot flip the state.

## Status

This repository currently ships the **detection engine and the calibration
tools**. The Home Assistant layer — config flow, coordinator, spotlight
sequencing, `binary_sensor` / `sensor` / debug `camera` entities — is next, once
the thresholds are confirmed against a full set of labelled snapshots.

The integration is therefore **not loadable yet**; do not copy it into
`config/custom_components` for now.

## Calibration workflow

1. Capture at least four labelled snapshots, see
   [`calibration/README.md`](calibration/README.md).
2. Open `tools/roi_picker.html` in a browser, drop one snapshot on it, click the
   corners of the pool surface and of the roller, and save the exported JSON as
   `calibration/rois.json`. Coordinates are relative to the frame, so the file
   survives a resolution change of the stream.
3. Derive the thresholds:
   ```bash
   python3 tools/calibrate.py calibration/rois.json calibration/samples/
   ```
4. Check one frame visually, the overlay tints cover pixels magenta and water
   pixels green:
   ```bash
   python3 tools/preview.py calibration/rois.json some_snapshot.jpg
   ```

## Tests

```bash
python3 -m pytest tests --cov=custom_components/pool_cover
```
