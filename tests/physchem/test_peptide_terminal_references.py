"""Check capped peptide graphs independently of cap placement and pose selection."""

import numpy as np
import pandas as pd
import pytest

import molsysmt as msm

make = msm.physchem.get_peptide_chemical_template


def test_free_termini_retain_version_one_graph_and_charge_declarations():
    original = make(["GLY", "GLY"], "ammonium", "carboxylate")
    assert original["report"]["rule_version"] == 1
    assert original["template_provenance"]["checksum"] == (
        "71c81d8257a9aa9111c2891c6a5eead31daf5a51596a866f721a88edfc7aa2a7"
    )
    for n, c, expected_h in [
        ("amine", "carboxylic_acid", 9),
        ("ammonium", "carboxylate", 9),
    ]:
        explicit = make(["PRO"], n, c, hydrogen_policy="explicit_atoms")
        report = explicit["report"]
        assert (
            report["n_indexed_hydrogens"] == expected_h
            and report["n_stored_hydrogens"] == 0
        )
        assert report["cap_bond_pairs"].shape == (0, 2)
        names = explicit["template"].topology.atoms.atom_name
        assert names.is_unique and ("HXT" in names.values) == (c == "carboxylic_acid")
        assert ("H3" in names.values) == (n == "ammonium")


def test_no_boolean_disulfide_partner_after_ace():
    with pytest.raises(msm.ArgumentError):
        make(["CYX", "CYX"], "ACE", "NME", disulfide_group_pairs=[[True, 2]])


@pytest.mark.parametrize(
    "n,c,charge,n_h,expected",
    [
        ("ACE", "NME", 0, 12, "CC(=O)NC(C)C(=O)NC"),
        ("ACE", "NHE", 0, 10, "CC(=O)NC(C)C(=O)N"),
        ("ACE", "carboxylate", -1, 8, "CC(=O)NC(C)C(=O)[O-]"),
        ("ACE", "carboxylic_acid", 0, 9, "CC(=O)NC(C)C(=O)O"),
        ("ammonium", "NME", 1, 11, "[NH3+]C(C)C(=O)NC"),
        ("amine", "NHE", 0, 8, "NC(C)C(=O)N"),
    ],
)
def test_alanine_reference_matches_independent_graph(n, c, charge, n_h, expected):
    pytest.importorskip("rdkit")
    from rdkit import Chem

    signatures = set()
    for policy in ("stored_counts", "explicit_caps", "explicit_atoms"):
        bundle = make(["ALA"], n, c, hydrogen_policy=policy)
        system, report = bundle["template"], bundle["report"]
        signatures.add(bundle["template_provenance"]["checksum"])
        assert report["hydrogen_policy"] == policy
        assert report["peptide_bond_pairs"].shape == (0, 2)
        assert report["n_stored_hydrogens"] + report["n_indexed_hydrogens"] == n_h
        assert report["n_groups"] == 1 + (n == "ACE") + (c in {"NME", "NHE"})
        assert report["cap_bond_pairs"].shape == (report["n_groups"] - 1, 2)
        assert system.structures is None
        assert ("OXT" in system.topology.atoms.atom_name.values) == (
            c.startswith("carboxyl")
        )
        native = msm.convert(system, to_form="rdkit.Mol")
        Chem.SanitizeMol(native)
        assert Chem.GetFormalCharge(native) == charge
        assert Chem.MolToSmiles(Chem.RemoveHs(native)) == Chem.CanonSmiles(expected)
        assert all(
            a.GetNumImplicitHs() == a.GetNumRadicalElectrons() == 0
            for a in native.GetAtoms()
        )
        assert (
            len([a for a in native.GetAtoms() if a.GetSymbol() == "H"])
            == report["n_indexed_hydrogens"]
        )
        for i, j in report["cap_bond_pairs"]:
            assert [system.topology.atoms.at[k, "atom_type"] for k in (i, j)] == [
                "C",
                "N",
            ]
            link = native.GetBondBetweenAtoms(int(i), int(j))
            assert link.GetBondTypeAsDouble() == 1 and link.GetIsConjugated()
        for row in system.chemical_states.get_bonds().itertuples():
            assert (
                row.is_conjugated
                == native.GetBondBetweenAtoms(
                    int(row.atom1_index), int(row.atom2_index)
                ).GetIsConjugated()
            )
    assert len(signatures) == 3


