"""
Getter tests for the file:inpcrd form.

The form declares n_atoms, n_structures, coordinates, velocities and box in its
`attributes.py`, but implemented none of the corresponding getters: every
`get_*_from_*` call fell through to a raw AttributeError. These tests pin the
implemented getters and the two behaviours that depended on them.

Oracle: the bundled pentalanine system (prmtop + inpcrd, 5207 atoms), plus
openmm.AmberInpcrdFile as the numerical source of truth for coordinates.
"""

from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt import systems
from molsysmt._private.smonitor import NotImplementedMethodError
from molsysmt.form import _dict_modules, load_converter

N_ATOMS = 5207
READER_EDGE = ("file:inpcrd", "openmm.AmberInpcrdFile")
STRUCTURES_EDGE = ("file:inpcrd", "molsysmt.Structures")
OPEN_STRUCTURES_EDGE = ("openmm.AmberInpcrdFile", "molsysmt.Structures")
IDENTITY_EDGES = {(form, form) for form in READER_EDGE}
EDGES = {READER_EDGE, STRUCTURES_EDGE, OPEN_STRUCTURES_EDGE} | IDENTITY_EDGES


@pytest.fixture()
def inpcrd():
    return systems["pentalanine"]["pentalanine.inpcrd"]


@pytest.fixture()
def prmtop():
    return systems["pentalanine"]["pentalanine.prmtop"]


@pytest.fixture()
def tiny_inpcrd(tmp_path):
    """A well-formed inpcrd holding a different number of atoms (3)."""
    path = tmp_path / "tiny.inpcrd"
    path.write_text(
        "TINY\n    3\n"
        + "".join(f"{value:12.7f}" for value in [1.0, 0.0, 0.0, 2.0, 0.0, 0.0])
        + "\n"
        + "".join(f"{value:12.7f}" for value in [3.0, 0.0, 0.0])
        + "\n"
    )
    return str(path)


# ---------------------------------------------------------------------------
# Contract: every attribute declared as available has a working getter
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "getter",
    [
        "get_n_atoms_from_system",
        "get_atom_index_from_atom",
        "get_n_structures_from_system",
        "get_coordinates_from_system",
        "get_velocities_from_system",
        "get_box_from_system",
        "get_box_shape_from_system",
        "get_box_lengths_from_system",
        "get_box_angles_from_system",
        "get_box_volume_from_system",
        "get_structure_id_from_system",
        "get_coordinates_from_atom",
        "get_velocities_from_atom",
    ],
)
def test_getter_is_implemented(getter):
    assert hasattr(_dict_modules["file:inpcrd"], getter)


# ---------------------------------------------------------------------------
# Regression: msm.get on an inpcrd used to raise a raw AttributeError
# ---------------------------------------------------------------------------


def test_get_n_atoms(inpcrd):
    assert msm.get(inpcrd, n_atoms=True) == N_ATOMS


def test_get_n_structures(inpcrd):
    assert msm.get(inpcrd, n_structures=True) == 1


def test_get_coordinates_shape(inpcrd):
    assert msm.get(inpcrd, coordinates=True).shape == (1, N_ATOMS, 3)


def test_get_box_shape(inpcrd):
    assert msm.get(inpcrd, box=True).shape == (1, 3, 3)


def test_get_velocities_is_none_when_file_has_none(inpcrd):
    # pentalanine.inpcrd carries no velocities; only restart files do
    assert msm.get(inpcrd, velocities=True) is None


# ---------------------------------------------------------------------------
# Parity: coordinates against openmm.AmberInpcrdFile
# ---------------------------------------------------------------------------


def test_parity_coordinates_with_openmm(inpcrd):
    from openmm.app import AmberInpcrdFile

    reference = np.array(
        puw.get_value(AmberInpcrdFile(inpcrd).getPositions(), to_unit="nm")
    )
    coordinates = puw.get_value(msm.get(inpcrd, coordinates=True)[0], to_unit="nm")
    assert np.allclose(coordinates, reference)


# ---------------------------------------------------------------------------
# The n_atoms getter is what lets a topology+coordinates pair be validated
# ---------------------------------------------------------------------------


def test_n_atoms_agrees_with_matching_prmtop(inpcrd, prmtop):
    assert msm.get(inpcrd, n_atoms=True) == msm.get(prmtop, n_atoms=True)


