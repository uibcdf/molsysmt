"""Check candidate ordering from detached statistical-potential scores."""

import math

import pytest

from devtools.scripts.qualify_loop_potential_ranking import potential_order


def test_potential_orders_use_lower_scores_and_clash_order_for_ties():
    rows = [
        dict(candidate_id=1, dope={"total": -3.0}, fiser_melo={"total": 0.0}),
        dict(candidate_id=2, dope={"total": -3.0}, fiser_melo={"total": -4.0}),
        dict(candidate_id=3, dope={"total": 2.0}, fiser_melo={"total": -7.0}),
    ]
    assert potential_order(rows, [2, 1, 3]) == {
        "dope": [2, 1, 3],
        "fiser_melo": [3, 2, 1],
    }
    assert potential_order(rows, [2, 1]) == {
        "dope": [2, 1],
        "fiser_melo": [2, 1],
    }


def test_potential_order_requires_complete_and_finite_score_evidence():
    row = dict(candidate_id=1, dope={"total": math.nan}, fiser_melo={"total": -1.0})
    with pytest.raises(ValueError, match="one statistical-potential result"):
        potential_order([row], [1, 2])
    with pytest.raises(ValueError, match="one statistical-potential result"):
        potential_order([row, row], [1])
    with pytest.raises(ValueError, match="dope delivered a nonfinite score"):
        potential_order([row], [1])
