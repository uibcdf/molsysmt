"""Exercise declared CIF file routes against deposited identities and geometry."""

import h5py
import numpy as np
import pytest

import molsysmt as msm
from devtools.scripts.audit_conversion_execution import (
    declared_edges,
    planned_edges,
    read_plan,
)
from molsysmt.native import MolSys, Topology
from tests.conversion_truth.test_declared_native_edges import CIF_FORMS, _execute_direct

EDGES = sorted(
    (source, target)
    for source, target in planned_edges(declared_edges(), read_plan())
    if source in CIF_FORMS
)


@pytest.fixture
def cif_input(source, tmp_path):
    pytest.importorskip("mmcif")
    from tests.form.mmcif_PdbxContainers_DataContainer.test_declared_covalent_links import (
        source_with_link,
    )
    from tests.form.mmcif_PdbxContainers_DataContainer.test_primary_occupancy import (
        _as_file,
    )

    container = source_with_link(models=2, different_names=True, insertion=True)
    atoms = container.getObj("atom_site")
    columns = atoms.getAttributeList()
    for row, atom_id, z in zip(
        atoms.getRowList(), ("41", "17", "64", "52"), (1, 3, -2, 7), strict=True
    ):
        row[columns.index("id")] = atom_id
        row[columns.index("Cartn_z")] = str(z)
    return _as_file(container, tmp_path, source.removeprefix("file:"))


@pytest.mark.parametrize("source,target", EDGES, ids=[f"{s}->{t}" for s, t in EDGES])
@pytest.mark.parametrize("route", ["direct", "public"])
def test_cif_conversion_preserves_deposited_correspondence(
    source, target, route, cif_input, tmp_path
):
    original = cif_input.read_bytes()
    assert msm.get_form(cif_input) == source
    options = (
        {"output_filename": str(tmp_path / "converted.h5msm")}
        if target == "file:h5msm"
        else {}
    )
    result = (
        _execute_direct(source, target, cif_input, **options)
        if route == "direct"
        else msm.convert(cif_input, to_form=target, **options)
    )
    assert msm.get_form(result) == target

    if target == "file:h5msm":
        with h5py.File(result, "r") as file:
            assert file.attrs["version"] == ("0.4" if route == "direct" else "1.0")
        result = msm.convert(result, to_form="molsysmt.MolSys")

    if isinstance(result, MolSys):
        topology, structures = result.topology, result.structures
        bonds = result.chemical_states.get_bonds()
        assert bonds[["atom1_index", "atom2_index"]].values.tolist() == [[0, 1]]
        assert bonds.evidence.tolist() == ["explicit"]
    elif isinstance(result, Topology):
        topology, structures = result, None
    else:
        topology, structures = None, result

    if topology is not None:
        assert topology.atoms.atom_id.tolist() == ["41", "17"]
        assert topology.atoms.atom_name.tolist() == ["CAUTH", "OAUTH"]
        assert topology.groups.group_id.tolist() == ["1A"]
        assert list(msm.get(topology, element="atom", entity_id=True)) == ["1", "1"]
        assert list(msm.get(topology, element="atom", chain_id=True)) == ["A", "A"]
    if structures is not None:
        assert [str(value) for value in structures.structure_id] == ["1", "2"]
        np.testing.assert_allclose(
            msm.pyunitwizard.get_value(structures.coordinates, to_unit="angstrom"),
            [[[10, 0, 1], [11, 0, 3]], [[20, 0, -2], [21, 0, 7]]],
            rtol=0.0,
            atol=2e-6,
        )
    assert cif_input.read_bytes() == original
