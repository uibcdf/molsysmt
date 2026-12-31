"""Absolute configurations on independently named template atoms."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError

make = msm.physchem.get_peptide_chemical_template
centers = [(1, "CA", "R"), (1, "CB", "S"), (2, "CA", "S"), (2, "CB", "R")]


@pytest.mark.parametrize("policy", ["stored_counts", "explicit_caps", "explicit_atoms"])
def test_explicit_configuration_survives_rdkit_and_native_readback(policy, tmp_path):
    pytest.importorskip("rdkit")
    from rdkit.Chem import rdCIPLabeler

    result = make(
        ["ILE", "THR", "GLY"],
        "ACE",
        "NME",
        hydrogen_policy=policy,
        stereocenters=list(reversed(centers)),
    )
    assert result["report"]["n_declared_centers"] == 4
    assert result["report"]["n_unassigned_centers"] == 0
    assert result["template_provenance"]["stereochemistry"] == "declared"
    path = tmp_path / "case.h5msm"
    msm.convert(result["template"], to_form=path)
    m = msm.convert(path)
    labels = msm.get(m, element="atom", atom_stereochemistry=True)
    molecule = msm.convert(m, to_form="rdkit.Mol")
    rdCIPLabeler.AssignCIPLabels(molecule)
    for g, name, label in centers:
        idx = int(msm.select(m, f'group_index=={g} and atom_name=="{name}"')[0])
        assert labels[idx] == label
        assert molecule.GetAtomWithIdx(idx).GetProp("_CIPCode") == label
    assert sum(a.HasProp("_CIPCode") for a in molecule.GetAtoms()) == 4


def test_partial_configuration_and_provenance(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    args = (["ILE", "THR"], "ACE", "NME")
    base = make(*args)
    inventory = make(*args, stereocenters=[])
    assert inventory["report"]["n_unassigned_centers"] == 4
    assert "stereocenters" not in base["report"]
    partial, op = make(*args, stereocenters=[centers[0]], return_recorda=True)
    assert partial["template_provenance"]["stereochemistry"] == "partially_declared"
    assert partial["report"]["n_unassigned_centers"] == 3
    assert op.operations[0]["outputs"]["peptide_template"]["n_declared_centers"] == 1
    assert recorda.inspect_operation(op.journal_path, op.operation_id) == op

    def checksum(entries):
        return make(*args, stereocenters=entries)["template_provenance"]["checksum"]

    assert checksum(centers) == checksum(centers[::-1])
    assert checksum(centers) != checksum([(1, "CA", "S")] + centers[1:])
    assert base["template_provenance"]["checksum"] != checksum([])


@pytest.mark.parametrize(
    "decl",
    [
        [(1, "CA", "R"), (1, "CA", "S")],
        [(True, "CA", "R")],
        [(np.bool_(True), "CA", "R")],
        [(0, "CA", "S")],
        [(2, "CA", "R")],
        [(1, "CB", "S")],
        [(1, "CA", "L")],
        [(1, "CA", "r")],
        [(1, "CA")],
        [(3, "CA", "R")],
    ],
)
def test_conflicts_and_unknown_sites_are_refused(decl):
    with pytest.raises(ArgumentError):
        make(["ALA", "GLY"], "ACE", "NME", stereocenters=decl)


def test_declared_alanine_supports_strict_correspondence_but_opposite_labels_conflict():
    pytest.importorskip("rdkit")

    def ref(label):
        return make(
            ["ALA"],
            "ACE",
            "NME",
            stereocenters=[(1, "CA", label)],
            hydrogen_policy="explicit_atoms",
        )

    a, b = ref("S"), ref("R")
    msm.chemical_states.get_atom_correspondences(a["template"])
    indices = np.arange(a["template"].get_n_atoms())
    with pytest.raises(msm.StructuralInconsistencyError):
        msm.physchem.apply_chemical_template(
            a["template"],
            template=b["template"],
            template_provenance=b["template_provenance"],
            atom_correspondence=np.column_stack((indices, indices)),
        )


def test_partial_declarations_cannot_certify_all_centers():
    pytest.importorskip("rdkit")
    t = make(["THR"], "ACE", "NME", stereocenters=[(1, "CA", "R")])["template"]
    with pytest.raises(
        msm.StructuralInconsistencyError, match="Potential stereochemistry"
    ):
        msm.chemical_states.get_atom_correspondences(t)
