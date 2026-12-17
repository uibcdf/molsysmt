"""Testing multi-molecule OpenFF topology chemistry boundaries."""

from importlib.util import find_spec

import numpy as np
import pytest

if find_spec("openff") is None or find_spec("openff.toolkit") is None:
    pytest.skip("openff-toolkit is not installed", allow_module_level=True)

import openff.toolkit.topology as openff_topology
from openff.units import unit

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import NotCompatibleConversionError


def _charged_topology():
    first = openff_topology.Molecule.from_smiles("CO")
    second = openff_topology.Molecule.from_smiles("O")
    first_charges = np.linspace(-0.3, 0.2, first.n_atoms)
    second_charges = np.linspace(-0.1, 0.1, second.n_atoms)
    first.partial_charges = first_charges * unit.elementary_charge
    second.partial_charges = second_charges * unit.elementary_charge
    topology = openff_topology.Topology.from_molecules([first, second])
    return topology, np.concatenate((first_charges, second_charges))


def test_openff_topology_keeps_local_duplicate_ids_and_global_indices():
    topology, _ = _charged_topology()

    native = msm.convert(topology, to_form="molsysmt.Topology")

    first_size = next(iter(topology.molecules)).n_atoms
    assert native.atoms["atom_id"].iloc[0] == "0"
    assert native.atoms["atom_id"].iloc[first_size] == "0"
    assert native.atoms.index.tolist() == list(range(topology.n_atoms))
    assert msm.get(native, element="system", n_components=True) is None
    complete = msm.convert(topology, to_form="molsysmt.MolSys")
    assert complete.get(n_components=True) == 2


def test_openff_topology_delivers_complete_partial_charges():
    topology, expected = _charged_topology()

    assert msm.has_attribute(topology, "partial_charge")
    observed = msm.get(topology, element="atom", partial_charge=True)
    np.testing.assert_allclose(
        puw.get_value(observed, to_unit="elementary_charge"), expected
    )
    native = msm.convert(topology, to_form="molsysmt.MolSys")
    np.testing.assert_allclose(
        np.asarray(native.molecular_mechanics.partial_charge, dtype=float),
        expected,
    )


def test_openff_topology_does_not_invent_a_synchronized_trajectory():
    first = openff_topology.Molecule.from_smiles("CO")
    second = openff_topology.Molecule.from_smiles("O")
    first.add_conformer(np.zeros((first.n_atoms, 3), dtype=float) * unit.angstrom)
    second.add_conformer(np.ones((second.n_atoms, 3), dtype=float) * unit.angstrom)
    topology = openff_topology.Topology.from_molecules([first, second])

    assert not msm.has_attribute(topology, "coordinates")
    structures = msm.convert(topology, to_form="molsysmt.Structures")
    assert structures.coordinates is None


