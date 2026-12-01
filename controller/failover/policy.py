"""Pure failover decision logic (no I/O, fully unit-testable).

The policy counts consecutive probe results and asks for a switch only
after a threshold, which avoids flapping on a single bad request.
"""
from dataclasses import dataclass, replace
from enum import Enum


class Action(Enum):
    NONE = "none"
    FAIL_OVER = "fail_over"
    FAIL_BACK = "fail_back"


@dataclass(frozen=True)
class State:
    on_fallback: bool
    failures: int = 0
    successes: int = 0


def observe(state, healthy, failure_threshold, recovery_threshold):
    """Fold one probe result into the state and return (state, action)."""
    if state.on_fallback:
        successes = state.successes + 1 if healthy else 0
        new_state = replace(state, successes=successes, failures=0)
        action = Action.FAIL_BACK if successes >= recovery_threshold else Action.NONE
        return new_state, action
    failures = 0 if healthy else state.failures + 1
    new_state = replace(state, failures=failures, successes=0)
    action = Action.FAIL_OVER if failures >= failure_threshold else Action.NONE
    return new_state, action


def is_armed(seen_healthy, elapsed_seconds, grace_seconds):
    """Whether failures may trigger a failover yet.

    On a cold start the CMS is often still booting; failing over then would
    send customers to the maintenance site for nothing. The controller arms
    once it has seen the CMS healthy, or once the grace period is over (so a
    CMS that is already broken at startup still gets failed over).
    """
    return seen_healthy or elapsed_seconds >= grace_seconds


def switched(on_fallback):
    """State right after a successful switch: counters start over."""
    return State(on_fallback=on_fallback)