def test_openmm_reader_distinguishes_absent_and_stored_restart_fields(
    tiny_inpcrd, monkeypatch
):
    app = pytest.importorskip("openmm.app")
    source = app.AmberInpcrdFile(tiny_inpcrd)
    assert not msm.has_attribute(source, "velocities")
    assert msm.has_attribute(source, "velocities", include_none=True)
    assert not msm.has_attribute(source, "box")
    assert not msm.has_attribute(source, "box_lengths")
    assert not msm.has_attribute(source, "structure_id")
    assert not msm.has_attribute(tiny_inpcrd, "velocities")
    assert not msm.has_attribute(tiny_inpcrd, "box")
    assert msm.get(source, velocities=True) is None
    expected = puw.get_value(source.getPositions(), to_unit="nm")
    np.testing.assert_allclose(
        puw.get_value(msm.get(source, coordinates=True), to_unit="nm"), [expected]
    )

    # Append an AMBER restart velocity block and orthogonal cell.
    path = Path(tiny_inpcrd)
    records = ([1, 2, 3, 4, 5, 6], [7, 8, 9], [20, 30, 40, 90, 90, 90])
    with path.open("a") as handle:
        for record in records:
            handle.write("".join(f"{x:12.7f}" for x in record) + "\n")
    source = app.AmberInpcrdFile(tiny_inpcrd)
    assert msm.has_attribute(source, "velocities")
    assert msm.has_attribute(source, "box_lengths")
    observed = msm.get(
        source,
        structure_indices=[0, 0],
        coordinates=True,
        velocities=True,
        box=True,
        output_type="dictionary",
    )
    for name, unit, quantity in (
        ("coordinates", "nm", source.getPositions()),
        ("velocities", "nm/ps", source.getVelocities()),
        ("box", "nm", source.getBoxVectors()),
    ):
        values = puw.get_value(quantity, to_unit=unit)
        np.testing.assert_allclose(
            puw.get_value(observed[name], to_unit=unit), [values, values]
        )

    opens = []
    original = app.AmberInpcrdFile.__init__

    def counted(reader, filename, *args, **kwargs):
        opens.append(filename)
        original(reader, filename, *args, **kwargs)

    monkeypatch.setattr(app.AmberInpcrdFile, "__init__", counted)
    atoms = [2, 0, 2]
    for item in (source, tiny_inpcrd):
        blocks = list(
            msm.Iterator(
                item,
                selection=atoms,
                structure_indices=[0, 0, 0],
                chunk=2,
                coordinates=True,
                velocities=True,
                box=True,
                structure_index=True,
                output_type="dictionary",
            )
        )
        assert [block["structure_index"] for block in blocks] == [[0, 0], [0]]
        for block in blocks:
            size = len(block["structure_index"])
            for name, unit in (
                ("coordinates", "nm"),
                ("velocities", "nm/ps"),
                ("box", "nm"),
            ):
                expected = puw.get_value(observed[name], to_unit=unit)[:size]
                if name != "box":
                    expected = expected[:, atoms]
                np.testing.assert_allclose(
                    puw.get_value(block[name], to_unit=unit), expected
                )
        assert list(msm.Iterator(item, structure_indices=[], coordinates=True)) == []
    assert opens == [tiny_inpcrd, tiny_inpcrd]


def test_matching_prmtop_and_inpcrd_are_one_molecular_system(prmtop, inpcrd):
    assert msm.basic.is_a_molecular_system([prmtop, inpcrd]) is True


def test_mismatched_prmtop_and_inpcrd_are_not_a_molecular_system(prmtop, tiny_inpcrd):
    # Without get_n_atoms_from_system the atom-count probe raised, the exception
    # was swallowed, and this pair was silently accepted as a valid system.
    assert msm.basic.is_a_molecular_system([prmtop, tiny_inpcrd]) is False


def test_composition_keeps_amber_particle_correspondence(prmtop, inpcrd):
    app = pytest.importorskip("openmm.app")
    selected = [62, 63, 64]
    topology = app.AmberPrmtopFile(prmtop).topology
    coordinates = app.AmberInpcrdFile(inpcrd).getPositions()
    source_atoms = list(topology.atoms())
    expected = np.asarray(puw.get_value(coordinates, to_unit="nm"))
    result = msm.convert(
        [prmtop, inpcrd], selection=selected, to_form="molsysmt.MolSys"
    )
    assert result.topology.atoms["atom_name"].tolist() == [
        source_atoms[index].name for index in selected
    ]
    np.testing.assert_allclose(
        puw.get_value(result.structures.coordinates, to_unit="nm"),
        expected[None, selected],
    )


@pytest.mark.parametrize("route", ["direct", "public"])
@pytest.mark.parametrize(
    "atoms,structures,message",
    [
        ("all", "all", None),
        ([0, 1, 2], [0], None),
        ([2, 1, 0], "all", "source order"),
        ([1], "all", "complete atom inventory"),
        ([], "all", "complete atom inventory"),
        ("all", [], "single source structure"),
        ("all", [0, 0], "single source structure"),
    ],
)
def test_openmm_coordinate_reader_requires_a_complete_record(
    tiny_inpcrd, route, atoms, structures, message
):
    pytest.importorskip("openmm")
    source, target = READER_EDGE
    module = _dict_modules[source]
    if route == "direct":
        convert = load_converter(module, module._convert_to[target])
        options = {"atom_indices": atoms, "structure_indices": structures}
    else:
        convert = msm.convert
        options = {
            "to_form": target,
            "selection": atoms,
            "structure_indices": structures,
        }
    if message is not None:
        with pytest.raises(NotImplementedMethodError, match=message):
            convert(tiny_inpcrd, **options)
        return
    result = convert(tiny_inpcrd, **options)
    assert msm.get_form(result) == target
    np.testing.assert_allclose(
        puw.get_value(result.getPositions(), to_unit="nm"),
        [[0.1, 0.0, 0.0], [0.2, 0.0, 0.0], [0.3, 0.0, 0.0]],
    )


