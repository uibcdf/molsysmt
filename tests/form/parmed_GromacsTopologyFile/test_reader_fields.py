"""Check each field on two copies against the input inventory and cell."""

import numpy as np
import pandas as pd
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import NotWithThisFormError
from molsysmt.form import _dict_modules
from tests.form.parmed_GromacsTopologyFile.test_resident_readers import OM, PM, _reader


def _with_cell(source):
    if source == PM:
        reader = _reader(PM)
        reader.coordinates = np.arange(48, dtype=float).reshape(2, 8, 3)
        reader.atoms[0].bfactor = 8.0
        reader.box = [20.0, 30.0, 40.0, 90.0, 90.0, 90.0]
        return reader
    mm = pytest.importorskip("openmm")
    return _reader(OM, unitCellDimensions=mm.Vec3(2, 3, 4) * mm.unit.nanometer)


@pytest.mark.parametrize("source", [PM, OM])
def test_each_declared_field_on_its_own_axis(source):
    item = _with_cell(source)
    declared = {k for k, v in _dict_modules[source].attributes.items() if v}
    checked = set()

    def verify(element, **expected):
        for key, value in expected.items():
            observed = msm.get(item, element=element, **{key: True})
            assert msm.has_attribute(item, key, include_none=True)
            if value is None:
                # Different domains use a missing column or nullable entries.
                assert np.all(pd.isna(observed)), key
            else:
                np.testing.assert_equal(observed, value, err_msg=key)
            checked.add(key)

    def quantity(element, key, unit, value):
        observed = msm.get(item, element=element, **{key: True})
        assert msm.has_attribute(item, key)
        result = msm.pyunitwizard.get_value(observed, to_unit=unit)
        np.testing.assert_allclose(result, value, rtol=1e-6, atol=1e-12, err_msg=key)
        checked.add(key)

    # Both parsers expand the same molecules, but represent chains and
    # missing atom numbers differently.
    serials = ["-1"] * 8 if source == PM else list("12345678")
    chains = [""] if source == PM else ["1", "2"]
    neighbors = [[1], [0, 2], [1, 3], [2], [5], [4, 6], [5, 7], [6]]
    pairs = [[0, 1], [1, 2], [2, 3], [4, 5], [5, 6], [6, 7]]
    n = 2 if source == PM else 1
    verify(
        "atom",
        atom_name=["C1", "N1", "O1", "H1"] * 2,
        atom_type=list("CNOH") * 2,
        atom_id=serials,
        atom_index=list(range(8)),
        bonded_atoms=neighbors,
        inner_bonded_atoms=neighbors,
        formal_charge=None,
    )
    verify(
        "group",
        group_name=["TST"] * 2,
        group_id=["0", "1"] if source == PM else ["1", "2"],
        group_index=[0, 1],
        group_type=["unknown"] * 2,
    )
    verify(
        "molecule",
        molecule_index=[0, 1],
        molecule_id=["0", "1"],
        molecule_type=["unknown"] * 2,
        molecule_name=["TST"] * 2,
    )
    verify(
        "chain",
        chain_index=list(range(len(chains))),
        chain_id=chains,
        chain_name=chains,
        chain_type=None if source == PM else ["unknown"] * 2,
    )
    verify("component", component_index=[0, 1])
    verify(
        "bond",
        bond_index=list(range(6)),
        bond_is_aromatic=None,
        bond_type=["covalent"] * 6 if source == PM else None,
        bond_order=[1] * 6 if source == PM else None,
    )
    verify(
        "system",
        n_atoms=8,
        n_groups=2,
        n_chains=len(chains),
        n_molecules=2,
        n_entities=1,
        n_components=2,
        n_bonds=6,
        n_inner_bonds=6,
        inner_bond_index=list(range(6)),
        bonded_atom_pairs=pairs,
        inner_bonded_atom_pairs=pairs,
        connectivity_completeness="complete" if source == PM else "partial",
        n_amino_acids=0,
        n_ions=0,
        n_waters=0,
        n_small_molecules=0,
        n_peptides=0,
        n_proteins=0,
        n_dnas=0,
        n_rnas=0,
        n_lipids=0,
        n_polysaccharides=0,
        n_saccharides=0,
        n_structures=n,
        structure_index=list(range(n)),
    )
    if source == OM:
        verify("entity", entity_index=[0], entity_type=["unknown"])
        verify(
            "component",
            component_type=None,
            component_id=["0", "1"],
            component_name=None,
        )
    else:
        verify(
            "entity",
            entity_index=[0],
            entity_id=["0"],
            entity_name=["TST"],
            entity_type=["unknown"],
        )
        verify(
            "component",
            component_id=["0", "1"],
            component_name=None,
            component_type=None,
        )
        assert not msm.has_attribute(item, "component_name")
        assert not msm.has_attribute(item, "component_type")
        verify("system", n_nucleotides=0)
        verify(
            "atom",
            partial_charge=[0.0, 0.25, -0.25, 0.0] * 2,
            atom_ff_type=["C1", "N1", "O1", "H1"] * 2,
            atom_is_aromatic=None,
        )
        verify("bond", bond_evidence=["explicit"] * 6, fractional_bond_order=None)
        quantity("atom", "coordinates", "nm", np.arange(48).reshape(2, 8, 3) / 10.0)
        quantity("atom", "b_factor", "nm**2", np.tile([0.08] + [0.0] * 7, (n, 1)))
    # Shape is a shared angle convention. Check the three lengths separately.
    box = np.tile(np.diag([2.0, 3.0, 4.0]), (n, 1, 1))
    verify(
        "system",
        box_shape=msm.pbc.get_shape_from_box(msm.pyunitwizard.quantity(box, "nm")),
    )
    quantity("system", "box", "nm", box)
    quantity("system", "box_lengths", "nm", np.tile([2.0, 3.0, 4.0], (n, 1)))
    quantity("system", "box_angles", "radian", np.full((n, 3), np.pi / 2))
    quantity("system", "box_volume", "nm**3", np.full(n, 24.0))
    assert checked == declared


@pytest.mark.parametrize("source", [PM, OM])
def test_cell_and_assignments_remain_read_only(source):
    item = _with_cell(source)
    original = msm.get(item, box=True)
    with pytest.raises(NotWithThisFormError):
        msm.set(item, box=original * 2)
    np.testing.assert_equal(
        msm.pyunitwizard.get_value(msm.get(item, box=True), to_unit="nm")[0],
        np.diag([2.0, 3.0, 4.0]),
    )
    if source == PM:
        with pytest.raises(NotWithThisFormError):
            msm.set(item, element="atom", selection=[0], partial_charge=[1.0])
        assert item.atoms[0].charge == 0.0
