"""Counts of nucleotide groups on resident provider axes."""

import numpy as np
import pytest

import molsysmt as msm


@pytest.fixture(params=["mdtraj.Topology", "mdtraj.Trajectory", "openmm.Topology"])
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
