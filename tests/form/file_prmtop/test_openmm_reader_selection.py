"""Verify the particle population delivered by a parameterized AMBER reader."""

import pytest

import molsysmt as msm
from molsysmt._private.smonitor import NotImplementedMethodError

EDGE = ("file:prmtop", "openmm.AmberPrmtopFile")


@pytest.mark.parametrize(
    "selection", ["all", list(range(5207))], ids=["all", "source-order"]
)
def test_complete_reader_preserves_the_parameterized_inventory(selection):
    pytest.importorskip("openmm")
    source = msm.systems["pentalanine"]["pentalanine.prmtop"]
    from molsysmt.form import _dict_modules, load_converter

    module = _dict_modules[EDGE[0]]
    direct = load_converter(module, module._convert_to[EDGE[1]])(
        source, atom_indices=selection
    )
    public = msm.convert(source, selection=selection, to_form=EDGE[1])
    for reader in (direct, public):
        assert msm.get_form(reader) == EDGE[1]
        atoms = list(reader.topology.atoms())
        assert len(atoms) == 5207
        assert [(a.name, a.residue.name) for a in atoms[62:65]] == [
            ("O", "HOH"),
            ("H1", "HOH"),
            ("H2", "HOH"),
        ]


@pytest.mark.parametrize(
    "selection",
    [[62, 63, 64], [], list(reversed(range(5207)))],
    ids=["one-water", "empty", "reordered"],
)
def test_parameterized_reader_refuses_an_unrepresentable_atom_selection(selection):
    pytest.importorskip("openmm")
    source = msm.systems["pentalanine"]["pentalanine.prmtop"]
    with pytest.raises(NotImplementedMethodError, match="source order"):
        msm.convert(source, selection=selection, to_form="openmm.AmberPrmtopFile")
