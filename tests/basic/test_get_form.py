"""
Unit and regression test for the get_form module of the molsysmt package.
"""

# Import package, test suite, and other packages as needed
import builtins
from pathlib import Path

import depdigest
import numpy as np
import pytest

import molsysmt as msm
from molsysmt import systems

## Files


def test_file_pdb():
    molsys = systems["chicken villin HP35"]["1vii.pdb"]
    output = msm.get_form(molsys)
    assert output == "file:pdb"


def test_file_bcif():
    molsys = systems["chicken villin HP35"]["1vii.bcif"]
    output = msm.get_form(molsys)
    assert output == "file:bcif"


def test_file_bcif_gz():
    molsys = systems["chicken villin HP35"]["1vii.bcif.gz"]
    output = msm.get_form(molsys)
    assert output == "file:bcif.gz"


def test_file_inpcrd_prmtop():
    molsys1 = systems["pentalanine"]["pentalanine.inpcrd"]
    molsys2 = systems["pentalanine"]["pentalanine.prmtop"]
    output = msm.get_form([molsys1, molsys2])
    assert output == ["file:inpcrd", "file:prmtop"]


def test_file_xyznpy():
    molsys = systems["particles 4"]["traj_particles_4.xyznpy"]
    output = msm.get_form(molsys)
    assert output == "file:xyznpy"


def test_file_h5msm():
    molsys = systems["chicken villin HP35"]["chicken_villin_HP35.h5msm"]
    output = msm.get_form(molsys)
    assert output == "file:h5msm"


@pytest.mark.parametrize(
    ("system_name", "filename", "form"),
    [
        ("benzamidine", "benzamidine.pdb", "file:pdb"),
        ("alanine dipeptide", "alanine_dipeptide.h5msm", "file:h5msm"),
        ("chicken villin HP35", "1vii.bcif.gz", "file:bcif.gz"),
    ],
)
def test_bundled_path_is_detected_and_converted_on_native_platform(
    system_name, filename, form
):
    file_path = systems[system_name][filename]
    assert isinstance(file_path, Path)
    assert msm.get_form(file_path) == form
    molsys = msm.convert(file_path, to_form="molsysmt.MolSys")
    assert msm.get(molsys, n_atoms=True) > 0


## Strings


def test_string_pdb_id():
    molsys = "pdb_id:1VII"
    output = msm.get_form(molsys)
    assert output == "string:pdb_id"


def test_string_pdb_id_automatic_detection():
    molsys = "1VII"
    output = msm.get_form(molsys)
    assert output == "string:pdb_id"


def test_string_amino_acids_3():
    molsys = "amino_acids_3:ACEALAGLYVALNME"
    output = msm.get_form(molsys)
    assert output == "string:amino_acids_3"


def test_string_amino_acids_3_automatic_detection():
    molsys = "ACEALAGLYVALNME"
    output = msm.get_form(molsys)
    assert output == "string:amino_acids_3"


def test_string_amino_acids_1():
    molsys = "amino_acids_1:ALYDERRRT"
    output = msm.get_form(molsys)
    assert output == "string:amino_acids_1"


def test_string_amino_acids_1_automatic_detection():
    molsys = "ALYDERRRT"
    output = msm.get_form(molsys)
    assert output == "string:amino_acids_1"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("ALYDERRRT", "string:amino_acids_1"),
        (
            "ATOM      1  N   MET A   1      11.104  13.207   8.551  1.00 20.00           N\n"
            "END\n",
            "string:pdb_text",
        ),
    ],
)
def test_string_detection_without_biopython(monkeypatch, value, expected):
    original_import = builtins.__import__
    original_is_installed = depdigest.is_installed

    def import_without_biopython(name, *args, **kwargs):
        if name == "Bio" or name.startswith("Bio."):
            raise ModuleNotFoundError("No module named 'Bio'")
        return original_import(name, *args, **kwargs)

    def is_installed_without_biopython(library):
        if library == "Bio":
            return False
        return original_is_installed(library)

    monkeypatch.setattr(builtins, "__import__", import_without_biopython)
    monkeypatch.setattr(depdigest, "is_installed", is_installed_without_biopython)

    assert msm.get_form(value) == expected


def test_string_pdb_text():
    molsys = systems["benzamidine"]["benzamidine.pdb"]
    molsys = msm.convert(molsys, "string:pdb_text")
    molsys = "pdb_text:" + molsys
    output = msm.get_form(molsys)
    assert output == "string:pdb_text"


