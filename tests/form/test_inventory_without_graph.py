"""Keep inventory, supplied geometry and unavailable connectivity distinct."""

from io import StringIO

import pytest

import molsysmt as msm
from molsysmt._private.smonitor import (
    NotWithThisFormError,
    StructuralInconsistencyError,
)
from tests.form.biopython_PDBStructure.test_model_axes import PDB
from tests.form.file_crd.test_card_access import CARD


@pytest.fixture(params=["Bio.PDB", "file:crd", "openmm.CharmmCrdFile"])
def source(request, tmp_path):
    if request.param == "Bio.PDB":
        parser = pytest.importorskip("Bio.PDB").PDBParser(QUIET=True)
        return parser.get_structure("two_models", StringIO(PDB))
    card = tmp_path / "example.crd"
    card.write_text(CARD)
    if request.param == "file:crd":
        return str(card)
    return pytest.importorskip("openmm.app").CharmmCrdFile(str(card))


def test_native_projection_retains_groups_without_implying_isolated_atoms(source):
    native = msm.convert(source, to_form="molsysmt.MolSys")
    assert native.chemical_states is None
    assert msm.get(native, n_bonds=True) is None
    assert msm.get(native, element="atom", component_index=True) is None
    blocks = list(msm.Iterator(source, chunk=1))
    assert len(blocks) == msm.get(source, n_structures=True) > 0
    assert all(block.chemical_states is None for block in blocks)
    fields = dict(
        element="group", group_name=True, atom_index=True, output_type="dictionary"
    )
    assert msm.get(source, **fields) == {
        "group_name": ["ALA", "GLY"],
        "atom_index": [[0, 1], [2]],
    }
    assert list(msm.Iterator(source, chunk=1, **fields)) == [
        {"group_name": ["ALA"], "atom_index": [[0, 1]]},
        {"group_name": ["GLY"], "atom_index": [[2]]},
    ]


def test_inventory_fields_do_not_establish_a_component_axis(source):
    from molsysmt.attribute import attributes
    from molsysmt.form import _dict_modules

    declared = _dict_modules[msm.get_form(source)].attributes
    fields = {
        name
        for name, spec in attributes.items()
        if declared.get(name) and "component" in spec["get_from"]
    }
    assert {"atom_name", "group_index", "n_atoms"} <= fields
    for name in sorted(fields):
        with pytest.raises(NotWithThisFormError):
            msm.get(source, element="component", **{name: True})
        with pytest.raises(NotWithThisFormError):
            list(msm.Iterator(source, element="component", **{name: True}))
    for element, name in (
        ("atom", "component_index"),
        ("group", "n_bonds"),
        ("bond", "atom_index"),
    ):
        with pytest.raises(NotWithThisFormError):
            list(msm.Iterator(source, element=element, **{name: True}))


def test_selection_requires_graph_only_for_real_graph_fields(source):
    literal = 'atom_name in ["component_index", "formal_charge"]'
    assert msm.select(source, literal) == []
    assert msm.select(source, 'atom_name=="N"') == [1]
    with pytest.raises(StructuralInconsistencyError):
        msm.select(source, "component_index==0")
    with pytest.raises(StructuralInconsistencyError):
        msm.Iterator(source, selection="component_index==0", atom_name=True)
    for element in ("component", "bond"):
        for expr in ('atom_name=="N"', 'atom_name=="missing"'):
            with pytest.raises(NotWithThisFormError):
                msm.select(source, expr, element=element)
    with pytest.raises(NotWithThisFormError):
        msm.select(source, 'all bonded to atom_name=="N"')
