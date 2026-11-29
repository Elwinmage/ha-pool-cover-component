"""Constants for the pool_cover integration."""

from __future__ import annotations

DOMAIN = "pool_cover"

# Region roles.
ROLE_WATER = "water"
ROLE_ROLLER = "roller"
ROLES = (ROLE_WATER, ROLE_ROLLER)

# Chromaticity metric threshold separating water (negative) from cover
# (positive).  Measured on a night snapshot: water median -0.079, cover
# median +0.079, so zero sits right in between.
DEFAULT_METRIC_THRESHOLD = 0.0

# Pixels outside this luminance band are discarded: burnt out specular
# reflections of the camera spotlight on one side, unlit shadows on the other.
DEFAULT_MIN_LUMA = 25.0
DEFAULT_MAX_LUMA = 240.0

# A region whose usable pixels fall below this fraction is not trustworthy.
DEFAULT_MIN_VALID_RATIO = 0.35

# A region smaller than this many pixels is statistically meaningless,
# whatever its valid ratio says.
DEFAULT_MIN_PIXELS = 64

# Score hysteresis: above the high threshold the cover is considered deployed,
# below the low one it is considered stored, in between the state is kept.
DEFAULT_SCORE_HIGH = 0.65
DEFAULT_SCORE_LOW = 0.35

# Number of consecutive agreeing measurements required before switching state.
DEFAULT_CONFIRMATIONS = 2

# Maximum disagreement tolerated between the water and roller regions before
# the result is reported as unknown.
DEFAULT_MAX_DISAGREEMENT = 0.5
