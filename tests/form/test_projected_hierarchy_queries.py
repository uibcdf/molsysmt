"""Check the values of direct getters that first build a native inventory."""

from importlib import import_module

import numpy as np
import pytest

import molsysmt as msm
from tests.form.mmcif_PdbxContainers_DataContainer.test_declared_covalent_links import (
    source_with_link,
)


@pytest.mark.parametrize(
    "adapter",
    [
        "file_bcif",
        "file_bcif_gz",
        "mmcif_PdbxContainers_DataContainer",
        "string_pdb_text",
    ],
)
def test_getters_preserve_field_and_axis_after_projection(adapter, monkeypatch):
    # Isolate dispatch from parsing. A count of zero cannot distinguish RNA
    # from DNA, or a saccharide group from a polysaccharide molecule.
    native = msm.convert(source_with_link())
    native.topology.molecules.loc[0, "molecule_type"] = "rna"
    native.topology.groups.loc[0, "group_type"] = "saccharide"
    package = f"molsysmt.form.{adapter}"
    for target, projected in (("Topology", native.topology), ("MolSys", native)):
        name = f"to_molsysmt_{target}"
        module = import_module(f"{package}.{name}")
        monkeypatch.setattr(module, name, lambda item, value=projected, **kw: value)

    getters = import_module(f"{package}.get_topological_attributes")
    assert getters.get_n_rnas_from_molecule(None, skip_digestion=True) == 1
    assert getters.get_n_saccharides_from_chain(None, skip_digestion=True) == [1]
    assert getters.get_component_index_from_chain(None, skip_digestion=True) == [[0]]
    assert getters.get_entity_index_from_entity(None, skip_digestion=True) == [0]
    for element in ("atom", "group", "molecule", "chain", "component"):
        for column in ("index", "id", "name", "type"):
            field = f"{element}_{column}"
            read = getattr(getters, f"get_{field}_from_entity")
            expected = msm.get(native, element="entity", **{field: True})
            np.testing.assert_equal(
                read(None, skip_digestion=True), expected, err_msg=field
            )
