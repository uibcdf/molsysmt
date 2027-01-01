"""Exercise selected chain scopes and affine transforms with independent readers."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import NotCompatibleConversionError

from .test_declared_native_edges import CIF_FORMS
from .test_native_cif_export import source  # noqa: F401


@pytest.fixture
def pair(source):  # noqa: F811
    molecule = msm.merge([source, source], keep_ids=False)
    molecule.topology.chains["chain_id"] = ["K", "Z"]
    molecule.structures.bioassembly = {
        "7": {
            "chain_indices": [[0], [1, 0], [1]],
            "rotations": [
                np.eye(3),
                np.array([[0.0, -1, 0], [1, 0, 0], [0, 0, 1]]),
                np.eye(3),
            ],
            "translations": puw.quantity(
                [[0.0, 0, 0], [1.0, -2, 3], [4.0, 5, 6]], "nm"
            ),
        },
        "02": {
            "chain_indices": [1],
            "rotations": [np.eye(3), np.eye(3)],
            "translations": [puw.quantity([0.0, 0, 1.0], "angstrom")] * 2,
        },
    }
    return molecule


def _check(assemblies):
    assert list(assemblies) == ["7", "02"]
    assert assemblies["7"]["chain_indices"] == [[0], [1, 0], [1]]
    assert assemblies["02"]["chain_indices"] == [1]
    np.testing.assert_equal(
        assemblies["7"]["rotations"][1], [[0, -1, 0], [1, 0, 0], [0, 0, 1]]
    )
    for key, expected in [
        ("7", [[0, 0, 0], [1, -2, 3], [4, 5, 6]]),
        ("02", [[0, 0, 0.1]] * 2),
    ]:
        actual = [
            puw.get_value(q, to_unit="nm") for q in assemblies[key]["translations"]
        ]
        np.testing.assert_allclose(actual, expected)


@pytest.mark.parametrize("target", sorted(CIF_FORMS))
def test_native_assembly_scope_order_and_units(pair, target, tmp_path):
    filename = tmp_path / ("assembly." + target[5:])
    _, report = msm.convert(pair, to_form=filename, return_report=True)
    assert "bioassembly" not in {issue.attribute for issue in report.issues}
    for options in ({}, {"cif_block_index": 0}):
        result = msm.convert(filename, get_missing_bonds=False, **options)
        assert list(result.topology.chains.chain_id) == ["K", "Z"]
        assert list(result.topology.chains.chain_name) == ["A", "A"]
        _check(result.structures.bioassembly)
    _check(
        msm.convert(
            filename, to_form="molsysmt.Structures", cif_block_index=0
        ).bioassembly
    )
    _check(msm.get(filename, bioassembly=True))
    assert msm.get(filename, n_bioassemblies=True) == 2


@pytest.mark.parametrize("target", sorted(CIF_FORMS))
def test_construct_from_file_with_scoped_operators(pair, target, tmp_path):
    path = tmp_path / ("assembly." + target[5:])
    msm.convert(pair, to_form=path)
    result = msm.build.make_bioassembly(
        path, bioassembly="7", structure_indices=[1, 0, 1], return_report=True
    )
    out = result["molecular_system"]
    copies = result["report"]["chain_copies"]
    assert [c["source_chain_id"] for c in copies] == ["K", "K", "Z", "Z"]
    assert [c["operation_index"] for c in copies] == [0, 1, 1, 2]
    xyz = puw.get_value(pair.structures.coordinates, to_unit="nm")[[1, 0, 1]]
    expected = np.concatenate(
        [
            xyz[:, :3],
            xyz[:, :, [1, 0, 2]] * [-1, 1, 1] + [1, -2, 3],
            xyz[:, 3:] + [4, 5, 6],
        ],
        axis=1,
    )
    np.testing.assert_allclose(
        puw.get_value(out.structures.coordinates, to_unit="nm"), expected, atol=1e-13
    )
    assert out.get(n_bonds=True) == 8
    assert out.structures.structure_id.tolist() == ["52", "017", "52"]
    for c, start, source_start in zip(copies, [0, 3, 6, 9], [0, 0, 3, 3], strict=True):
        np.testing.assert_array_equal(
            c["atom_correspondence"], [[source_start + i, start + i] for i in range(3)]
        )


def test_exported_operations_are_consumable_as_gemmi_assemblies(pair, tmp_path):
    gemmi = pytest.importorskip("gemmi")
    path = tmp_path / "independent.cif"
    msm.convert(pair, to_form=path)
    structure = gemmi.make_structure_from_block(
        gemmi.cif.read_file(str(path)).sole_block()
    )
    assert len(structure.assemblies) == 2
    a, b = structure.assemblies
    assert [g.subchains for g in a.generators] == [["K"], ["Z", "K"], ["Z"]]
    assert sum(len(g.operators) for g in b.generators) == 2
    transform = a.generators[1].operators[0].transform
    np.testing.assert_allclose(list(transform.apply(gemmi.Vec3(1, 2, 3))), [8, -19, 33])


def test_export_selection_projects_complete_operations_and_records_counts(
    pair, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    path = tmp_path / "part.bcif"
    _, view = msm.convert(pair, to_form=path, selection=[3, 4, 5], return_recorda=True)
    reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
    writer = reopened.operations[0]["outputs"]["conversion_path"][0]["cif_writer"]
    assert (writer["n_assemblies"], writer["n_assembly_operations"]) == (2, 3)
    assert "bioassembly" not in writer["omitted_fields"]
    result = msm.convert(path, get_missing_bonds=False, cif_block_index=0)
    assert result.topology.chains.chain_id.tolist() == ["Z"]
    selected = result.structures.bioassembly
    assert selected["7"]["chain_indices"] == [0]
    assert selected["02"]["chain_indices"] == [0]
    assert len(selected["7"]["rotations"]) == 1
    np.testing.assert_allclose(
        puw.get_value(selected["7"]["translations"][0], to_unit="nm"), [4, 5, 6]
    )
    assert pair.structures.bioassembly["7"]["chain_indices"] == [[0], [1, 0], [1]]


@pytest.mark.parametrize(
    "field,value",
    [
        ("chain_indices", [2]),
        ("chain_indices", []),
        ("chain_indices", [0.5]),
        ("translations", np.zeros((3, 3))),
        ("rotations", [np.eye(3)]),
        ("translations", puw.quantity([[0.0, 0.0, np.inf]] * 3, "nm")),
    ],
)
def test_invalid_assembly_fails_before_creating_destination(
    pair, field, value, tmp_path
):
    pair.structures.bioassembly["7"][field] = value
    path = tmp_path / "invalid.cif"
    with pytest.raises(NotCompatibleConversionError):
        msm.convert(pair, to_form=path)
    assert not path.exists()
