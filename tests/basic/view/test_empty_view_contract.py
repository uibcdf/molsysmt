"""Exercise empty workspaces and preflight without rendering a browser canvas."""

from importlib.util import find_spec

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError


def test_nglview_routes_are_retired(alanine_molsys):
    legacy_form = "nglview.NGLWidget"
    routes = msm.supported.conversions(output_type="dataframe")
    assert legacy_form not in routes.index
    assert legacy_form not in routes.columns
    assert find_spec("molsysmt.third_party.nglview") is None

    with pytest.raises(ArgumentError, match="viewer"):
        msm.view(viewer="NGLView")
    with pytest.raises(ArgumentError, match="to_form"):
        msm.convert(alanine_molsys, to_form=legacy_form)


@pytest.mark.parametrize("explicit", [False, True])
@pytest.mark.parametrize("trusted", [False, True])
def test_default_or_explicit_none_creates_empty_workspace(
    explicit, trusted, monkeypatch
):
    pytest.importorskip("molsysviewer")
    monkeypatch.delenv("MSM_VIEWS_FROM_HTML_FILES", raising=False)
    kwargs = dict(skip_digestion=trusted)
    if explicit:
        kwargs["molecular_system"] = None
    result = msm.view(**kwargs)
    try:
        assert msm.get_form(result) == "molsysviewer.MolSysView"
        assert result.molsys is None
    finally:
        result.close()


@pytest.mark.parametrize(
    "selection,structures",
    [(None, None), ([], []), (np.array([], dtype=np.int64), "all"), ("all", [])],
)
def test_empty_source_accepts_all_none_and_flat_empty_axes(
    selection, structures, monkeypatch
):
    from molsysmt.basic.viewer import _dict_view

    seen = []
    monkeypatch.setitem(
        _dict_view, "MolSysViewer", lambda **kwargs: seen.append(kwargs) or kwargs
    )
    result = msm.view(selection=selection, structure_indices=structures)
    assert result["molecular_system"] is None
    assert len(seen) == 1
    assert result["skip_digestion"] is True


def test_absent_selected_backend_uses_native_dependency_diagnostic(monkeypatch):
    from depdigest.core import checker

    from molsysmt._private.smonitor import LibraryNotFoundError

    original_find_spec = checker.find_spec

    def missing(name, *args, **kwargs):
        return (
            None
            if name == "molsysviewer"
            else original_find_spec(name, *args, **kwargs)
        )

    try:
        monkeypatch.setattr(checker, "find_spec", missing)
        checker.is_installed.cache_clear()
        with pytest.raises(LibraryNotFoundError, match="molsysviewer"):
            msm.view()
    finally:
        monkeypatch.setattr(checker, "find_spec", original_find_spec)
        checker.is_installed.cache_clear()


def test_real_empty_axes_create_empty_workspace(monkeypatch):
    pytest.importorskip("molsysviewer")
    monkeypatch.delenv("MSM_VIEWS_FROM_HTML_FILES", raising=False)
    result = msm.view(selection=[], structure_indices=[])
    try:
        assert result.molsys is None
    finally:
        result.close()


@pytest.mark.parametrize(
    "argument,value",
    [
        ("selection", "atom_type == 'C'"),
        ("selection", 0),
        ("selection", [0]),
        ("selection", [-1]),
        ("selection", True),
        ("selection", [[]]),
        ("structure_indices", [0]),
        ("structure_indices", -1),
        ("structure_indices", False),
        ("structure_indices", [[]]),
        ("viewer", "unknown"),
        ("viewer", 17),
        ("syntax", "unknown"),
        ("skip_digestion", 1),
    ],
)
def test_invalid_empty_request_never_creates_backend(argument, value, monkeypatch):
    from molsysmt.basic.viewer import _dict_view

    def forbidden(**kwargs):
        raise AssertionError("Invalid empty request reached backend construction")

    monkeypatch.setitem(_dict_view, "MolSysViewer", forbidden)
    with pytest.raises(ArgumentError):
        msm.view(**{argument: value})


@pytest.mark.parametrize(
    "caller",
    [
        None,
        "molsysmt.basic.get.get",
        "molsysmt.structure.get_distances.get_distances",
        "other.module.view",
        "molsysmt.basic.view_other.view",
    ],
)
def test_none_exception_is_scoped_to_exact_public_view(caller):
    from molsysmt._private.argdigest.argument.molecular_system import (
        digest_molecular_system,
    )

    with pytest.raises(ArgumentError):
        digest_molecular_system(None, caller=caller)
    assert digest_molecular_system(None, caller="molsysmt.basic.view.view") is None


def test_explicit_viewer_none_reads_configuration_but_omission_keeps_default(
    monkeypatch,
):
    from molsysmt.basic.viewer import _dict_view

    monkeypatch.setattr(msm.configure, "default_viewer", "unknown")
    monkeypatch.setitem(_dict_view, "MolSysViewer", lambda **kwargs: "MolSysViewer")
    with pytest.raises(ArgumentError):
        msm.view(viewer=None)
    assert msm.view() == "MolSysViewer"


@pytest.mark.parametrize("argument", ["selection", "structure_indices"])
def test_loaded_empty_axis_is_forwarded_as_a_loaded_request(
    alanine_molsys, argument, monkeypatch
):
    from molsysmt.basic.viewer import _dict_view

    monkeypatch.setitem(_dict_view, "MolSysViewer", lambda **kwargs: kwargs)
    output = msm.view(alanine_molsys, **{argument: []})
    assert output["molecular_system"] is alanine_molsys
    assert output[argument] == []


@pytest.mark.parametrize(
    "selection,structures",
    [([99999], "all"), ("atom_type === 'C'", "all"), ("all", [99999])],
)
def test_loaded_input_still_validates_before_backend(
    alanine_molsys, monkeypatch, selection, structures
):
    from molsysmt.basic.viewer import _dict_view

    def forbidden(**kwargs):
        raise AssertionError("Invalid loaded selection reached backend construction")

    monkeypatch.setitem(_dict_view, "MolSysViewer", forbidden)
    with pytest.raises(ArgumentError):
        msm.view(alanine_molsys, selection=selection, structure_indices=structures)
