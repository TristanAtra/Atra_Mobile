"""Unit tests for regime-edge masking helpers."""

import numpy as np

from src.strategies.multi_indicator_regime import (
    entry_rule_contains_regime_condition,
    regime_edge_mask,
)


def test_regime_edge_mask_first_bar_and_transitions():
    raw = np.array([False, True, True, False, True, True], dtype=bool)
    edge = regime_edge_mask(raw)
    expected = np.array([False, True, False, False, True, False], dtype=bool)
    assert (edge == expected).all()


def test_entry_rule_contains_regime_condition():
    assert entry_rule_contains_regime_condition(
        {"logic": "AND", "conditions": [{"condition": "ma_fast_above_slow", "indicatorId": "x"}]}
    )
    assert not entry_rule_contains_regime_condition(
        {"logic": "AND", "conditions": [{"condition": "ma_cross_up", "indicatorId": "x"}]}
    )
    assert not entry_rule_contains_regime_condition(None)