@pytest.mark.parametrize("source_form,target", [STRUCTURES_EDGE, OPEN_STRUCTURES_EDGE])
def test_native_coordinate_conversion_honors_reordered_and_repeated_atoms(
    tiny_inpcrd, source_form, target
):
    app = pytest.importorskip("openmm.app")
    source = (
        tiny_inpcrd
        if source_form == "file:inpcrd"
        else app.AmberInpcrdFile(tiny_inpcrd)
    )
    assert msm.get(source, n_atoms=True) == 3
    assert msm.get(source, element="atom", atom_index=True) == [0, 1, 2]
    module = _dict_modules[source_form]
    atoms = [2, 0, 2]
    direct = load_converter(module, module._convert_to[target])(
        source, atom_indices=atoms
    )
    public = msm.convert(source, to_form=target, selection=atoms)
    for result in (direct, public):
        assert msm.get_form(result) == target
        np.testing.assert_allclose(
            puw.get_value(result.coordinates, to_unit="nm"),
            [[[0.3, 0.0, 0.0], [0.1, 0.0, 0.0], [0.3, 0.0, 0.0]]],
        )


@pytest.mark.parametrize(
    "suffix,error",
    [("prmtop", NotImplementedMethodError), ("inpcrd", NotImplementedError)],
)
def test_amber_file_subset_is_rejected_before_modifying_the_destination(
    suffix, error, tmp_path
):
    pytest.importorskip("openmm")
    source = Path(msm.systems["pentalanine"][f"pentalanine.{suffix}"])
    original = source.read_bytes()
    destination = tmp_path / f"selected.{suffix}"
    destination.write_bytes(b"existing destination")
    with pytest.raises(error):
        msm.convert(source, selection=[62, 63], to_form=destination)
    assert source.read_bytes() == original
    assert destination.read_bytes() == b"existing destination"


def test_amber_coordinate_identity_preserves_parser_and_file_bytes(inpcrd, tmp_path):
    app = pytest.importorskip("openmm.app")
    file_module = _dict_modules["file:inpcrd"]
    direct = load_converter(file_module, file_module._convert_to["file:inpcrd"])
    direct_file = direct(inpcrd, output_filename=tmp_path / "direct.inpcrd")
    public_file = msm.convert(inpcrd, to_form=tmp_path / "public.inpcrd")
    assert (
        Path(direct_file).read_bytes()
        == Path(public_file).read_bytes()
        == Path(inpcrd).read_bytes()
    )
    reader = app.AmberInpcrdFile(inpcrd)
    reader_module = _dict_modules["openmm.AmberInpcrdFile"]
    direct = load_converter(
        reader_module, reader_module._convert_to["openmm.AmberInpcrdFile"]
    )
    assert direct(reader) is reader
    assert msm.convert(reader, to_form="openmm.AmberInpcrdFile") is reader
    with pytest.raises(NotImplementedMethodError):
        msm.convert(reader, to_form="openmm.AmberInpcrdFile", selection=[62, 63, 64])


@pytest.mark.parametrize(
    "selection, expected",
    [("all", [0, 1, 2]), ([2, 0, 2], [2, 0, 2]), (1, [1]), ([], [])],
)
def test_atom_indices_preserve_source_positions(tiny_inpcrd, selection, expected):
    assert (
        msm.get(tiny_inpcrd, element="atom", selection=selection, atom_index=True)
        == expected
    )


def test_atom_indices_align_with_selected_coordinates(tiny_inpcrd):
    indices, coordinates = msm.get(
        tiny_inpcrd,
        element="atom",
        selection=[2, 0, 2],
        atom_index=True,
        coordinates=True,
    )
    assert indices == [2, 0, 2]
    assert coordinates.shape == (1, 3, 3)
    np.testing.assert_allclose(
        puw.get_value(coordinates, to_unit="nm"),
        [[[0.3, 0.0, 0.0], [0.1, 0.0, 0.0], [0.3, 0.0, 0.0]]],
    )


def test_atom_index_query_reads_metadata_without_coordinate_conversion(
    inpcrd, monkeypatch
):
    from importlib import import_module

    converter = import_module("molsysmt.form.file_inpcrd.to_molsysmt_Structures")

    def reject_coordinate_conversion(*args, **kwargs):
        raise AssertionError("An atom-index query must not load coordinate arrays.")

    monkeypatch.setattr(
        converter, "to_molsysmt_Structures", reject_coordinate_conversion
    )
    indices = msm.get(inpcrd, element="atom", atom_index=True)
    assert indices == list(range(N_ATOMS))