def test_string_pdb_text_2():
    fff = open(systems["T4 lysozyme L99A"]["181l.pdb"], "r")
    molsys = fff.read()
    fff.close()
    output = msm.get_form(molsys)
    assert output == "string:pdb_text"


def test_string_pdb_automatic_detection():
    molsys = systems["benzamidine"]["benzamidine.pdb"]
    molsys = msm.convert(molsys, "string:pdb_text")
    output = msm.get_form(molsys)
    assert output == "string:pdb_text"


## Classes


def test_class_XYZ():
    molsys = np.zeros(shape=[10, 4, 3]) * msm.pyunitwizard.unit("nanometers")
    output = msm.get_form(molsys)
    assert output == "XYZ"


def test_molsysmt_MolSys():
    molsys = systems["chicken villin HP35"]["chicken_villin_HP35.h5msm"]
    molsys = msm.convert(molsys, to_form="molsysmt.MolSys")
    output = msm.get_form(molsys)
    assert output == "molsysmt.MolSys"


def test_native_molsys_skips_detectors_for_unavailable_soft_dependencies(monkeypatch):
    from molsysmt.form import _dict_modules

    molsys = systems["chicken villin HP35"]["chicken_villin_HP35.h5msm"]
    molsys = msm.convert(molsys, to_form="molsysmt.MolSys")
    openmm_form = _dict_modules["openmm.GromacsTopFile"]
    original_is_installed = depdigest.is_installed

    monkeypatch.setattr(
        depdigest,
        "is_installed",
        lambda library: (
            False if library == "openmm" else original_is_installed(library)
        ),
    )
    monkeypatch.setattr(
        openmm_form,
        "is_form",
        lambda item: pytest.fail(
            "An unavailable soft-dependency detector was executed."
        ),
    )

    assert "openmm.GromacsTopFile" in _dict_modules
    assert msm.get_form(molsys) == "molsysmt.MolSys"
    assert msm.get(molsys, n_atoms=True) > 0


def test_molsysviewer_View():
    from molsysviewer import View

    molsys = systems["chicken villin HP35"]["chicken_villin_HP35.h5msm"]
    molsys = msm.convert(molsys, to_form="molsysmt.MolSys")
    with msm.view(molsys) as view:
        assert type(view) is View
        assert msm.get_form(view) == "molsysviewer.View"


def test_view_detection_defers_getters_until_a_molecular_query():
    import subprocess
    import sys

    pytest.importorskip("molsysviewer")
    code = """
import sys
import molsysmt as msm
from molsysviewer import View
from molsysviewer.tools.embed import IframeMarkup
with View() as view:
    assert msm.get_form(view) == "molsysviewer.View"
    assert msm.get_form(IframeMarkup("<iframe></iframe>")) == "molsysviewer.View"
    adapter = sys.modules["molsysmt.form.molsysviewer_View"]
    assert not any(k.startswith("get_") and "_from_" in k for k in vars(adapter))
    assert msm.get(view, n_atoms=True) is None
    view.load(msm.systems["T4 lysozyme L99A"]["181l.bcif.gz"], selection="group_name == 'BNZ'")
    assert msm.get(view, n_atoms=True) == 6
    assert msm.get(view, element="atom", atom_name=True) == msm.get(
        view.molsys, element="atom", atom_name=True
    )
    assert adapter.get_atom_name_from_atom is adapter.get_atom_name_from_atom
    assert adapter.get_coordinates_from_atom(view).shape == (1, 6, 3)
    assert adapter.get_partial_charge_from_atom(view) is None
    assert msm.convert(view, to_form="molsysmt.MolSys").topology.n_atoms == 6
"""
    subprocess.run([sys.executable, "-B", "-c", code], check=True, timeout=60)


def test_molsysviewer_form_distinguishes_a_view_from_its_collection():
    from molsysviewer import Viewer
    from molsysviewer.tools.embed import IframeMarkup
    from molsysviewer.viewer import View

    from molsysmt._private.smonitor import NotSupportedFormError
    from molsysmt.form.molsysviewer_View import is_form

    iframe = IframeMarkup("<iframe></iframe>")
    assert is_form(iframe)
    assert msm.get_form(iframe) == "molsysviewer.View"
    with View() as view, Viewer(view) as collection:
        assert is_form(view)
        assert msm.get_form(view) == "molsysviewer.View"
        assert not is_form(collection)
        with pytest.raises(NotSupportedFormError):
            msm.get_form(collection)