@pytest.mark.parametrize(
    "policy,n_atoms,n_indexed",
    [
        ("stored_counts", 10, 0),
        ("explicit_caps", 17, 7),
        ("explicit_atoms", 22, 12),
    ],
)
def test_cap_source_axes_and_history_survive_h5msm(
    tmp_path, policy, n_atoms, n_indexed
):
    result = make(["ALA"], "ACE", "NME", hydrogen_policy=policy)
    template = result["template"]
    assert template.get_n_atoms() == n_atoms
    assert result["report"]["n_indexed_hydrogens"] == n_indexed
    assert result["report"]["n_stored_hydrogens"] == 12 - n_indexed
    assert template.topology.groups.group_type.tolist() == [
        "terminal capping",
        "amino acid",
        "terminal capping",
    ]
    assert msm.get(template, element="group", group_name=True) == ["ACE", "ALA", "NME"]
    assert msm.get(template, element="group", group_id=True) == ["0", "1", "2"]
    assert result["report"]["residue_group_indices"].tolist() == [1]
    provenance = result["template_provenance"]
    assert provenance["stereochemistry"] == "unspecified"
    assert provenance["peptide_hydrogen_policy"] == policy
    assert provenance["hydrogen_policy"] == (
        "explicit_atoms" if policy == "explicit_atoms" else "stored_counts"
    )
    first, last = provenance["terminal_caps"]
    assert first["source_atom_names"] == ["C", "O", "CH3", "H1", "H2", "H3"]
    assert first["atom_names"] == ["C", "O", "CH3", "HH31", "HH32", "HH33"]
    assert last["source_atom_names"] == ["CH3", "HH31", "HH32", "HH33", "N", "H"]
    assert last["atom_names"] == ["C", "H1", "H2", "H3", "N", "H"]
    for cap in (first, last):
        names = template.topology.atoms.atom_name
        for index, name in zip(
            cap["source_to_template_atom_indices"], cap["atom_names"], strict=True
        ):
            if index is None:
                assert name.startswith("H") and policy == "stored_counts"
            else:
                assert names[index] == name
                assert template.topology.atoms.group_index[index] == cap["group_index"]
    first["atom_names"].clear()
    result["report"]["cap_bond_pairs"][:] = -1
    path = tmp_path / "reference.h5msm"
    msm.convert(template, to_form=path)
    restored = msm.convert(path, to_form="molsysmt.MolSys")
    hist = restored.chemical_states.get_preparation_history()[0]["report"]
    assert hist["template_provenance"]["terminal_caps"][0]["atom_names"][0] == "C"
    assert hist["cap_bond_pairs"].min() >= 0
    assert (
        hist["template_provenance"]
        == make(["ALA"], "ACE", "NME", hydrogen_policy=policy)["template_provenance"]
    )
    pd.testing.assert_frame_equal(
        restored.chemical_states.get_bonds(), template.chemical_states.get_bonds()
    )


@pytest.mark.parametrize("policy", ["stored_counts", "explicit_caps", "explicit_atoms"])
def test_ace_proline_and_shifted_disulfides(policy):
    names = ["PRO", "CYX", "GLY", "CYX"]
    bundle = make(
        names, "ACE", "NME", disulfide_group_pairs=[[4, 2]], hydrogen_policy=policy
    )
    report = bundle["report"]
    assert report["residue_group_indices"].tolist() == [1, 2, 3, 4]
    assert report["peptide_bond_pairs"].shape == (3, 2)
    axes = bundle["template"].topology.atoms
    sulfur = axes.iloc[report["disulfide_bond_pairs"][0]]
    assert sulfur.atom_type.tolist() == ["S", "S"] and sulfur.group_index.tolist() == [
        2,
        4,
    ]
    nitrogen = report["cap_bond_pairs"][0, 1]
    state = bundle["template"].chemical_states._states[0]
    assert state.atom_attributes.loc[nitrogen, "n_explicit_hydrogens"] == 0
    neighbors = [
        j if i == nitrogen else i
        for i, j in msm.get(bundle["template"], bonded_atom_pairs=True)
        if nitrogen in (i, j)
    ]
    assert axes.atom_type.iloc[neighbors].tolist() == ["C"] * 3
    with pytest.raises(msm.ArgumentError):
        make(
            names, "ACE", "NME", disulfide_group_pairs=[[1, 3]], hydrogen_policy=policy
        )


