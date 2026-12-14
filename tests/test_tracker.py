"""Tests of the hysteresis and confirmation logic."""

from __future__ import annotations

import pytest

from custom_components.pool_cover.detector import Detection
from custom_components.pool_cover.tracker import CoverStateTracker


def ok(score: float) -> Detection:
    """Build a usable detection with the given score."""
    return Detection(score, score >= 0.5, "ok")


def bad() -> Detection:
    """Build an unusable detection."""
    return Detection(0.0, None, "unusable regions: pool")


@pytest.fixture(name="tracker")
def fixture_tracker():
    """Return a tracker requiring two agreeing measurements."""
    return CoverStateTracker(confirmations=2)


def deploy(tracker: CoverStateTracker) -> None:
    """Drive the tracker into the deployed state."""
    tracker.update(ok(0.9))
    tracker.update(ok(0.9))


def test_first_frame_leaves_unknown_at_once(tracker):
    """With nothing known yet, one decisive frame is enough."""
    assert tracker.update(ok(0.05)) is False
    assert tracker.as_dict()["pending"] is None


def test_switch_needs_confirmations(tracker):
    """One high frame is not enough to flip a known state."""
    tracker.update(ok(0.05))
    assert tracker.update(ok(0.9)) is False
    assert tracker.update(ok(0.9)) is True
    assert tracker.last_score == 0.9


def test_unknown_again_takes_the_next_frame(tracker):
    """Once aged out to unknown, the next decisive frame is adopted at once."""
    deploy(tracker)
    for _ in range(3):
        tracker.update(bad())
    assert tracker.state is None
    assert tracker.update(ok(0.05)) is False


def test_dead_band_holds_then_gives_up(tracker):
    """The dead band keeps the state for a while, then admits ignorance."""
    deploy(tracker)
    assert tracker.update(ok(0.5)) is True
    assert tracker.update(ok(0.5)) is True
    assert tracker.update(ok(0.5)) is None
    assert "dead band" in tracker.last_reason


def test_streak_resets_on_contradiction(tracker):
    """Alternating measurements never reach the confirmation count."""
    deploy(tracker)
    tracker.update(ok(0.1))
    tracker.update(ok(0.9))
    assert tracker.update(ok(0.1)) is True


def test_confirmed_state_is_not_reconfirmed(tracker):
    """Repeating the current state does not build up a streak."""
    deploy(tracker)
    assert tracker.update(ok(0.95)) is True
    assert tracker.as_dict()["pending"] is None


def test_unknown_after_repeated_failures(tracker):
    """The state is dropped once the camera stops being readable."""
    deploy(tracker)
    assert tracker.update(bad()) is True
    assert tracker.update(bad()) is True
    assert tracker.update(bad()) is None
    assert tracker.as_dict()["undecided_frames"] == 3


def test_undecided_streak_resets_on_good_frame(tracker):
    """A decisive frame clears the undecided counter."""
    tracker.update(bad())
    tracker.update(ok(0.9))
    assert tracker.as_dict()["undecided_frames"] == 0


def test_switch_back(tracker):
    """The state can travel in both directions."""
    deploy(tracker)
    tracker.update(ok(0.05))
    assert tracker.update(ok(0.05)) is False


def test_reset(tracker):
    """Reset forgets everything."""
    deploy(tracker)
    tracker.reset()
    assert tracker.state is None
    assert tracker.as_dict()["score"] is None
