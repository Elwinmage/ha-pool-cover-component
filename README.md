# Pool Cover Detection
> <a href="https://elwinmage.github.io/elwintech/en/"><img src="https://raw.githubusercontent.com/Elwinmage/elwintech/main/assets/icones/ha-house-view-component.webp" height="24" align="absmiddle" alt="ElwinTech" /></a> Part of [**ElwinTech**](https://elwinmage.github.io/elwintech/en/) — the whole house in Home Assistant, with its animated 3D view: building, water, aquarium, maintenance and infrastructure.

Tell Home Assistant whether the pool cover is **rolled out over the water** or
**stored away**, using nothing but a snapshot from a camera that already
watches the pool.

No extra hardware, no contact sensor: the decision is made on the colour of the
water surface.

## How it works

Every pixel of the pool surface is classified against two reference colours
learned during calibration — the bare water, and the cover — expressed as
centroids in the normalised chromaticity plane:

```
r, g = R, G / (R + G + B)
```

Normalising by the total energy makes the comparison insensitive to the global
exposure of the camera. That is what lets a single pair of references serve
both daylight and a spotlit night frame: on the reference pool, centroids
learned from a *daylight* frame classify a *night* frame with no false positive
at all.

Learning the references rather than hard-coding a formula is also what makes
the detector usable beyond one pool. Measured on the reference installation:

| pair | distance in the (r, g) plane |
|---|---|
| water ↔ blue bubble cover | 0.063 (day), 0.057 (night) |
| water ↔ pure white | 0.121 (day), 0.061 (night) |

A white slatted shutter sits twice as far from that water as the blue cover
does, so it separates at least as well. Nothing in the code assumes a
particular cover colour.

A pixel further than `reject_distance` from *both* centroids belongs to neither
surface: floating leaves, foam, the reflection of a bright sky. Those are
counted out of the vote, and a region where too many of them pile up is
declared unusable rather than decided on the remainder. Pixels that are burnt
out — the specular reflection of the spotlight on the water — or unlit are
dropped before that.

### Only the water votes

An earlier version cross-checked the water against a second region on the
storage roller, which carries the opposite signal. That was dropped: the roller
is on wheels. A region that can move out of frame is not a reference.

The dead band of the hysteresis is therefore the main safeguard left. Staying
in it is not a reason to keep answering from an old measurement forever: after
a few undecidable frames in a row, `tracker.py` reports unknown rather than
guessing.

A `cover_sample` region may still be placed over the stored cover, but it never
votes — it only feeds the calibration, and only until a snapshot of the cover
rolled out over the water is available.

### Calibrating by clicking

The integration is meant to be calibrated from a Lovelace card rather than
from a JSON file, so the engine already exposes what such a card needs.

`learn_from_click(frame, point, config)` learns a reference from a single
click on the cover, and the click carries its own label: landing inside a
water region means the cover is lying on the water, landing outside means it
is stored away. In that second case both references are learned at once — the
water one from the whole region, tens of thousands of pixels, rather than from
a disc. No "which state is this?" question to answer, so no wrong answer.

A click is not a colour. The disc sampled around it is reduced to a median,
then one trimming pass drops the pixels furthest from that median, so a click
near an edge cannot let a sliver of background define a reference or inflate
the rejection radius derived from it.

The learned model is then replayed on the very frame it came from — the one
frame whose answer is known. A model that cannot classify its own calibration
image comes back with `acceptable = False` and the reason, instead of being
stored and failing quietly three days later.

`explain(frame, point, config)` is the same pipette used as a probe: sampled
chromaticity, distance to each reference, resulting verdict. That is what
makes a misbehaving sensor diagnosable, rather than a matter of guessing at
thresholds.

`config.model` is `None` until the first successful click, and `analyse` then
answers `not calibrated` rather than inventing a state.

The file based workflow below remains, for development and for replaying a
set of archived snapshots.

## Installing

Add this repository to HACS as a custom integration, install it, restart Home
Assistant, then **Settings → Devices & services → Add integration → Pool Cover
Detection** and pick the camera that sees the pool. The card is served by the
integration itself, so there is no resource to add by hand.

Each watched camera gets six entities:

| entity | what it is |
|---|---|
| `binary_sensor` *Cover deployed* | on when the cover is over the water, `unknown` while undecided |
| `sensor` *Cover score* | share of the pool surface matching the cover colour |
| `sensor` *Detection reason* | why the last frame was decided, or why it was not |
| `number` *Colour tolerance* | the accepted distance to a reference colour |
| `camera` *Analysed frame* | the frame the detector worked on, lit by the spotlight at night |
| `camera` *Detection view* | the same frame with the classified pixels tinted |

The first measurement is taken once Home Assistant has finished starting,
not while the entry is being set up. Cameras are often still coming up at that
point, and no frame is needed to create the entities — so a slow camera leaves
the sensors reporting that they do not know yet, instead of failing the entry
and sending it into retry. The colour tolerance stays editable throughout,
since it is a setting rather than a reading.

## Setting it up from the card

Add the **Pool Cover** card to a dashboard and pick the pool. It has four
modes, and the first two are the whole setup:

1. **Pool area** — click the corners of the water, then close the shape. Stay
   well inside the pool, away from the coping and from the band where the sky
   reflects: those are where false positives come from.
2. **Reference colour** — click the cover. Clicking it *inside* the pool area
   means it is lying on the water; clicking it *outside* means it is stored,
   and the bare water is learned from the whole region at the same time. The
   click carries its own label, so there is no state to declare and nothing to
   get wrong. A colour sampled off the water is accepted but flagged as
   provisional: a rolled up cover is not lit like a flat one.

   **Click again whenever the light is different.** Each surface is described
   by a *set* of reference colours, not one: water at dawn, water under a grey
   sky, water lit by the spotlight are three different colours, and a model
   holding all three recognises the pool in all three conditions. Clicks add
   up — *Forget colours* starts over. Two or three per surface, taken at
   different times of day, is what makes the detection hold through the
   seasons.
3. **View** — the analysed frame, cover in magenta, water in green, rejected
   pixels in orange. A misplaced region shows up immediately.
4. **Probe** — click anywhere to read the distance from that spot to each
   reference and the resulting verdict. This is what makes a misbehaving
   sensor diagnosable instead of a matter of guessing.

The **tolerance** slider is the margin the detector allows: how far a pixel may
sit from a reference colour and still be counted as that surface. Too tight and
everything falls into "rejected" and the frame is declared unusable; too wide
and foreign colours — a grey sky on the water, wet leaves — get counted as one
of the two surfaces. It stays whatever you set it to: learning a colour never
changes it, and widening it is the second answer to a frame nothing matches —
the first being to teach that condition.

When a region does match nothing, the reason says so in numbers: how far the
colour sits from the water references, from the cover ones, and what the
tolerance is. The three figures tell you which of the two answers you need. The card checks any new model against the frame it was
learned from, so a reference that cannot classify its own calibration image is
reported rather than silently stored.

### Night frames

If the camera has a spotlight, give its entity to the integration: at night it
is switched on, the first frame is thrown away while the exposure settles, the
second is kept, and the light goes back off — including when the capture fails.
The cover almost never moves at night, so the night interval defaults to half
an hour rather than the five minutes used in daylight.

The card never shows the live stream, which after dark is a dark picture you
cannot click on. It shows the **analysed frame** instead — the lit one. Two
buttons sit above the modes. *Measure now* takes a frame, analyses it and
updates the state — the spotlight fires on its own after dark. *Measure with
light* runs the spotlight sequence on demand, in broad daylight too. Both count
as measurements, so a couple of clicks is enough to confirm a state by hand
rather than waiting for the next scheduled cycle.

When the card is opened after dark with a spotlight configured and no frame
yet, it takes one lit frame by itself, once, so there is something usable to
outline and click straight away.

Every failure comes back with a code and a sentence: a dead camera says so, a
missing region says to draw one first, a stale card says the pool is gone.
Nothing surfaces as "Unknown error". The message is selectable and carries a
**Copy** button, so it can go straight into an issue; on a plain http
dashboard, where the clipboard API is unavailable, the button selects the text
instead.

Saving from the card — an area, a colour, a tolerance — is applied in place
rather than by reloading the integration. A reload would rebuild the
coordinator, throw away the frame being worked on, and fire the spotlight again
on the next cycle, once per saved click.

## Development

Hooks bring their own dependencies, so a plain `git commit` works on a fresh
checkout with nothing installed by hand:

```bash
pip install pre-commit && pre-commit install
```

The hooks run ruff (check and format) and the full test suite. Coverage is
configured in `pyproject.toml` and the run **fails below 100 %**; the reports
land in `reports/` (`coverage.xml` and `htmlcov/`), which is git-ignored.

```bash
pytest                       # tests plus coverage
pre-commit run --all-files   # everything the CI runs
```

Hook revisions are not pinned by hand: a weekly `pre-commit autoupdate`
workflow opens a pull request with the bumps, and dependabot does the same for
the GitHub actions and the pip requirements.

### Workflows

| workflow | what it does |
|---|---|
| `tests.yaml` | pytest on Python 3.13 and 3.14, coverage uploaded as an artifact |
| `lint.yaml` | every pre-commit hook, on the whole tree |
| `hassfest.yaml` | Home Assistant manifest validation |
| `hacs.yaml` | HACS validation |
| `release.yaml` | run by hand: cuts the version, tags it, attaches `pool_cover.zip` |
| `pre-commit-autoupdate.yaml` | weekly hook bump, as a pull request |

Releasing is running the **Release** workflow from the Actions tab with the
version number as input. It refuses a malformed number or one already tagged,
writes the version into `manifest.json`, commits, then publishes a GitHub
release with generated notes and the bundle HACS downloads. There is no
CHANGELOG in this repository, so those generated notes are the changelog.

The tag `vX.Y.Z` is created by the release itself, through the GitHub API,
rather than pushed as a ref: a tag ruleset blocks the push while leaving the
API path open. The commit, on the other hand, is pushed to the branch the
workflow was started from, so a protected branch needs to let the
`github-actions` bot write to it.

### Icons

The brand images live in `custom_components/pool_cover/brand/` and travel with
the integration: since Home Assistant 2026.3 a custom integration serves its
own, and local images take priority over the brands CDN, so there is no pull
request to home-assistant/brands to make.

| file | size |
|---|---|
| `icon.png` | 256 × 256 |
| `icon@2x.png` | 512 × 512 |
| `logo.png` | 512 × 256 |
| `logo@2x.png` | 1024 × 512 |
| `dark_logo.png`, `dark_logo@2x.png` | the same wordmark, lightened for dark backgrounds |

Regenerate them with:

```bash
python3 tools/make_brand_icons.py custom_components/pool_cover/brand
```

The drawing is built from primitives — a pool seen from above, half open water
and half under the bubble cover, which is the distinction the integration
reports. Colours and proportions are constants at the top of the script, so a
different palette is a one line change. Nothing is taken from a third-party
logo.
