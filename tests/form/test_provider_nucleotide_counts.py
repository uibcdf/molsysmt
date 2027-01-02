"""Counts of nucleotide groups on resident provider axes."""

import numpy as np
import pytest

import molsysmt as msm


@pytest.fixture(
    params=[
        "mdtraj.Topology",
        "mdtraj.Trajectory",
        "openmm.Topology",
        "MDAnalysis.Topology",
        "MDAnalysis.Universe",
        "MDAnalysis.AtomGroup",
    ]
)
def source(request):
    md = pytest.importorskip("mdtraj")
    top = md.Topology()
    for k, names in enumerate([["DA", "DC"], ["A", "ALA"]]):
        chain = top.add_chain(str(k))
        previous = None
        for name in names:
            group = top.add_residue(name, chain)
            atom = top.add_atom(
                "P" if name != "ALA" else "CA",
                md.element.phosphorus if name != "ALA" else md.element.carbon,
                group,
            )
            other = top.add_atom("O", md.element.oxygen, group)
            top.add_bond(atom, other)
            if previous is not None:
                top.add_bond(previous, atom)
            previous = other
    if request.param.startswith("MDAnalysis."):
        mda = pytest.importorskip("MDAnalysis")
        universe = mda.Universe.empty(
            8,
            n_residues=4,
            n_segments=2,
            atom_resindex=[0, 0, 1, 1, 2, 2, 3, 3],
            residue_segindex=[0, 0, 1, 1],
            trajectory=True,
        )
        universe.add_TopologyAttr("names", ["P", "O", "P", "O", "P", "O", "CA", "O"])
        universe.add_TopologyAttr("types", ["P", "O", "P", "O", "P", "O", "C", "O"])
        universe.add_TopologyAttr("resnames", ["DA", "DC", "A", "ALA"])
        universe.add_TopologyAttr("segids", ["0", "1"])
        universe.add_bonds([(i, i + 1) for i in (0, 1, 2, 4, 5, 6)])
        return {
            "MDAnalysis.Topology": universe._topology,
            "MDAnalysis.Universe": universe,
            "MDAnalysis.AtomGroup": universe.atoms,
        }[request.param]
    if request.param == "openmm.Topology":
        pytest.importorskip("openmm")
        return top.to_openmm()
    if request.param == "mdtraj.Trajectory":
        return md.Trajectory(np.zeros((2, 8, 3)), top)
    return top


def test_count_is_not_an_independent_assignment(source):
    assert msm.has_attribute(source, "n_nucleotides")
    assert msm.get(source, n_nucleotides=True) == 3
    assert (
        msm.get(source, element="atom", selection=[0, 0, 1, 3], n_nucleotides=True) == 2
    )
    assert (
        msm.get(source, element="group", selection=[0, 2, 3, 2], n_nucleotides=True)
        == 3
    )
    assert msm.get(source, element="group", selection=[], n_nucleotides=True) == 0
    with pytest.raises(msm.ArgumentError):
        msm.set(source, n_nucleotides=99)
    assert msm.get(source, n_nucleotides=True) == 3


@pytest.mark.parametrize("element", ["component", "chain", "molecule", "entity"])
def test_nucleotide_counts_are_aligned_per_occurrence(source, element):
    field = f"{element}_index"
    selection = [1, 0, 1]
    options = dict(element=element, n_nucleotides=True)
    assert msm.get(source, **options) == [2, 1]
    assert msm.get(source, selection=[], **options) == []
    assert msm.get(source, selection=selection, **options) == [1, 2, 1]
    rows = msm.get(
        source,
        **options,
        selection=selection,
        **{field: True},
        output_type="dictionary",
    )
    np.testing.assert_equal(rows[field], selection)
    assert rows["n_nucleotides"] == [1, 2, 1]
    chunks = list(
        msm.Iterator(
            source,
            **options,
            selection=selection,
            chunk=2,
            output_type="dictionary",
            **{field: True},
        )
    )
    assert [row["n_nucleotides"] for row in chunks] == [[1, 2], [1]]


def test_entity_assignment_uses_the_whole_source_even_for_a_subset(source):
    selection = [6, 1, 7, 6]
    query = dict(element="atom", selection=selection, entity_index=True)
    expected = [1, 0, 1, 1]
    reference = msm.convert(source, to_form="molsysmt.MolSys")
    for provider in (reference, source):
        np.testing.assert_equal(msm.get(provider, **query), expected)
        joint = msm.get(provider, **query, atom_name=True, output_type="dictionary")
        np.testing.assert_equal(joint["entity_index"], expected)
        assert list(joint["atom_name"]) == ["CA", "O", "O", "CA"]
        assert msm.get(provider, n_entities=True) == 2


@pytest.mark.parametrize(
    "element", ["atom", "group", "component", "molecule", "chain", "entity"]
)
def test_hierarchy_labels_preserve_source_occurrences(source, element):
    native = msm.convert(source)
    rows = [1, 0, 1]
    fields = dict(
        entity_id=True,
        molecule_id=True,
        component_id=True,
        chain_id=True,
        entity_name=True,
        molecule_name=True,
        component_name=True,
    )
    args = dict(element=element, selection=rows, output_type="dictionary")
    expected = msm.get(native, **args, **fields)
    assert len(expected["entity_id"]) == 3
    if element == "entity":
        assert expected["entity_id"] == ["1", "0", "1"]
        assert expected["chain_id"] == [["1"], ["0"], ["1"]]
    assert msm.get(source, **args, **fields) == expected
    for name in fields:
        assert msm.get(source, **args, **{name: True})[name] == expected[name]
        assert msm.get(source, element=element, selection=[], **{name: True}) == []
    chunks = list(msm.Iterator(source, **args, **fields, chunk=2))
    assert [len(chunk["entity_id"]) for chunk in chunks] == [2, 1]
    for name in fields:
        assert [value for chunk in chunks for value in chunk[name]] == expected[name]
