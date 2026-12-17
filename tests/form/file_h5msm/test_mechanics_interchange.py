"""Verify standalone and attached mechanics through public H5MSM boundaries."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import StructuralInconsistencyError
from molsysmt.native import MolecularMechanics, MolSys

NATIVE = "molsysmt.MolecularMechanics"
DICT = NATIVE + "Dict"


@pytest.mark.parametrize("dictionary", [False, True])
@pytest.mark.parametrize("version", ["0.6", "1.0"])
def test_mechanics_only_conversion_and_reopening(tmp_path, dictionary, version):
    path = tmp_path / "parameters.h5msm"
    source = dict(partial_charge=[0.0, -0.25, 0.25], atom_ff_type=["C", "N", "H"])
    if not dictionary:
        source = MolecularMechanics(**source)
        source.partial_charge_assignment = {
            "status": "stale",
            "software": {"original": "1"},
        }
    msm.convert(source, to_form=path, format_version=version)
    assert msm.h5msm.read_axis_sizes(path) == {("molecular_mechanics", None, "atom"): 3}
    domain = msm.convert(path, to_form=NATIVE)
    assert domain.partial_charge.tolist() == [0.0, -0.25, 0.25]
    if not dictionary:
        assert domain.partial_charge_assignment == source.partial_charge_assignment
    assert msm.convert(path, to_form=DICT)["atom_ff_type"].tolist() == ["C", "N", "H"]
    with pytest.raises(ValueError, match="mechanics-only"):
        msm.h5msm.read(path)


def test_scalar_settings_do_not_invent_an_atom_inventory(tmp_path):
    path = tmp_path / "parameters.h5msm"
    with pytest.raises(msm.ArgumentError, match="mechanics_n_atoms"):
        msm.convert({"forcefield": "AMBER14"}, to_form=path)
    assert not path.exists()
    with pytest.raises(StructuralInconsistencyError):
        msm.convert(
            [MolSys(n_atoms=3), {"partial_charge": [1.0]}], to_form=path, selection=[0]
        )
    assert not path.exists()


@pytest.mark.parametrize("dictionary", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("charges", [None, [0.0, 0.25, -0.25]])
def test_molsys_h5msm_parmed_round_trip_with_and_without_assigned_charges(
    tmp_path, dictionary, reverse, charges
):
    parmed = pytest.importorskip("parmed")
    origin = parmed.Structure()
    for i in range(3):
        origin.add_atom(
            parmed.Atom(name=f"C{i}", atomic_number=6, number=7 + i),
            "LIG",
            1,
            chain="A",
        )
    source = msm.convert(origin)
    source.molecular_mechanics.forcefield = "AMBER14"
    companion = {"atom_ff_type": ["c1", "c2", "c3"], "partial_charge": charges}
    if not dictionary:
        companion = MolecularMechanics(**companion)
    pair = [companion, source] if reverse else [source, companion]
    path = tmp_path / "system.h5msm"
    msm.convert(pair, to_form=path)
    restored = msm.h5msm.read(path)
    assert isinstance(restored.molecular_mechanics, MolecularMechanics)
    assert restored.molecular_mechanics.forcefield == "AMBER14"
    assert restored.molecular_mechanics.atom_ff_type.tolist() == ["c1", "c2", "c3"]
    assert source.molecular_mechanics.atoms_ff is None
    for entry in (restored, pair):
        external = msm.convert(entry, to_form="parmed.Structure", selection=[2, 0])
        assert [(atom.name, atom.type) for atom in external.atoms] == [
            ("C0", "c1"),
            ("C2", "c3"),
        ]
        recovered = msm.convert(external, to_form=NATIVE)
        assert recovered.atom_ff_type.tolist() == ["c1", "c3"]
        if charges is None:
            assert recovered.partial_charge is None
        else:
            np.testing.assert_equal(recovered.partial_charge.tolist(), [0.0, -0.25])


@pytest.mark.parametrize("topology", [False, True])
def test_openff_partial_charges_survive_h5msm_without_new_assignment(
    tmp_path, topology
):
    Molecule = pytest.importorskip("openff.toolkit").Molecule
    unit = pytest.importorskip("openff.units").unit
    molecule = Molecule.from_smiles("CO")
    values = np.array([0.0, -0.4, 0.1, 0.1, 0.1, 0.1])
    molecule.partial_charges = values * unit.elementary_charge
    source = molecule.to_topology() if topology else molecule
    path = tmp_path / "openff.h5msm"
    msm.convert(source, to_form=path)
    restored = msm.h5msm.read(path)
    for item in [source, restored]:
        domain = msm.convert(item, to_form=NATIVE)
        assert domain.partial_charge_assignment is None and domain.forcefield is None
        np.testing.assert_array_equal(
            msm.convert(item, to_form=DICT)["partial_charge"], values
        )


def test_openff_missing_molecule_charges_survive_h5msm(tmp_path):
    toolkit = pytest.importorskip("openff.toolkit")
    unit = pytest.importorskip("openff.units").unit
    carbonyl = toolkit.Molecule.from_smiles("C=O")
    carbonyl.partial_charges = (
        np.array([0.0, -0.4, 0.15, 0.25]) * unit.elementary_charge
    )
    source = toolkit.Topology.from_molecules(
        [carbonyl, toolkit.Molecule.from_smiles("[NH4+]")]
    )
    path = tmp_path / "mixed.h5msm"
    msm.convert(source, to_form=path, strict=True)
    restored = msm.h5msm.read(path)
    expected = [0.0, -0.4, 0.15, 0.25] + [np.nan] * 5
    for item in (path, restored):
        np.testing.assert_allclose(
            msm.get(item, element="atom", partial_charge=True), expected
        )
    assert restored.molecular_mechanics.partial_charge_assignment is None
    assert restored.molecular_mechanics.particle_parameters is None
