"""Testing atom correspondence in complementary CHARMM inputs."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import StructuralInconsistencyError


@pytest.fixture
def inputs():
    app = pytest.importorskip("openmm.app")
    unit = pytest.importorskip("openmm.unit")
    paths = msm.systems["POPC"]
    psf = app.CharmmPsfFile(paths["popc.psf"])
    psf.setBox(*(x * unit.angstrom for x in (100.200299, 100.200299, 85)))
    psf.atom_list[1].charge = -0.125
    crd = app.CharmmCrdFile(paths["popc.crd"])
    return psf, crd


@pytest.mark.parametrize("psf_path", [False, True])
@pytest.mark.parametrize("crd_path", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
def test_popc_pair_owns_one_axis(inputs, psf_path, crd_path, reverse):
    psf, crd = inputs
    paths = msm.systems["POPC"]
    pair = [
        paths["popc.psf"] if psf_path else psf,
        paths["popc.crd"] if crd_path else crd,
    ]
    if reverse:
        pair.reverse()
    original = msm.get(crd, element="atom", coordinates=True)
    native, report = msm.convert(pair, to_form="molsysmt.MolSys", return_report=True)
    assert report.is_lossy
    assert {issue.attribute for issue in report.issues} == {"particle_mass"}
    assert msm.get(native, n_atoms=True, n_bonds=True, n_structures=True) == [
        134,
        133,
        1,
    ]
    assert native.topology.atoms.atom_id.tolist() == [
        atom.id for atom in psf.topology.atoms()
    ]
    assert native.topology.atoms.atom_name.tolist() == [
        atom.name for atom in psf.atom_list
    ]
    assert native.molecular_mechanics.atom_ff_type.tolist() == [
        str(atom.attype) for atom in psf.atom_list
    ]
    reference = msm.get(pair[1 if reverse else 0], element="atom", partial_charge=True)
    np.testing.assert_array_equal(
        native.molecular_mechanics.partial_charge, msm.pyunitwizard.get_value(reference)
    )
    assert set(map(tuple, msm.get(native, bonded_atom_pairs=True))) == {
        tuple(sorted((a.index, b.index))) for a, b in psf.topology.bonds()
    }
    np.testing.assert_array_equal(
        native.structures.coordinates.magnitude, original.magnitude
    )
    if psf_path:
        assert native.structures.box is None
    else:
        np.testing.assert_allclose(
            native.structures.box.magnitude[0], np.diag([10.0200299, 10.0200299, 8.5])
        )
    msm.set(
        native,
        element="atom",
        selection=[0],
        coordinates=np.zeros((1, 1, 3)) * original.units,
    )
    np.testing.assert_array_equal(
        msm.get(crd, element="atom", coordinates=True).magnitude, original.magnitude
    )


@pytest.mark.parametrize("selection", [[1, 0], 'atom_name in ["C12", "N"]'])
def test_select_after_alignment(inputs, selection):
    psf, crd = inputs
    native = msm.convert([psf, crd], selection=selection, structure_indices=[0, 0])
    assert native.topology.atoms.atom_id.tolist() == ["1", "2"]
    assert native.molecular_mechanics.partial_charge[1] == -0.125
    assert msm.get(native, n_bonds=True) == 1
    assert native.structures.box.shape == (2, 3, 3)
    np.testing.assert_array_equal(
        native.structures.coordinates.magnitude,
        msm.get(crd, element="atom", coordinates=True).magnitude[[0, 0], :2],
    )


@pytest.mark.parametrize(
    "field", ["natom", "positions", "resname", "attype", "atomno", "resno"]
)
def test_incompatible_even_outside_requested_subset(inputs, field):
    psf, crd = inputs
    if field == "natom":
        crd.natom -= 1
    elif field == "positions":
        crd.positions = crd.positions[:-1]
    elif field == "resno":
        crd.resno[-1] += 1
    else:
        column = getattr(crd, field)
        column[-1] = "MISMATCH" if field != "atomno" else column[-2]
    with pytest.raises(StructuralInconsistencyError, match="PSF and CRD"):
        msm.convert([crd, psf], selection=[0])


def test_psf_crd_records_origin_and_rejects_strict_mass_loss(
    inputs, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    psf, crd = inputs
    with pytest.raises(msm.NotCompatibleConversionError):
        msm.convert([crd, psf], strict=True)
    _, view = msm.convert([crd, psf], selection=[0], return_recorda=True)
    operation = recorda.inspect_operation(view.journal_path, view.operation_id)
    leg = operation.operations[0]["outputs"]["conversion_path"][0]
    assert leg["psf_read"]["assignments_retained"]
    details = leg["psf_crd"]
    assert details["n_checked_atoms"] == 134
    assert details["coordinate_source"] == "openmm.CharmmCrdFile"
    assert (
        details["inventory_source"] == details["box_source"] == "openmm.CharmmPsfFile"
    )