def test_selected_openmm_topology_retains_global_indices_charge_and_box(
    tmp_path, monkeypatch
):
    pytest.importorskip("openmm")
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("The Recorda development API is required.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    first = openff_topology.Molecule.from_smiles("O")
    second = openff_topology.Molecule.from_smiles("[NH4+]")
    second.partial_charges = (
        np.linspace(0, 0.4, second.n_atoms) * unit.elementary_charge
    )
    source = openff_topology.Topology.from_molecules([first, second])
    source.box_vectors = np.eye(3) * 2 * unit.nanometer
    (result, report), view = msm.convert(
        source,
        to_form="openmm.Topology",
        selection=[4, 0, 3, 4],
        return_report=True,
        return_recorda=True,
    )
    assert [(atom.id, atom.formalCharge) for atom in result.atoms()] == [
        ("1", 0),
        ("4", 1),
        ("5", 0),
    ]
    assert [(b[0].index, b[1].index) for b in result.bonds()] == [(1, 2)]
    np.testing.assert_allclose(
        puw.get_value(result.getPeriodicBoxVectors(), to_unit="nm"), np.eye(3) * 2
    )
    assert "partial_charge" in {issue.attribute for issue in report.issues}
    leg = view.operations[0]["outputs"]["conversion_path"][-1]
    assert leg["openff_inventory"]["source_atom_indices"] == [0, 3, 4]
    assert leg["openff_topology"]["n_known_formal_charges"] == 3
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    _, other = msm.convert(
        source, to_form="openmm.Topology", selection=[0, 1], return_report=True
    )
    assert "partial_charge" not in {issue.attribute for issue in other.issues}
    assert source.n_atoms == first.n_atoms + second.n_atoms
    assert (
        msm.convert(source, to_form="openmm.Topology", selection=[]).getNumAtoms() == 0
    )


def test_legacy_positional_skip_preserves_full_openmm_inventory():
    pytest.importorskip("openmm")
    from molsysmt.form.openff_Topology.to_openmm_Topology import to_openmm_Topology

    molecule = openff_topology.Molecule.from_smiles("[NH4+]")
    source = openff_topology.Topology.from_molecules([molecule])
    result = to_openmm_Topology(source, True)
    assert [atom.formalCharge for atom in result.atoms()] == [1, 0, 0, 0, 0]
    assert result.getNumBonds() == 4


def _mixed_charges():
    ammonium = openff_topology.Molecule.from_smiles("[NH4+]")
    carbonyl = openff_topology.Molecule.from_smiles("C=O")
    carbonyl.bonds[0].fractional_bond_order = 1.82
    carbonyl.partial_charges = (
        np.array([0.0, -0.4, 0.15, 0.25]) * unit.elementary_charge
    )
    remapped = carbonyl.remap({0: 2, 1: 0, 2: 3, 3: 1})
    return openff_topology.Topology.from_molecules([ammonium, remapped])


def test_reordered_molecules_preserve_distinct_chemical_and_mechanical_axes():
    source = _mixed_charges()
    native, report = msm.convert(
        source, to_form="molsysmt.MolSys", strict=True, return_report=True
    )
    assert not report.is_lossy
    assert native.molecular_mechanics.particle_parameters is None
    assert native.molecular_mechanics.partial_charge_assignment is None
    expected = np.array([np.nan] * 5 + [-0.4, 0.25, 0.0, 0.15])
    for item in (source, native):
        assert msm.has_attribute(item, "partial_charge")
        ids, formal, partial = msm.get(
            item, element="atom", atom_id=True, formal_charge=True, partial_charge=True
        )
        assert ids == ["0", "1", "2", "3", "4", "0", "1", "2", "3"]
        assert formal == [1] + [0] * 8
        if item is source:
            partial = puw.get_value(partial, to_unit="elementary_charge")
        np.testing.assert_allclose(partial, expected)
        pairs, order, fractional = msm.get(
            item,
            element="bond",
            bonded_atom_pairs=True,
            bond_order=True,
            fractional_bond_order=True,
        )
        index = pairs.index([5, 7])
        assert (order[index], fractional[index]) == (2, 1.82)
    for target in ("molsysmt.MolecularMechanics", "molsysmt.MolecularMechanicsDict"):
        options = {"format_version": "1.0"} if target.endswith("Dict") else {}
        result = msm.convert(source, to_form=target, **options)
        np.testing.assert_allclose(
            msm.get(result, element="atom", partial_charge=True), expected
        )


def test_charge_queries_and_losses_follow_the_selected_atoms():
    source = _mixed_charges()
    for selection, expected, retained in [
        ([8, 7, 8], [0.15, 0.0, 0.15], [0.0, 0.15]),
        ([0, 7], [np.nan, 0.0], [np.nan, 0.0]),
        ([0], [np.nan], None),
        ([], [], None),
    ]:
        charges = msm.get(
            source, element="atom", selection=selection, partial_charge=True
        )
        np.testing.assert_allclose(
            puw.get_value(charges, to_unit="elementary_charge"), expected
        )
        native = msm.convert(source, to_form="molsysmt.MolSys", selection=selection)
        known = retained is not None
        assert (native.molecular_mechanics.partial_charge is not None) == known
        if known:
            np.testing.assert_allclose(
                msm.get(native, element="atom", partial_charge=True),
                retained,
            )
        for target in ("molsysmt.Topology", "molsysmt.Structures"):
            _, report = msm.convert(
                source, to_form=target, selection=selection, return_report=True
            )
            issues = [
                issue.scope
                for issue in report.issues
                if issue.attribute == "partial_charge"
            ]
            assert issues == (["molecular_mechanics"] if known else [])
            assert "molecular_mechanics" in report.audited_scopes

    source.molecule(1).partial_charges = None
    assert not msm.has_attribute(source, "partial_charge")
    assert msm.get(source, element="atom", partial_charge=True) is None


def test_charge_evidence_tracks_retained_atoms_and_capture_policy(
    tmp_path, monkeypatch
):
    from hashlib import sha256

    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("The Recorda development API is required.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source = _mixed_charges()
    _, view = msm.convert(
        source, to_form="molsysmt.MolSys", selection=[7, 0, 5, 7], return_recorda=True
    )
    leg = view.operations[0]["outputs"]["conversion_path"][-1]
    assert leg["openff_inventory"]["source_atom_indices"] == [0, 5, 7]
    expected = np.array([np.nan, -0.4, 0.0], dtype="<f8")
    assert leg["openff_partial_charges"] == dict(
        n_assigned=2,
        n_missing=1,
        unit="elementary_charge",
        values_sha256=sha256(expected.tobytes()).hexdigest(),
    )
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    path = tmp_path / "partial.h5msm"
    _, saved = msm.convert(
        source, to_form=path, selection=[7, 0, 5, 7], return_recorda=True
    )
    imports = [
        step["openff_partial_charges"]
        for op in saved.operations
        for step in op["outputs"].get("conversion_path", ())
        if "openff_partial_charges" in step
    ]
    assert imports == [leg["openff_partial_charges"]]
    np.testing.assert_allclose(
        msm.get(path, element="atom", partial_charge=True), expected
    )
    assert recorda.inspect_operation(saved.journal_path, saved.operation_id) == saved
    policy = recorda.CapturePolicy(profiles=["molecular_conversion"], outputs=False)
    with recorda.session(
        "limited", path=tmp_path / "limited.jsonl", capture_policy=policy
    ):
        native, limited = msm.convert(
            source, to_form="molsysmt.MolSys", return_recorda=True
        )
    assert native.molecular_mechanics.partial_charge is not None
    assert not limited.operations[0]["outputs"]


def test_atom_map_labels_are_reported_separately_from_local_ids(tmp_path):
    molecule = openff_topology.Molecule.from_smiles("[CH2:7]=[O:12]")
    molecule = molecule.remap({0: 2, 1: 0, 2: 3, 3: 1})
    water = openff_topology.Molecule.from_smiles("O")
    topology = openff_topology.Topology.from_molecules([water, molecule])
    for source, offset in [(molecule, 0), (topology, water.n_atoms)]:
        native, report = msm.convert(
            source,
            to_form="molsysmt.MolSys",
            selection=[offset + 2, offset],
            return_report=True,
        )
        assert msm.get(native, element="atom", atom_id=True) == ["0", "2"]
        assert [(i.attribute, i.scope) for i in report.issues] == [
            ("atom_map", "source_metadata")
        ]
        assert report.is_lossy
        unlabelled = msm.get_conversion_report(
            source, to_form="molsysmt.MolSys", selection=[offset + 1]
        )
        assert not unlabelled.is_lossy
        path = tmp_path / "mapped.h5msm"
        with pytest.raises(NotCompatibleConversionError):
            msm.convert(source, to_form=path, strict=True)
        assert not path.exists()
    assert molecule.properties["atom_map"] == {2: 7, 0: 12}


def _named_topology():
    source = _mixed_charges()
    for i, molecule in enumerate(source.molecules):
        for j, atom in enumerate(molecule.atoms):
            atom.name = f"J{j}"
            atom.metadata.update(
                residue_name=("ION", "LIG")[i],
                residue_number=20 + i,
                chain_id="B",
            )
    source.box_vectors = np.eye(3) * 2 * unit.nanometer
    return source


def test_native_and_direct_openmm_agree_on_declared_parents_and_chemistry():
    pytest.importorskip("openmm")
    source = _named_topology()
    native = msm.convert(source, to_form="molsysmt.MolSys", strict=True)
    assert msm.get(source, element="atom", group_id=True) == ["20"] * 5 + ["21"] * 4
    assert native.topology.n_chains == 2
    assert native.topology.n_molecules == 2
    for obj in (source, native):
        topology, report = msm.convert(
            obj,
            to_form="openmm.Topology",
            selection=[8, 7, 5, 1, 0],
            return_report=True,
        )
        assert [
            (
                a.name,
                a.formalCharge,
                a.residue.name,
                str(a.residue.id),
                a.residue.chain.id,
            )
            for a in topology.atoms()
        ] == [
            ("J0", 1, "ION", "20", "B"),
            ("J1", 0, "ION", "20", "B"),
            ("J0", 0, "LIG", "21", "B"),
            ("J2", 0, "LIG", "21", "B"),
            ("J3", 0, "LIG", "21", "B"),
        ]
        assert sorted(
            (
                min(b.atom1.index, b.atom2.index),
                max(b.atom1.index, b.atom2.index),
                b.order,
            )
            for b in topology.bonds()
        ) == [(0, 1, 1), (2, 3, 2), (3, 4, 1)]
        np.testing.assert_allclose(
            puw.get_value(topology.getPeriodicBoxVectors(), to_unit="nm"), 2 * np.eye(3)
        )
        assert {"partial_charge", "fractional_bond_order"} <= {
            i.attribute for i in report.issues
        }


def test_insertion_and_incomplete_labels_do_not_split_molecule_ownership(
    tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("The Recorda development API is required.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source = _named_topology()
    source.atom(0).metadata["insertion_code"] = "A"
    del source.atom(4).metadata["residue_number"]
    (native, report), view = msm.convert(
        source, to_form="molsysmt.MolSys", return_report=True, return_recorda=True
    )
    assert {i.attribute for i in report.issues} == {"insertion_code", "residue_name"}
    assert msm.get(native, element="atom", molecule_index=True) == [0] * 5 + [1] * 4
    assert (
        msm.get(native, element="atom", group_index=True)
        == [0, 1, 1, 1, None] + [2] * 4
    )
    assert native.topology.groups["group_id"].tolist() == ["20", "20", "21"]
    facts = view.operations[0]["outputs"]["conversion_path"][-1]["openff_hierarchy"]
    assert facts == dict(
        source="atom.metadata",
        n_groups=3,
        n_chains=2,
        n_molecules=2,
        n_atoms_without_group=1,
        n_atoms_without_chain=0,
    )
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    selected = msm.convert(
        source, to_form="molsysmt.MolSys", selection=[7, 5], strict=True
    )
    assert selected.topology.groups["group_id"].tolist() == ["21"]
    assert selected.topology.n_chains == selected.topology.n_molecules == 1


def test_partial_hierarchy_and_molecular_ownership_survive_storage(tmp_path):
    source = _named_topology()
    source.atom(0).metadata["insertion_code"] = "A"
    source.atom(4).metadata.clear()
    path = tmp_path / "declared.h5msm"
    with pytest.raises(NotCompatibleConversionError):
        msm.convert(source, to_form=path, strict=True)
    assert not path.exists()
    _, report = msm.convert(source, to_form=path, return_report=True)
    assert [(i.attribute, i.scope) for i in report.issues] == [
        ("insertion_code", "source_metadata")
    ]
    native = msm.h5msm.read(path)
    assert msm.get(native, element="atom", molecule_index=True) == [0] * 5 + [1] * 4
    assert (
        msm.get(native, element="atom", group_index=True)
        == [0, 1, 1, 1, None] + [2] * 4
    )
    assert (
        msm.get(native, element="atom", chain_index=True) == [0] * 4 + [None] + [1] * 4
    )
    pairs, fractions = msm.get(
        native, element="bond", bonded_atom_pairs=True, fractional_bond_order=True
    )
    assert fractions[pairs.index([5, 7])] == 1.82


def test_openmm_defaults_stay_on_the_direct_route():
    pytest.importorskip("openmm")
    source = _mixed_charges()
    native = msm.convert(source, to_form="molsysmt.MolSys")
    assert native.topology.n_groups == native.topology.n_chains == 0
    assert native.topology.n_molecules == 2
    with pytest.raises(msm.ArgumentError, match="declared group"):
        msm.convert(native, to_form="openmm.Topology")
    direct = msm.convert(source, to_form="openmm.Topology")
    assert direct.getNumAtoms() == 9
    assert direct.getNumResidues() == 2
