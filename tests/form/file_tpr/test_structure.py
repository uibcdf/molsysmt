from struct import pack

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw

EDGES = {
    ("file:tpr", "molsysmt.MolSys"),
    ("file:tpr", "molsysmt.Structures"),
    ("file:tpr", "molsysmt.Topology"),
}


def _xdr_text(value):
    return pack(">ii", len(value) + 1, len(value)) + value + bytes(-len(value) % 4)


def _fixture(
    path, real_code, *, version=138, malformed_bond=False, has_input_record=False
):
    """Writing a literal TPX body with two copies of one declared water type."""

    def integers(*values):
        return pack(">" + "i" * len(values), *values)

    def reals(values):
        return pack(">" + real_code * len(values), *values)

    positions = np.arange(18).reshape(6, 3) / 32
    velocities = positions / -4
    box = np.array([[4.0, 0, 0], [0.25, 3, 0], [-0.5, 0.125, 2]])
    body = reals(box.ravel()) + reals([0.0] * 18)
    symbols = (b"two water occurrences", b"SOLmodel", b"SOL", b"OW", b"HW1", b"HW2")
    body += integers(len(symbols))
    body += b"".join(pack(">Q", len(symbol)) + symbol for symbol in symbols)
    body += integers(0, 1, 1, 64) + pack(">d", 12.0) + reals([1.0, 0.096, 0.15])
    body += integers(1, 1, 3, 1)  # One molecule type with three atoms and one group.
    for number, mass in [(8, 16.0), (1, 1.0), (1, 1.0)]:
        body += reals([mass, 0.0, mass, 0.0]) + pack(">HHiii", 0, 0, 0, 0, number)
    body += integers(3, 4, 5, *([0] * 6), 2, 37) + b"A"
    for kind in range(95):
        if kind == 78 and version < 137:
            continue
        if kind == 4:  # Connectivity-only edge, no parameter slot.
            body += integers(3, -1, 0, 1)
        elif kind == 64:
            body += integers(4, 0, 0, 1, 3 if malformed_bond else 2)
        else:
            body += integers(0)
    body += integers(3, 0, 1, 2, 3, 3, 0, 0, 0, 0, 0)  # Charge groups and exclusions.
    body += integers(1, 0, 2, 3, 0, 0, 6)  # One block, two copies, six particles.
    body += b"\0" + integers(*([0] * 23)) + pack(">q", 0)  # CMAP, groups, exclusions.
    body += reals(positions.ravel()) + reals(velocities.ravel())
    if has_input_record:
        body += integers(0) + b"\0" + integers(0)
    width = 8 if real_code == "d" else 4
    flags = (
        integers(6, 0, 0)
        + reals([0.0])
        + integers(int(has_input_record), 1, 1, 1, 0, 1)
    )
    header = _xdr_text(b"VERSION synthetic") + integers(
        width, version, 29 if version >= 137 else 28
    )
    header += _xdr_text(b"release") + flags + pack(">q", len(body))
    path.write_bytes(header + body + bytes(-len(body) % 4))
    return positions, velocities, box


