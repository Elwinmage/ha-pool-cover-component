"""State filtering on top of the raw per-frame detection.

A single frame is never authoritative: a bird, a wave or a passing cloud can
push one measurement across the line.  The tracker turns the stream of raw
detections into a stable state using a two threshold hysteresis plus a
confirmation count. The count only applies to leaving a known state: from
"unknown" the first decisive frame is taken at once.

Since the cover is the only thing voting now -- the roller is on wheels and
cannot be trusted as a counter-check -- the dead band between the two
thresholds is the main safeguard left.  Staying in it is not a reason to keep
answering from an old measurement forever: after a few undecidable frames in a
row the tracker admits it does not know.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .const import (
    DEFAULT_CONFIRMATIONS,
    DEFAULT_SCORE_HIGH,
    DEFAULT_SCORE_LOW,
    DEFAULT_UNKNOWN_AFTER,
)
from .detector import Detection


@dataclass
class CoverStateTracker:
    """Filter raw detections into a stable deployed / stored state."""

    score_high: float = DEFAULT_SCORE_HIGH
    score_low: float = DEFAULT_SCORE_LOW
    confirmations: int = DEFAULT_CONFIRMATIONS
    unknown_after: int = DEFAULT_UNKNOWN_AFTER

    state: bool | None = None
    cover_type: str | None = None
    last_score: float | None = None
    last_reason: str = "no measurement yet"
    _pending: bool | None = None
    _streak: int = 0
    _undecided: int = 0

    def update(self, detection: Detection) -> bool | None:
        """Feed one detection and return the current stable state."""
        state = self._update(detection)
        # The kind of cover follows the frames that read as covered, and is
        # kept through undecidable ones as long as the state itself holds.
        if state is not True:
            self.cover_type = None
        elif detection.cover_type:
            self.cover_type = detection.cover_type
        return state

    def _update(self, detection: Detection) -> bool | None:
        """Apply the hysteresis and the confirmation count."""
        self.last_score = detection.score
        self.last_reason = detection.reason

        if detection.deployed is None:
            return self._undecidable()

        if detection.score >= self.score_high:
            candidate = True
        elif detection.score <= self.score_low:
            candidate = False
        else:
            self.last_reason = f"score {detection.score:.2f} inside the dead band"
            return self._undecidable()

        self._undecided = 0
        if self.state is None:
            # The confirmations guard a known state against a stray frame; with
            # nothing known yet there is nothing to guard. Waiting for a second
            # frame here left the entities "unknown" for a whole cycle -- half
            # an hour at night -- after every restart, reload or calibration.
            self.state = candidate
            self._pending = None
            self._streak = 0
            return self.state

        if candidate == self.state:
            self._pending = None
            self._streak = 0
            return self.state

        if candidate == self._pending:
            self._streak += 1
        else:
            self._pending = candidate
            self._streak = 1

        if self._streak >= self.confirmations:
            self.state = candidate
            self._pending = None
            self._streak = 0
        return self.state

    def _undecidable(self) -> bool | None:
        """Account for a frame that decided nothing, and age out the state."""
        self._undecided += 1
        self._pending = None
        self._streak = 0
        if self._undecided >= self.unknown_after:
            self.state = None
        return self.state

    def reset(self) -> None:
        """Forget everything, as after a configuration change."""
        self.state = None
        self.cover_type = None
        self.last_score = None
        self.last_reason = "no measurement yet"
        self._pending = None
        self._streak = 0
        self._undecided = 0

    def as_dict(self) -> dict[str, Any]:
        """Return the diagnostic attributes exposed by the entities."""
        return {
            "state": self.state,
            "cover_type": self.cover_type,
            "score": None if self.last_score is None else round(self.last_score, 4),
            "reason": self.last_reason,
            "pending": self._pending,
            "pending_streak": self._streak,
            "undecided_frames": self._undecided,
        }
