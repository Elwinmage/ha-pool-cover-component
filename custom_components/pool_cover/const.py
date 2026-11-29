"""Constants for the pool_cover integration."""

from __future__ import annotations

DOMAIN = "pool_cover"

# Region roles.  Only 'water' regions vote: anything else is a calibration
# sample, used to learn what the cover looks like and never to decide.
ROLE_WATER = "water"
ROLE_COVER_SAMPLE = "cover_sample"
ROLES = (ROLE_WATER, ROLE_COVER_SAMPLE)

# Maximum distance, in the (r, g) chromaticity plane, between a pixel and the
# nearest learned centroid for that pixel to be counted at all.  Measured
# intra-class spread of the pool water is about 0.015 to 0.020 rms, so this is
# roughly three standard deviations.
DEFAULT_REJECT_DISTANCE = 0.06

# Pixels outside this luminance band are discarded: burnt out specular
# reflections of the camera spotlight on one side, unlit shadows on the other.
DEFAULT_MIN_LUMA = 25.0
DEFAULT_MAX_LUMA = 240.0

# A region whose usable pixels fall below this fraction is not trustworthy.
DEFAULT_MIN_VALID_RATIO = 0.35

# Nor is one where too many usable pixels match neither reference colour.
DEFAULT_MAX_REJECTED_RATIO = 0.5

# Radius of the disc sampled around a click, as a fraction of the frame
# width, so that it covers the same physical area whatever the resolution.
DEFAULT_SAMPLE_RADIUS = 0.008

# A region smaller than this many pixels is statistically meaningless,
# whatever its valid ratio says.
DEFAULT_MIN_PIXELS = 64

# Score hysteresis: above the high threshold the cover is considered deployed,
# below the low one it is considered stored, in between nothing is decided.
DEFAULT_SCORE_HIGH = 0.65
DEFAULT_SCORE_LOW = 0.35

# Number of consecutive agreeing measurements required before switching state.
DEFAULT_CONFIRMATIONS = 2

# Consecutive unusable or undecidable frames before the state is dropped.
DEFAULT_UNKNOWN_AFTER = 3
