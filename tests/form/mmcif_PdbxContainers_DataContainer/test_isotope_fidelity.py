"""Keep deposited H isotope identities on the native atom axis."""

from copy import deepcopy

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import MolecularSystemMismatchWarning
from tests.form.mmcif_PdbxContainers_DataContainer.test_primary_occupancy import (
    _as_file,
    _container,
)


@pytest.mark.parametrize("form", ["container", "cif", "cif.gz", "bcif", "bcif.gz"])
def test_hydrogen_isotopes_keep_names_labels_and_order(form, tmp_path):
    source = _container([[1.0, 1.0]])
    sites = source.getObj("atom_site")
    element = sites.getAttributeList().index("type_symbol")
    for row, symbol in zip(sites.data, ("D", "T"), strict=True):
        row[element] = symbol
    stored = deepcopy(sites.data)
    item = source if form == "container" else _as_file(source, tmp_path, form)
    molsys = msm.convert(item, to_form="molsysmt.MolSys", get_missing_bonds=False)
    atoms = molsys.topology.atoms
    assert atoms.atom_type.tolist() == ["H", "H"]
    assert atoms.isotope.tolist() == [2, 3]
    assert atoms.atom_name.tolist() == ["C1", "O1"]
    assert atoms.atom_id.tolist() == ["1", "2"]
    assert sites.data == stored
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(
            molsys.structures.get_coordinates(), to_unit="angstrom"
        )[0, :, 0],
        [10, 11],
        rtol=0,
        atol=1e-12,
    )
    path = tmp_path / "isotopes.h5msm"
    msm.h5msm.write(molsys, path)
    restored = msm.h5msm.read(path)
    assert restored.topology.atoms.isotope.tolist() == [2, 3]


def test_model_atoms_with_different_isotopes_cannot_share_topology():
    source = _container([[1.0, 1.0], [1.0, 1.0]])
    sites = source.getObj("atom_site")
    element = sites.getAttributeList().index("type_symbol")
    sites.data[0][element] = "D"
    sites.data[2][element] = "T"
    with pytest.warns(MolecularSystemMismatchWarning):
        models = msm.convert(source, to_form="molsysmt.MolSys", get_missing_bonds=False)
    assert [model.topology.atoms.atom_type.iat[0] for model in models] == ["H", "H"]
    assert [model.topology.atoms.isotope.iat[0] for model in models] == [2, 3]
