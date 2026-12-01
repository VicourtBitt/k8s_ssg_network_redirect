from failover.policy import Action, State, is_armed, observe, switched


def feed(state, results, failure_threshold=3, recovery_threshold=2):
    actions = []
    for healthy in results:
        state, action = observe(state, healthy, failure_threshold, recovery_threshold)
        actions.append(action)
    return state, actions


def test_fails_over_only_after_consecutive_failures():
    _, actions = feed(State(on_fallback=False), [False, False, False])
    assert actions == [Action.NONE, Action.NONE, Action.FAIL_OVER]


def test_single_success_resets_failure_streak():
    state, actions = feed(State(on_fallback=False), [False, False, True, False, False])
    assert Action.FAIL_OVER not in actions
    assert state.failures == 2


def test_fails_back_after_recovery_streak():
    _, actions = feed(State(on_fallback=True), [True, False, True, True])
    assert actions == [Action.NONE, Action.NONE, Action.NONE, Action.FAIL_BACK]


def test_switched_resets_counters():
    assert switched(on_fallback=True) == State(on_fallback=True, failures=0, successes=0)


def test_is_armed_after_first_success_or_grace():
    assert not is_armed(seen_healthy=False, elapsed_seconds=5, grace_seconds=60)
    assert is_armed(seen_healthy=True, elapsed_seconds=5, grace_seconds=60)
    assert is_armed(seen_healthy=False, elapsed_seconds=61, grace_seconds=60)