@pytest.mark.parametrize(
    "n,c,policy",
    [
        ("NME", "carboxylate", "stored_counts"),
        ("ACE", "ACE", "stored_counts"),
        ("ace", "NME", "stored_counts"),
        ("ACE", "NH2", "stored_counts"),
        ("ammonium", "carboxylate", "explicit_caps"),
        ("ACE", "NME", "automatic"),
    ],
)
@pytest.mark.parametrize("skip", [False, True])
def test_unsupported_role_or_policy_cannot_substitute_another_graph(n, c, policy, skip):
    with pytest.raises(msm.ArgumentError):
        make(["ALA"], n, c, hydrogen_policy=policy, skip_digestion=skip)


def test_declared_caps_on_native_placement_preserve_coordinates_and_scope(tmp_path):
    peptide = msm.build.build_peptide("AG")
    peptide = msm.extract(peptide, selection='atom_type!="H" and atom_name!="OXT"')
    peptide.molecular_mechanics = None
    placed = msm.build.add_missing_terminal_cappings(
        peptide,
        N_terminal="ACE",
        C_terminal="NME",
        engine="MolSysMT",
        return_report=True,
    )
    source = placed["molecular_system"]
    before = source.copy()
    bundle = make(["ALA", "GLY"], "ACE", "NME", hydrogen_policy="explicit_caps")
    template = bundle["template"]
    mapping = np.vstack(
        [
            msm.topology.get_atom_name_correspondence(
                template,
                selection=i,
                reference_molecular_system=source,
                reference_selection=j,
            )
            for i, j in zip(
                msm.get(template, element="group", atom_index=True),
                msm.get(source, element="group", atom_index=True),
                strict=True,
            )
        ]
    )
    assert len(mapping) == 21 and not np.array_equal(mapping[:, 0], mapping[:, 1])
    options = dict(
        template=template,
        template_provenance=bundle["template_provenance"],
        atom_correspondence=mapping,
    )
    check = msm.physchem.assess_chemical_template(source, **options)
    assert check["status"] == "compatible"
    complete = msm.physchem.apply_chemical_template(source, **options)[
        "molecular_system"
    ]
    assert complete.chemical_states._states[0].connectivity_completeness == "complete"
    assert (
        complete.chemical_states._states[0].atom_attributes.n_explicit_hydrogens.sum()
        == 8
    )

    selected = msm.select(source, 'group_name=="ACE" or group_name=="NME"')
    is_cap = np.isin(mapping[:, 1], selected)
    context = mapping[
        ~is_cap & np.isin(mapping[:, 0], bundle["report"]["cap_bond_pairs"])
    ]
    assert len(selected) == 12 and len(context) == 2
    options.update(
        selection=selected,
        atom_correspondence=mapping[is_cap],
        context_atom_correspondence=context,
    )
    result = msm.physchem.apply_chemical_template(source, **options)
    assert result["report"]["coverage"]["scope"] == "selected_with_context"
    assert len(result["report"]["coverage"]["external_source_bond_indices"]) == 2
    assert result["report"]["added_bonds"] == []
    path = tmp_path / "caps.h5msm"
    msm.convert(result["molecular_system"], to_form=path)
    output = msm.h5msm.read(str(path))
    state = output.chemical_states._states[0]
    assert state.connectivity_completeness == "partial"
    assert state.atom_attributes.iloc[selected].formal_charge.tolist() == [0] * 12
    assert (
        state.atom_attributes.iloc[selected].n_explicit_hydrogens.tolist() == [0] * 12
    )
    assert state.atom_attributes.drop(index=selected).isna().all().all()
    links = state.bonds.loc[
        result["report"]["coverage"]["external_source_bond_indices"]
    ]
    assert links.bond_order.tolist() == [1, 1] and links.is_conjugated.tolist() == [
        True,
        True,
    ]
    hist = output.chemical_states.get_preparation_history()[-1]["report"]
    np.testing.assert_array_equal(hist["context_atom_correspondence"], context)
    np.testing.assert_array_equal(hist["atom_correspondence"], mapping[is_cap])
    for system in (complete, output, source):
        np.testing.assert_array_equal(
            msm.pyunitwizard.get_value(system.structures.coordinates),
            msm.pyunitwizard.get_value(before.structures.coordinates),
        )
    pd.testing.assert_frame_equal(
        source.chemical_states.get_bonds(), before.chemical_states.get_bonds()
    )
    pd.testing.assert_frame_equal(
        source.chemical_states._states[0].atom_attributes,
        before.chemical_states._states[0].atom_attributes,
    )
    for invalid in (context[:1], context[::-1]):
        wrong = dict(options, context_atom_correspondence=invalid.copy())
        if len(invalid) == 2:
            wrong["context_atom_correspondence"][:, 1] = context[:, 1]
        assert (
            msm.physchem.assess_chemical_template(source, **wrong)["status"]
            != "compatible"
        )
        with pytest.raises(msm.StructuralInconsistencyError):
            msm.physchem.apply_chemical_template(source, **wrong)
    altered = output.copy()
    altered.chemical_states._states[0].bonds.loc[links.index[0], "bond_order"] = 2
    with pytest.raises(msm.StructuralInconsistencyError):
        msm.physchem.apply_chemical_template(altered, **options)


