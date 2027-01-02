"""Testing MDAnalysis chemical-state conversion fidelity."""

import pytest

import molsysmt as msm


def _chemical_universe():
    mda = pytest.importorskip("MDAnalysis")
    from MDAnalysis.core.topologyattrs import Bonds, FormalCharges

    universe = mda.Universe.empty(
        4,
        n_residues=1,
        atom_resindex=[0, 0, 0, 0],
        trajectory=True,
    )
    for attribute, values in (
        ("names", ["C1", "C2", "N", "O"]),
        ("types", ["C", "C", "N", "O"]),
        ("ids", [1, 2, 3, 4]),
        ("resnames", ["LIG"]),
        ("resids", [7]),
        ("segids", ["A"]),
    ):
        universe.add_TopologyAttr(attribute, values)
    universe.add_TopologyAttr(FormalCharges([0, 0, 1, -1]))
    universe.add_TopologyAttr(
        Bonds(
            [(0, 1), (1, 2), (2, 3)],
            types=["aromatic", "opaque-class", "dative"],
            guessed=[False, True, False],
            order=[1.5, 2, None],
        )
    )
    return universe


@pytest.mark.parametrize("source_kind", ["topology", "universe"])
def test_mdanalysis_preserves_independent_chemistry(source_kind):
    universe = _chemical_universe()
    source = universe._topology if source_kind == "topology" else universe

    topology = msm.convert(source, to_form="molsysmt.MolSys")

    assert msm.get(topology, element="atom", formal_charge=True) == [0, 0, 1, -1]
    assert msm.get(topology, element="bond", fractional_bond_order=True)[0] == 1.5
    assert msm.get(topology, element="bond", bond_order=True)[1] == 2
    assert msm.get(topology, element="bond", bond_is_aromatic=True)[0] is True
    assert msm.get(topology, element="bond", bond_type=True)[2] == "dative"
    assert msm.get(topology, element="bond", bond_evidence=True) == [
        "explicit",
        "inferred",
        "explicit",
    ]
    assert msm.get(topology, element="system", n_components=True) == 2


def test_atomgroup_chemical_coverage_and_bond_identity_follow_retained_endpoints():
    universe = _chemical_universe()
    dative = universe.atoms[[3, 2]]
    assert msm.has_attribute(universe, "bond_order")
    assert msm.has_attribute(dative, "bond_order", include_none=True)
    assert not msm.has_attribute(dative, "bond_order")
    assert not msm.has_attribute(dative, "bond_is_aromatic")
    assert msm.has_attribute(dative, "bond_type")
    assert not msm.has_attribute(universe.atoms[[3, 0]], "bond_type")
    assert not msm.has_attribute(universe.atoms[[]], "formal_charge")
    assert msm.get(dative, element="atom", formal_charge=True) == [-1, 1]
    assert msm.get(dative, element="bond", bond_type=True, bonded_atom_pairs=True) == [
        ["dative"],
        [[1, 0]],
    ]
    group = universe.atoms[[3, 1, 2]]
    assert msm.has_attribute(group, "bond_order")
    assert msm.select(group, 'bond_type=="dative"', element="bond") == [1]
    assert list(
        msm.Iterator(
            group,
            element="bond",
            bonded_atom_pairs=True,
            bond_type=True,
            bond_evidence=True,
            chunk=2,
        )
    ) == [[[[1, 2], [2, 0]], ["covalent", "dative"], ["inferred", "explicit"]]]


def test_mdanalysis_opaque_type_is_reported_and_strictly_rejected():
    source = _chemical_universe()._topology

    _, report = msm.convert(
        source,
        to_form="molsysmt.MolSys",
        return_report=True,
    )

    assert report.outcome == "lossy"
    assert {issue.attribute for issue in report.issues} == {"bond_source_type"}
    with pytest.raises(msm.NotCompatibleConversionError, match="Strict conversion"):
        msm.convert(source, to_form="molsysmt.MolSys", strict=True)


def test_mdanalysis_universe_writes_selected_atoms_to_pdb(tmp_path):
    universe = _chemical_universe()
    output_filename = tmp_path / "selected.pdb"

    msm.convert(universe, to_form=str(output_filename), selection=[0, 2])

    topology = msm.convert(str(output_filename), to_form="molsysmt.Topology")
    assert topology.n_atoms == 2


@pytest.mark.parametrize("kind", ["topology", "universe", "view"])
def test_chemical_getters_and_bond_batches_keep_occurrences_without_reading_coordinates(
    kind, monkeypatch
):
    universe = _chemical_universe()
    source = {
        "topology": universe._topology,
        "universe": universe,
        "view": universe.atoms[[3, 2, 1, 0]],
    }[kind]
    monkeypatch.setattr(
        universe.trajectory,
        "_read_frame",
        lambda index: pytest.fail("Unexpected structure read"),
    )
    fields = dict(
        bond_order=True,
        fractional_bond_order=True,
        bond_type=True,
        bond_evidence=True,
        bond_is_aromatic=True,
        bonded_atom_pairs=True,
    )
    args = dict(element="bond", selection=[2, 0, 2], output_type="dictionary")
    observed = msm.get(source, **args, **fields)
    endpoints = [[2, 3], [0, 1], [2, 3]]
    if kind == "view":
        endpoints = [[1, 0], [3, 2], [1, 0]]
    assert observed["bonded_atom_pairs"] == endpoints
    assert observed["bond_type"] == ["dative", "covalent", "dative"]
    assert observed["bond_evidence"] == ["explicit"] * 3
    assert observed["fractional_bond_order"] == [None, 1.5, None]
    for name in fields:
        assert msm.get(source, **args, **{name: True})[name] == observed[name]
    batches = list(msm.Iterator(source, **args, chunk=2, **fields))
    assert [len(batch["bond_type"]) for batch in batches] == [2, 1]
    for name in fields:
        assert [v for batch in batches for v in batch[name]] == observed[name]
