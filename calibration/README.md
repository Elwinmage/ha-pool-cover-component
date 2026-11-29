# Calibration samples

Put the reference snapshots in `samples/` (git-ignored) and name them:

```
<state>_<moment>_<free text>.jpg
```

| field | values | meaning |
|---|---|---|
| `state` | `on` | the cover is rolled out **over the pool** |
| | `off` | the cover is **stored** on the roller |
| `moment` | `day` | daylight, spotlight off |
| | `night` | spotlight on, as the integration will do it |

Example set, the minimum needed to calibrate both profiles:

```
samples/on_day_01.jpg     samples/off_day_01.jpg
samples/on_night_01.jpg   samples/off_night_01.jpg
```

More samples per class is better: include a rainy day, a sunny day with glare on
the water, and a frame with leaves floating on the cover.

## Capturing the night samples

Take them exactly the way the integration will:

1. turn the camera spotlight on;
2. wait two to three seconds, so the automatic exposure settles and the camera
   leaves its night mode;
3. grab the snapshot — grab a second one and keep that one;
4. turn the spotlight off.

A frame taken immediately after switching the light on is darker and less
saturated than the ones the integration will analyse, which would bias the
thresholds.

## Deriving the thresholds

```bash
python3 tools/calibrate.py calibration/detector.json calibration/samples/
```

It learns the two reference colours — water from the `off` images, cover from
the `on` images — prints their centroids and spread, and replays every labelled
image against the learned model. Add `--write` to store the result in
`detector.json`.

Until an `on` image exists, the cover reference is bootstrapped from a
`cover_sample` region placed over the stored cover. That is enough to get
started, but a cover seen rolled up is not lit like a cover lying flat on the
water, so replace it as soon as you have the real thing.
