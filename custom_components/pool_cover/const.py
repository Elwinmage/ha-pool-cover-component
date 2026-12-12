"""Constants for the pool_cover integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "pool_cover"

# --- Configuration keys -----------------------------------------------------

CONF_CAMERA: Final = "camera_entity_id"
CONF_LIGHT: Final = "light_entity_id"
CONF_LIGHT_DELAY: Final = "light_delay"
CONF_DAY_INTERVAL: Final = "day_interval"
CONF_NIGHT_INTERVAL: Final = "night_interval"
CONF_TOLERANCE: Final = "tolerance"
CONF_REGIONS: Final = "regions"
CONF_MODEL: Final = "model"
CONF_SCORE_HIGH: Final = "score_high"
CONF_SCORE_LOW: Final = "score_low"
CONF_CONFIRMATIONS: Final = "confirmations"

# Seconds to wait after switching the spotlight on, so the camera has settled
# its exposure and left night mode before the frame is taken.
DEFAULT_LIGHT_DELAY: Final = 3.0

# Minutes between two checks. The cover never moves at night, so there is no
# reason to fire the spotlight as often as the daytime check runs.
DEFAULT_DAY_INTERVAL: Final = 5
DEFAULT_NIGHT_INTERVAL: Final = 30

# --- Region roles -----------------------------------------------------------

ROLE_WATER: Final = "water"
ROLE_COVER_SAMPLE: Final = "cover_sample"
ROLES: Final = (ROLE_WATER, ROLE_COVER_SAMPLE)

# --- Cover types ------------------------------------------------------------

# Every reference colour of the cover carries the kind of cover it was learned
# on, so a pool closed in more than one way -- a slatted shutter, and a bubble
# cover in season -- reports which one is on. A fixed list rather than free
# names: other components (the house view) draw each kind differently and
# need to know the names in advance. Models learned before cover types existed
# load as "other".
COVER_TYPE_SHUTTER: Final = "shutter"
COVER_TYPE_BUBBLE: Final = "bubble"
COVER_TYPE_WINTER: Final = "winter"
COVER_TYPE_OTHER: Final = "other"
COVER_TYPES: Final = (COVER_TYPE_SHUTTER, COVER_TYPE_BUBBLE, COVER_TYPE_WINTER, COVER_TYPE_OTHER)
DEFAULT_COVER_TYPE: Final = COVER_TYPE_OTHER

# --- Detector tunables ------------------------------------------------------

# How far, in the (r, g) chromaticity plane, a pixel may sit from the nearest
# reference colour and still be counted. This is the tolerance the card
# exposes: too tight and everything is rejected, too wide and foreign colours
# get counted as one surface or the other.
DEFAULT_REJECT_DISTANCE: Final = 0.06
MIN_REJECT_DISTANCE: Final = 0.005
MAX_REJECT_DISTANCE: Final = 0.30

# Radius of the disc sampled around a click, as a fraction of the frame width,
# so that it covers the same physical area whatever the resolution.
DEFAULT_SAMPLE_RADIUS: Final = 0.008

# Pixels outside this luminance band are discarded: burnt out specular
# reflections of the camera spotlight on one side, unlit shadows on the other.
DEFAULT_MIN_LUMA: Final = 25.0
DEFAULT_MAX_LUMA: Final = 240.0

# A region whose usable pixels fall below this fraction is not trustworthy.
DEFAULT_MIN_VALID_RATIO: Final = 0.35

# Nor is one where too many usable pixels match neither reference colour.
DEFAULT_MAX_REJECTED_RATIO: Final = 0.5

# A region smaller than this many pixels is statistically meaningless,
# whatever its valid ratio says.
DEFAULT_MIN_PIXELS: Final = 64

# --- State filtering --------------------------------------------------------

# Above the high threshold the cover is considered deployed, below the low one
# it is considered stored, in between nothing is decided.
DEFAULT_SCORE_HIGH: Final = 0.65
DEFAULT_SCORE_LOW: Final = 0.35

# Consecutive agreeing measurements required before switching state.
DEFAULT_CONFIRMATIONS: Final = 2

# Consecutive unusable or undecidable frames before the state is dropped.
DEFAULT_UNKNOWN_AFTER: Final = 3