@pytest.mark.parametrize(
    ("precision", "version"), [("f", 133), ("d", 138), ("f", 139), ("d", 140)]
)
def test_native_tpr_structure_domains(tmp_path, precision, version):
    from molsysmt.form import _dict_modules, load_converter
    from molsysmt.native.tpr_file_handler import TprFileHandler

    source = tmp_path / "waters.tpr"
    xyz, velocities, box = _fixture(source, precision, version=version)
    form = _dict_modules["file:tpr"]
    for target in ["molsysmt.MolSys", "molsysmt.Topology", "molsysmt.Structures"]:
        direct = load_converter(form, form._convert_to[target])
        system = msm.convert(source, to_form=target)
        assert msm.get_form(system) == msm.get_form(direct(source)) == target
    molsys = msm.convert(source)
    np.testing.assert_array_equal(
        puw.get_value(molsys.structures.coordinates, to_unit="nm"), xyz[None]
    )
    np.testing.assert_array_equal(
        puw.get_value(molsys.structures.velocities, to_unit="nm/ps"), velocities[None]
    )
    np.testing.assert_array_equal(
        puw.get_value(molsys.structures.box, to_unit="nm"), box[None]
    )
    assert msm.get(source, n_atoms=True, n_structures=True, n_molecules=True) == [
        6,
        1,
        2,
    ]
    assert list(molsys.topology.groups["group_id"]) == ["37A", "37A"]
    assert list(molsys.topology.groups["molecule_index"]) == [0, 1]
    assert list(molsys.topology.molecules["molecule_name"]) == ["SOLmodel", "SOLmodel"]
    assert msm.get(molsys, n_chains=True) == 0
    assert (
        list(msm.get(source, element="atom", atom_name=True))
        == ["OW", "HW1", "HW2"] * 2
    )
    np.testing.assert_array_equal(
        msm.get(source, element="bond", bonded_atom_pairs=True),
        [[0, 1], [0, 2], [3, 4], [3, 5]],
    )
    assert msm.get(molsys, connectivity_completeness=True) == "partial"
    handler = TprFileHandler(source)
    inventory = handler.read_structure(include_vectors=False)
    assert inventory["inventory"]["bonds"].shape == (4, 2)
    assert inventory["coordinates"] is None and inventory["velocities"] is None
    geometry = handler.read_structure(include_inventory=False)
    assert geometry["inventory"] is None
    np.testing.assert_array_equal(geometry["coordinates"], xyz)


def test_tpr_with_xtc_follows_particle_and_trajectory_axes(tmp_path):
    from molsysmt.native import Structures

    tpr = tmp_path / "model.tpr"
    xtc = tmp_path / "states.xtc"
    xyz, _, box = _fixture(tpr, "d")
    trajectory = np.stack([xyz, xyz + 1, xyz + 2])
    msm.convert(
        Structures(
            coordinates=puw.quantity(trajectory, "nm"),
            box=puw.quantity(np.repeat(box[None], 3, axis=0), "nm"),
        ),
        to_form=xtc,
    )
    combined = msm.convert(
        [tpr, xtc], selection='atom_name == "OW"', structure_indices=[2, 0, 2]
    )
    np.testing.assert_allclose(
        puw.get_value(combined.structures.coordinates, to_unit="nm"),
        trajectory[[2, 0, 2]][:, [0, 3]],
        atol=0.0005,
        rtol=0,
    )
    assert list(combined.topology.atoms["atom_name"]) == ["OW", "OW"]
    assert list(combined.topology.groups["molecule_index"]) == [0, 1]


def test_tpr_provenance_records_particle_projection(tmp_path, monkeypatch):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "recorda"))
    source = tmp_path / "mapped.tpr"
    _fixture(source, "d")
    output, journal = msm.convert(source, atom_indices=[5, 1], return_recorda=True)
    assert output.topology.n_atoms == 2
    (leg,) = journal.operations[0]["outputs"]["conversion_path"]
    evidence = leg["tpr_read"]
    assert evidence["version"] == 138
    assert evidence["output_to_source_particles"]["sample"] == [1, 5]
    assert evidence["source_particles"] == 6


def test_invalid_tpr_bond_index_never_returns_a_partial_inventory(tmp_path):
    source = tmp_path / "malformed.tpr"
    _fixture(source, "d", malformed_bond=True)
    assert msm.get(source, n_atoms=True) == 6
    with pytest.raises(OSError, match="outside the declared axis"):
        msm.convert(source)


def test_unrepresented_mechanical_terms_keep_the_structural_route(tmp_path):
    source = tmp_path / "waters.tpr"
    _fixture(source, "d", has_input_record=True)
    with pytest.raises(NotImplementedError, match="interaction function 4"):
        msm.third_party.gromacs.import_tpr_parameters(source)
    assert msm.convert(source).topology.n_atoms == 6


def test_older_tpr_supports_header_queries_without_decoding_its_inventory(tmp_path):
    source = tmp_path / "older.tpr"
    _fixture(source, "d", version=132)
    assert msm.get(source, n_atoms=True) == 6
    assert not msm.has_attribute(source, "atom_name")
    with pytest.raises(OSError, match="version 133 through 140"):
        msm.convert(source)


def test_future_tpr_layout_is_rejected_before_structural_projection(tmp_path):
    source = tmp_path / "future.tpr"
    _fixture(source, "d", version=141)
    with pytest.raises(OSError, match="Unsupported TPR file version"):
        msm.convert(source)
