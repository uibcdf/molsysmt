"""Check native coordinate-only exports independently of file readers."""

import re

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError
from molsysmt.form import _dict_modules, load_converter
from molsysmt.native import MolSys, Structures, Topology

EDGES = {("molsysmt.MolSys", "XYZ"), ("molsysmt.Structures", "XYZ")}
VALUES = np.arange(36, dtype=float).reshape(3, 4, 3) / 8


def _source(form, alternate=False):
    kwargs = {}
    if alternate:
        kwargs["alternate_location"] = [
            {},
            {
                1: {
                    "location_id": ["B"],
                    "occupancy": np.array([0.4]),
                    "atom_id": ["21"],
                    "b_factor": puw.quantity([0.01], "nm**2"),
                    "coordinates": puw.quantity([[1.0, 1.0, 1.0]], "nm"),
                }
            },
            {},
        ]
    frames = Structures(coordinates=puw.quantity(VALUES * 10, "angstrom"), **kwargs)
    if form == "molsysmt.Structures":
        return frames
    return MolSys._from_partial_domains(topology=Topology(n_atoms=4), structures=frames)


def _direct(item, atoms, rows):
    module = _dict_modules[msm.get_form(item)]
    adapter = load_converter(module, module._convert_to["XYZ"])
    return adapter(item, atom_indices=atoms, structure_indices=rows)


@pytest.mark.parametrize("form,target", sorted(EDGES))
@pytest.mark.parametrize("units", [["nm", "ps"], ["pm", "fs"]])
@pytest.mark.parametrize(
    "atoms,rows", [([3, 1, 3], [2, 0, 2]), ([0], []), ([], [1, 0]), ([], [])]
)
def test_owned_rank_three_projection_and_readback(form, target, units, atoms, rows):
    with puw.context(standard_units=units):
        item = _source(form)
        assert msm.get_form(item) == form
        direct = _direct(item, atoms, rows)
        output, report = msm.convert(
            item,
            to_form=target,
            selection=atoms,
            structure_indices=rows,
            return_report=True,
            strict=True,
        )
        assert report.outcome == "equivalent" and not report.is_exhaustive
        expected = VALUES[rows][:, atoms]
        for xyz in (direct, output):
            assert msm.get_form(xyz) == target
            assert puw.get_unit(xyz) == puw.unit("nm")
            np.testing.assert_allclose(puw.get_value(xyz, to_unit="nm"), expected)
        if expected.size:
            msm.set(
                output,
                element="atom",
                selection=[1],
                structure_indices=[1],
                coordinates=puw.quantity(np.full((1, 1, 3), 10.0), "angstrom"),
            )
            np.testing.assert_allclose(puw.get_value(direct, to_unit="nm"), expected)
            np.testing.assert_allclose(
                puw.get_value(msm.get(item, coordinates=True), to_unit="nm"), VALUES
            )
            expected[1, 1] = 1.0
            rebuilt = msm.convert(output, to_form="molsysmt.Structures")
            np.testing.assert_allclose(
                puw.get_value(rebuilt.coordinates, to_unit="nm"), expected
            )


@pytest.mark.parametrize("form,target", sorted(EDGES))
def test_selected_alternates_and_strict_refusal(form, target):
    item = _source(form, alternate=True)
    for atoms, rows in [([1], [2, 0, 2]), ([0, 2], [1]), ([], [1]), ([1], [])]:
        output, report = msm.convert(
            item,
            to_form=target,
            selection=atoms,
            structure_indices=rows,
            strict=True,
            return_report=True,
        )
        assert not report.issues
        np.testing.assert_allclose(
            puw.get_value(output, to_unit="nm"), VALUES[rows][:, atoms]
        )
    kwargs = dict(to_form=target, selection=[1, 1], structure_indices=[1, 2, 1])
    out, report = msm.convert(item, **kwargs, return_report=True)
    assert [(i.attribute, i.scope) for i in report.issues] == [
        ("alternate_location", "structures")
    ]
    assert report.outcome == "lossy"
    np.testing.assert_allclose(
        puw.get_value(out, to_unit="nm"), VALUES[[1, 2, 1]][:, [1, 1]]
    )
    with pytest.raises(msm.NotCompatibleConversionError, match="alternate_location"):
        msm.convert(item, **kwargs, strict=True)


@pytest.mark.parametrize("form,target", sorted(EDGES))
@pytest.mark.parametrize("disabled", ["coordinates", "structure_indices"])
def test_missing_coordinates_are_not_an_equivalent_array(form, target, disabled):
    if disabled == "coordinates":
        item = (
            Structures(time=puw.quantity([0, 1], "ps"))
            if form == "molsysmt.Structures"
            else MolSys._from_partial_domains(topology=Topology(n_atoms=4))
        )
        rows = "all"
    else:
        item = _source(form)
        rows = None
    report = msm.get_conversion_report(item, to_form=target, structure_indices=rows)
    assert report.outcome == "rejected"
    assert [(i.kind, i.attribute) for i in report.issues] == [
        ("missing_input", "coordinates")
    ]
    with pytest.raises(msm.NotCompatibleConversionError, match="coordinates"):
        _direct(item, "all", rows)
    for options in ({}, {"strict": True}, {"return_report": True}):
        with pytest.raises(msm.NotCompatibleConversionError, match="coordinates"):
            msm.convert(item, to_form=target, structure_indices=rows, **options)


@pytest.mark.parametrize("form,target", sorted(EDGES))
@pytest.mark.parametrize(
    "atoms,rows", [([True], [0]), ([0], [False]), ([-1], [0]), ([0], [3]), ([4], [0])]
)
def test_bad_positions_are_not_silently_cast(form, target, atoms, rows):
    item = _source(form)
    with pytest.raises(ArgumentError):
        _direct(item, atoms, rows)
    with pytest.raises(ArgumentError):
        msm.convert(item, to_form=target, selection=atoms, structure_indices=rows)


@pytest.mark.parametrize("form,target", sorted(EDGES))
def test_reopen_native_coordinate_projection_and_rejection(form, target, tmp_path):
    recorda = pytest.importorskip("recorda")
    item = _source(form, alternate=True)
    path = tmp_path / "xyz"
    with recorda.session("xyz", path=path):
        result = msm.convert(
            item,
            to_form=target,
            selection=[1],
            structure_indices=[1, 0, 1],
            return_report=True,
            return_recorda=True,
        )
        with pytest.raises(msm.NotCompatibleConversionError) as strict:
            msm.convert(item, to_form=target, strict=True, return_recorda=True)
        with pytest.raises(msm.NotCompatibleConversionError) as missing:
            msm.convert(
                item, to_form=target, structure_indices=None, return_recorda=True
            )
    view = result[-1]
    out = recorda.inspect_operation(path, view.operation_id).operations[0]["outputs"]
    assert out["xyz_preflight"]["fields"] == ["alternate_location"]
    assert out["conversion_path"][-1]["coordinate_projection"] == {
        "n_atoms": 1,
        "n_structures": 3,
        "length_unit": "nm",
        "positions": "stored",
    }
    for error, reason, fields in [
        (strict, "strict_loss", ["alternate_location"]),
        (missing, "missing_conversion_inputs", ["coordinates"]),
    ]:
        oid = re.search(r"operation_id=([0-9a-f-]+)", str(error.value.__notes__))[1]
        refusal = recorda.inspect_operation(path, oid).operations[0]["outputs"][
            "rejection"
        ]
        assert refusal["reason"] == reason and refusal["fields"] == fields
