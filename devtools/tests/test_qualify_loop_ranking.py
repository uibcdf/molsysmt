import numpy as np

from devtools.scripts.qualify_loop_ranking import (
    BACKBONE,
    contact_group_pairs,
    ranks,
    recovery,
    select_candidates,
)
from devtools.scripts.qualify_loop_shortlists import shortlists


def test_selection_is_nested_and_ignores_reference_errors():
    candidates = [
        {
            "candidate_id": label,
            "residue_coordinates_angstrom": [
                {name: [x, i, 0] for i, name in enumerate(BACKBONE)}
            ],
            "backbone_rmsd_angstrom": error,
        }
        for label, x, error in ((1, 0, 4), (2, 1, 3), (3, 2, 2), (4, 5, 1), (5, 5, 0))
    ]
    diagnosis = [
        dict(candidate_id=label, provider_rank=label) for label in (2, 1, 5, 4, 3)
    ]
    small = select_candidates(candidates, diagnosis, 3)
    assert [row["candidate_id"] for row in small] == [1, 2, 4]
    for row in candidates:
        row["backbone_rmsd_angstrom"] = 4 - row["backbone_rmsd_angstrom"]
    assert select_candidates(candidates, diagnosis, 5)[:3] == small


def test_recovery_uses_reference_only_after_ranking_and_excludes_rejections():
    rows = [
        dict(
            candidate_id=i,
            status="accepted",
            provider_rank=i,
            clash_rank=5 - i,
            omega_error_degrees=5.0,
            backbone_shift_angstrom=0.4,
            chi1_error_degrees=12.0,
            contact_group_pairs=3,
            refined_backbone_rmsd_angstrom=5 - i,
        )
        for i in range(1, 5)
    ]
    rows.append(dict(candidate_id=5, status="geometry_rejected"))
    orders = ranks(rows)
    assert orders["provider_order"] == [1, 2, 3, 4]
    assert orders["original_clash_order"] == [4, 3, 2, 1]
    assert recovery(orders["provider_order"], dict(enumerate([4, 3, 2, 1, 0], 1))) == {
        "first": 4,
        "best_of_first_three": 2,
        "best_in_pool": 1,
        "best_rank": 4,
    }
    for row in rows[:-1]:
        row["refined_backbone_rmsd_angstrom"] = row["candidate_id"]
    assert ranks(rows) == orders


def test_diversity_avoids_close_backbones_at_the_same_refinement_budget():
    candidates = [
        dict(
            candidate_id=label,
            status="rejected_geometry",
            backbone_rmsd_angstrom=20 - label,
            residue_coordinates_angstrom=[
                {name: [position, 0, 0] for name in BACKBONE}
            ],
        )
        for label, position in enumerate((0, 0.1, 1, 2, 3, 4, 5, 6), 1)
    ]
    diagnosis = [
        dict(candidate_id=label, non_l_alpha_carbons=int(label == 3))
        for label in range(1, 9)
    ]
    expected = {
        "clash_order": [1, 2, 4, 5, 6, 7],
        "diverse_clash_order": [1, 4, 5, 6, 7, 8],
    }
    assert shortlists(candidates, diagnosis) == expected
    for row in candidates:
        row["backbone_rmsd_angstrom"] = 20 - row["backbone_rmsd_angstrom"]
    assert shortlists(candidates, diagnosis) == expected
    assert (
        shortlists(candidates[:-1], diagnosis[:-1])["diverse_clash_order"]
        == expected["clash_order"]
    )


def test_protein_contact_score_counts_pairs_of_groups_once():
    loop = [{"N": [0, 0, 0], "CA": [1, 0, 0]}, {"CA": [10, 0, 0]}]
    observed = np.array([[2, 0, 0], [3, 0, 0], [12, 0, 0], [14, 0, 0]])
    assert contact_group_pairs(loop, observed, np.array([3, 3, 3, 7])) == 2
