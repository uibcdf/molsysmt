"""Exercise both directions of each declarative YAML boundary on real selections."""

from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from tests.native.test_molsys import build_minimal_molsys

KINDS = {"MolSys": "molsys", "Topology": "topology", "Structures": "structures"}
EDGES = set()
for name, kind in KINDS.items():
    file = f"file:{kind}_yaml"
    native = f"molsysmt.{name}"
    EDGES.update(
        {
            (file, file),
            (file, native),
            (file, native + "Dict"),
            (native, file),
            (native + "Dict", file),
        }
    )

ROWS = [2, 0, 2, 1]
ATOMS = [3, 1, 0]
XYZ = np.arange(36, dtype=float).reshape(3, 4, 3)


def _original(name):
    source = build_minimal_molsys(n_structures=3)
    source.structures.time = puw.quantity(np.arange(3) * 250.0, "fs")
    source.structures.box = puw.quantity(
        np.array([np.eye(3) * i for i in (10.0, 20.0, 30.0)]), "angstrom"
    )
    source.structures.temperature = puw.quantity(np.arange(3) + 298.0, "K")
    source.structures.potential_energy = puw.quantity(np.arange(3) - 12.0, "kJ/mol")
    source.structures.kinetic_energy = puw.quantity(np.arange(3) + 3.0, "kJ/mol")
    return source if name == "MolSys" else getattr(source, name.lower())


@pytest.mark.parametrize("source,target", sorted(EDGES))
@pytest.mark.parametrize("route", ["adapter", "public"])
def test_selected_yaml_edge(tmp_path, source, target, route):
    from molsysmt.form import _dict_modules, load_converter

    pytest.importorskip("yaml")
    file = next(form for form in (source, target) if form.startswith("file:"))
    name = next(key for key, kind in KINDS.items() if file == f"file:{kind}_yaml")
    native = "molsysmt." + name
    original = _original(name)
    src = tmp_path / "source.yaml"
    dst = tmp_path / "target.yaml"
    before = None
    if source == file:
        msm.convert(original, to_form=file, output_filename=src)
        before = src.read_bytes()
        item = src
    elif source == native:
        item = original
    else:
        item = msm.convert(original, to_form=source)

    kw = {"output_filename": dst} if target == file else {}
    if name != "Topology":
        kw["structure_indices"] = ROWS
    with puw.context(standard_units=["pm", "fs", "K", "kJ/mol", "radians", "e"]):
        if route == "adapter":
            adapter = _dict_modules[source]
            fn = load_converter(adapter, adapter._convert_to[target])
            result = fn(item, atom_indices=ATOMS, **kw)
        else:
            result = msm.convert(item, to_form=target, selection=ATOMS, **kw)
        if target == file:
            assert Path(result) == dst and dst.is_file()
        assert msm.get_form(result) == target
        if target != native:
            result = msm.convert(result, to_form=native)
        if name != "Structures":
            assert msm.get(result, element="atom", atom_id=True) == ["0", "1", "3"]
            assert msm.get(result, element="atom", atom_name=True) == ["N", "CA", "H"]
            assert msm.get(result, element="chain", chain_id=True) == ["A", "B"]
        if name == "MolSys":
            assert msm.get(result, n_bonds=True) == 1
            np.testing.assert_array_equal(
                msm.get(result, element="bond", bonded_atom_pairs=True), [[0, 1]]
            )
        if name != "Topology":
            a = ATOMS if name == "Structures" else sorted(ATOMS)
            for field, unit, expected in (
                ("coordinates", "nm", XYZ[ROWS][:, a]),
                ("time", "ps", np.array(ROWS) * 0.25),
                (
                    "box",
                    "nm",
                    np.eye(3)[None, :, :] * (np.array(ROWS) + 1)[:, None, None],
                ),
                ("temperature", "K", np.array(ROWS) + 298),
                ("total_energy", "kJ/mol", np.array(ROWS) * 2 - 9),
            ):
                observed = msm.get(result, **{field: True})
                np.testing.assert_allclose(
                    puw.get_value(observed, to_unit=unit), expected
                )
            assert list(msm.get(result, structure_id=True)) == ["2", "0", "2", "1"]
    if before is not None:
        assert src.read_bytes() == before
    assert msm.get(item, n_atoms=True) == 4
    if name != "Topology":
        np.testing.assert_array_equal(
            puw.get_value(msm.get(item, coordinates=True), to_unit="nm"), XYZ
        )


@pytest.mark.parametrize("name", KINDS)
def test_full_yaml_copy_keeps_comments_and_path(tmp_path, name):
    pytest.importorskip("yaml")
    form = f"file:{KINDS[name]}_yaml"
    src = tmp_path / "input.yaml"
    dst = tmp_path / "output.yaml"
    msm.convert(_original(name), to_form=form, output_filename=src)
    before = b"# retained annotations\n" + src.read_bytes()
    src.write_bytes(before)
    assert Path(msm.convert(src, to_form=form, output_filename=dst)) == dst
    assert src.read_bytes() == dst.read_bytes() == before
    assert Path(msm.convert(dst, to_form=form, output_filename=dst)) == dst
    assert dst.read_bytes() == before


@pytest.mark.parametrize("name", list(KINDS))
def test_yaml_preflight_matches_typed_writer_and_document_record(
    tmp_path, monkeypatch, name
):
    pytest.importorskip("yaml")
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "private"))
    native = _original(name)
    path = tmp_path / "new.yaml"
    form = "file:" + KINDS[name] + "_yaml"
    _, report = msm.convert(
        native, to_form=form, output_filename=path, return_report=True, strict=True
    )
    assert report.is_exhaustive and report.issues == ()
    for selection, method in [("all", "byte_copy"), ([0, 1], "serialize")]:
        dest = tmp_path / (method + ".yaml")
        _, view = msm.convert(
            path,
            to_form=form,
            selection=selection,
            output_filename=dest,
            return_recorda=True,
        )
        reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
        (leg,) = reopened.operations[0]["outputs"]["conversion_path"]
        facts = leg["yaml_document"]
        assert facts["method"] == method
        if method == "serialize":
            assert facts["kind"] == KINDS[name]
            assert facts["version"] in ("0.2", "0.3")
            assert msm.get(dest, n_atoms=True) == 2
        else:
            assert path.read_bytes() == dest.read_bytes()


def test_structure_document_preflight_protects_existing_file(tmp_path):
    pytest.importorskip("yaml")
    source = _original("Structures")
    source.bioassembly = {"1": []}
    path = tmp_path / "protected.yaml"
    path.write_bytes(b"# existing")
    with pytest.raises(msm.NotCompatibleConversionError, match="bioassembly"):
        msm.convert(
            source, to_form="file:structures_yaml", output_filename=path, strict=True
        )
    assert path.read_bytes() == b"# existing"
    _, report = msm.convert(
        source, to_form="file:structures_yaml", output_filename=path, return_report=True
    )
    assert [(issue.attribute, issue.scope) for issue in report.issues] == [
        ("bioassembly", "structures")
    ]


def test_molsys_document_reports_stored_mechanics():
    source = _original("MolSys")
    msm.set(source, partial_charge=[0.1, -0.1, 0.0, 0.0])
    report = msm.get_conversion_report(source, to_form="file:molsys_yaml")
    assert any(
        issue.attribute == "partial_charge" and issue.scope == "molecular_mechanics"
        for issue in report.issues
    )
