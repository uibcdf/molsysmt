"""Exercise the four source files independently of their parsed provider."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import NotWithThisFormError
from molsysmt.form import _dict_modules
from tests.form.mmcif_PdbxContainers_DataContainer.test_declared_covalent_links import (
    source_with_link,
)
from tests.form.mmcif_PdbxContainers_DataContainer.test_primary_occupancy import (
    _as_file,
    _container,
)
from tests.form.mmcif_PdbxContainers_DataContainer.test_resident_queries import FIELDS
from tests.form.mmcif_PdbxContainers_DataContainer.test_structure_ids import (
    source_with_labels,
)


@pytest.fixture(params=("cif", "cif.gz", "bcif", "bcif.gz"))
def suffix(request):
    return request.param


def test_file_queries_and_presence_match_the_native_inventory(tmp_path, suffix):
    source = source_with_link()
    sites = source.getObj("atom_site")
    sites.setValue("0", "pdbx_formal_charge", 0)
    sites.setValue("0", "occupancy", 0)
    sites.setValue("?", "B_iso_or_equiv", 0)
    path = _as_file(source, tmp_path, suffix)
    original = path.read_bytes()
    reference = msm.convert(source)
    provider = _dict_modules[msm.get_form(path)]
    fields = {name for names in FIELDS.values() for name in names}
    assert {name for name, enabled in provider.attributes.items() if enabled} == fields
    for element, names in FIELDS.items():
        grouped = msm.get(
            path,
            element=element,
            output_type="dictionary",
            **dict.fromkeys(names, True),
        )
        for name in names:
            assert msm.has_attribute(path, name, include_none=True)
            assert msm.has_attribute(path, name) == msm.has_attribute(
                reference, name
            ), name
            expected = msm.get(reference, element=element, **{name: True})
            single = msm.get(path, element=element, **{name: True})
            for result in (single, grouped[name]):
                if puw.is_quantity(expected):
                    np.testing.assert_allclose(
                        puw.get_value(result, to_unit=puw.get_unit(expected)),
                        puw.get_value(expected),
                        err_msg=name,
                    )
                else:
                    np.testing.assert_equal(result, expected, err_msg=name)
    assert path.read_bytes() == original


def test_absence_and_inference_are_source_dependent(tmp_path, suffix):
    source = _container([[0.0, 1.0]], omit_occupancy=True)
    path = _as_file(source, tmp_path, suffix)
    for name in (
        "time",
        "velocities",
        "occupancy",
        "formal_charge",
        "box",
        "alternate_location",
    ):
        assert msm.has_attribute(path, name, include_none=True)
        assert not msm.has_attribute(path, name), name
        assert msm.get(path, **{name: True}) is None
    for infer in (True, False):
        native = msm.convert(source, get_missing_bonds=infer)
        expected = msm.get(native, n_bonds=True, connectivity_completeness=True)
        assert (
            msm.get(
                path,
                n_bonds=True,
                connectivity_completeness=True,
                get_missing_bonds=infer,
            )
            == expected
        )


def test_joint_query_decodes_once_and_reloads_a_replaced_source(
    tmp_path, suffix, monkeypatch
):
    from molsysmt.native.bcif_file_handler import BinaryCifFileHandler
    from molsysmt.native.cif_file_handler import CifFileHandler

    handler = BinaryCifFileHandler if suffix.startswith("b") else CifFileHandler
    read = handler.read_containers
    calls = []

    def counted(self):
        calls.append(self)
        return read(self)

    monkeypatch.setattr(handler, "read_containers", counted)
    source = source_with_labels(["017", "2", "51"])
    for row in (0, 2, 4):
        source.getObj("atom_site").setValue("D", "type_symbol", row)
    path = _as_file(source, tmp_path, suffix)
    assert msm.has_attribute(path, "isotope", include_none=True)
    assert not calls
    result = msm.get(
        path,
        selection=[1, 0, 1],
        structure_indices=[2, 0],
        atom_id=True,
        isotope=True,
        coordinates=True,
        structure_id=True,
        occupancy=True,
        output_type="dictionary",
    )
    assert len(calls) == 1
    assert result["atom_id"] == ["4", "3", "4"]
    assert result["isotope"] == [None, 2, None]
    assert list(result["structure_id"]) == ["51", "2"]
    np.testing.assert_allclose(
        puw.get_value(result["coordinates"], to_unit="angstrom")[:, :, 0],
        [[31, 30, 31], [21, 20, 21]],
    )
    np.testing.assert_allclose(result["occupancy"], [[1, 0.8, 1]] * 2)
    other = tmp_path / "other"
    other.mkdir()
    _as_file(source_with_labels(["123"]), other, suffix).replace(path)
    assert list(msm.get(path, structure_id=True)) == ["123"]
    assert len(calls) == 2


def test_read_only_edits_and_ordered_iteration(tmp_path, suffix):
    source = source_with_labels(["017", "2", "51"])
    path = _as_file(source, tmp_path, suffix)
    original = path.read_bytes()
    with pytest.raises(NotWithThisFormError):
        msm.set(path, selection=[0], atom_name=["X"])
    with pytest.raises(NotWithThisFormError):
        msm.set(path, coordinates=puw.quantity(np.zeros((3, 2, 3)), "nm"))
    assert list(
        msm.Iterator(
            path,
            selection=[1, 0, 1],
            atom_name=True,
            atom_id=True,
            output_type="dictionary",
            chunk=2,
        )
    ) == [
        {"atom_name": ["O1", "C1"], "atom_id": ["4", "3"]},
        {"atom_name": ["O1"], "atom_id": ["4"]},
    ]
    assert list(msm.Iterator(path, selection=[], atom_name=True)) == []
    chunks = list(
        msm.Iterator(
            path,
            selection=[1, 0],
            structure_indices=[2, 0, 1, 0, 2],
            step=2,
            chunk=2,
            coordinates=True,
            structure_id=True,
            occupancy=True,
            output_type="dictionary",
        )
    )
    assert [list(c["structure_id"]) for c in chunks] == [["51", "017"], ["51"]]
    series = np.concatenate(
        [puw.get_value(c["coordinates"], to_unit="angstrom") for c in chunks]
    )
    np.testing.assert_allclose(series[:, :, 0], [[31, 30], [11, 10], [31, 30]])
    np.testing.assert_allclose(chunks[0]["occupancy"], [[1.0, 0.8], [1.0, 0.8]])
    assert list(msm.Iterator(path, coordinates=True, structure_indices=[])) == []
    assert path.read_bytes() == original