def test_recorda_reopens_declaration_without_copying_the_sequence(
    tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    result, view = make(
        ["THR", "LEU"],
        "ACE",
        "NME",
        hydrogen_policy="explicit_caps",
        return_recorda=True,
    )
    data = recorda.inspect_operation(view.journal_path, view.operation_id).operations[
        0
    ]["outputs"]["peptide_template"]
    report = result["report"]
    assert data["graph_definition_sha256"] == result["template_provenance"]["checksum"]
    assert data["cap_bond_pairs"] == report["cap_bond_pairs"].tolist()
    assert (data["n_terminal_state"], data["c_terminal_state"]) == ("ACE", "NME")
    assert (
        data["hydrogen_policy"] == "explicit_caps" and data["n_indexed_hydrogens"] == 7
    )
    assert "stereochemistry" in data["unassessed_checks"]
    assert "residue_names" not in data


@pytest.mark.parametrize("n_residues, n_atoms", [(1, 22), (2, 32)])
def test_all_indexed_alanine_caps_keep_the_declared_stereo_limit(n_residues, n_atoms):
    pytest.importorskip("rdkit")
    source = (
        msm.convert(msm.systems["alanine dipeptide"]["alanine_dipeptide.h5msm"])
        if n_residues == 1
        else msm.build.build_peptide("AceAlaAlaNme")
    )
    bundle = make(["ALA"] * n_residues, "ACE", "NME", hydrogen_policy="explicit_atoms")
    template = bundle["template"]
    groups = msm.get(source, element="group", atom_index=True)
    # These two ACE inventories use upstream H1/H2/H3, not the native placer labels.
    cap = bundle["template_provenance"]["terminal_caps"][0]
    labels = msm.get(source, element="atom", selection=groups[0], atom_name=True)
    observed = dict(zip(labels, groups[0], strict=True))
    pairs = [
        np.column_stack(
            (
                cap["source_to_template_atom_indices"],
                [observed[name] for name in cap["source_atom_names"]],
            )
        )
    ]
    for i, atoms in enumerate(groups[1:], start=1):
        pairs.append(
            msm.topology.get_atom_name_correspondence(
                template,
                selection=f"group_index=={i}",
                reference_molecular_system=source,
                reference_selection=atoms,
            )
        )
    output = msm.physchem.apply_chemical_template(
        source,
        template=template,
        atom_correspondence=np.vstack(pairs),
        template_provenance=bundle["template_provenance"],
    )["molecular_system"]
    assert output.get_n_atoms() == n_atoms
    assert output.chemical_states._states[0].connectivity_completeness == "complete"
    assert output.chemical_states.get_bonds().bond_order.value_counts().to_dict() == {
        1: n_atoms - n_residues - 2,
        2: n_residues + 1,
    }
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(output.structures.coordinates),
        msm.pyunitwizard.get_value(source.structures.coordinates),
    )
    with pytest.raises(msm.StructuralInconsistencyError, match="stereochemistry"):
        msm.chemical_states.get_atom_correspondences(output)
