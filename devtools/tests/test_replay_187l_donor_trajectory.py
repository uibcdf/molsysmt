"""Receive the mapped 187L protein without inferring chemistry from the TPR."""

import json
import os
from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from devtools.scripts import replay_187l_donor_trajectory as demo

N = (98, "99", "ALA", "N", "N")
H = (98, "99", "ALA", "H", "H")


@pytest.mark.parametrize(
    "expected, observed, positions",
    [
        ([N, H], [N, H], None),
        ([N, H], [N], [1563]),
        ([N, H], [N, H], [1563, -1]),
        ([N, H], [N, H], [1563, 1563]),
        ([N, N], [N, N], [1563, 1564]),
        ([N, H], [H, N], [1563, 1564]),
        ([N, H], [N, (98, "99", "GLY", "H", "H")], [1563, 1564]),
    ],
)
def test_missing_ambiguous_or_reordered_187l_map(expected, observed, positions):
    with pytest.raises(ValueError):
        demo._check_axis(expected, observed, positions)


def _sites(system, row):
    return msm.interactions.hbonds.get_hbond_sites(
        system,
        selection=[1563, 1564],
        structure_indices=[row],
        chemical_state="reference",
        method="smarts_donor_acceptor",
    )


@pytest.fixture(scope="module")
def trajectory():
    files = msm.systems["187L GROMACS"]
    return msm.convert([files["187l.tpr"], files["187l.trr"]])


def test_demo_connectivity_stays_partial(trajectory):
    pytest.importorskip("rdkit")
    assert demo._atom_keys(trajectory, [1563, 1564]) == [N, H]
    assert msm.get(
        trajectory,
        element="atom",
        selection=[1563],
        bonded_atoms=True,
        get_missing_bonds=False,
    ) == [[1561, 1564, 1565]]
    with pytest.raises(
        msm.StructuralInconsistencyError, match="connectivity declared complete"
    ):
        _sites(trajectory, 0)


def test_mapped_protein_from_bindingmt(trajectory, tmp_path):
    pytest.importorskip("rdkit")
    data = os.environ.get("BINDINGMT_LOCAL_DATA")
    if not data:
        pytest.skip("Set BINDINGMT_LOCAL_DATA for the pinned 187L carrier.")
    root = Path(data)
    output = tmp_path / "187l"
    demo.replay(root, output)
    report = json.loads((output / "mapping.json").read_text())
    protein = msm.h5msm.read(output / "protein.h5msm")
    carrier, _, _ = demo._input_paths(root, "187L")
    original = msm.h5msm.read(carrier)
    mapped = report["protein_to_trajectory_atom_indices"]
    retained = report["protein_to_carrier_atom_indices"]
    assert mapped == retained == list(range(2637))
    assert (
        demo._atom_keys(protein)
        == demo._atom_keys(original, retained)
        == demo._atom_keys(trajectory, mapped)
    )
    assert msm.get(protein, structure_id=True, structure_chemical_state_index=True) == [
        ["0", "10", "20"],
        [0, 0, 0],
    ]
    assert report["time_ps"] == pytest.approx([0, 0.01, 0.02])
    for field, unit in [("coordinates", "nm"), ("box", "nm"), ("time", "ps")]:
        actual, source = [
            msm.pyunitwizard.get_value(getattr(m.structures, field), to_unit=unit)
            for m in (protein, trajectory)
        ]
        np.testing.assert_array_equal(
            actual, source[:, mapped] if field == "coordinates" else source
        )

    def bonds(m):
        return {
            tuple(pair)
            for pair in msm.get(
                m, element="bond", bonded_atom_pairs=True, get_missing_bonds=False
            )
            if min(pair) < len(mapped)
        }

    stored = bonds(protein)
    assert stored == bonds(original)
    assert len(stored) == 2657
    assert msm.get(protein, element="atom", atom_type=True).count("H") == 1331
    assert sum(msm.get(protein, element="atom", formal_charge=True)) == 9
    assert msm.get(
        original, element="atom", selection=retained, formal_charge=True
    ) == [None] * len(retained)
    for row in range(3):
        sites = _sites(protein, row)
        np.testing.assert_array_equal(sites["donor_hydrogen_pairs"], [[1563, 1564]])
        assert not len(sites["acceptor_atom_indices"])
        assert sites["chemical_state_index"] == 0

    # Dropping one indexed H invalidates the declared template even though
    # every heavy atom and heavy-atom bond still matches.
    missing = msm.extract(original, selection=[i for i in retained if i != 1564])
    with pytest.raises(ValueError, match="indexed hydrogen inventory"):
        demo._declare_reference(missing)
