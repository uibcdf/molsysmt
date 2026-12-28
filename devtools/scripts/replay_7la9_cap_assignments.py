"""Check mapped terminal assignments against BindingMT's pinned 7LA9 control."""

import argparse
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

import molsysmt as msm


def _xyz(system):
    return msm.pyunitwizard.get_value(msm.get(system, coordinates=True), to_unit="nm")


def replay(path):
    import recorda

    if not __debug__:
        raise RuntimeError("This replay needs Python assertions enabled.")
    digest = "dc5334c054bfb8cb809c95231c829e12e37f319a17b0fa6cdb7f438046e6ff34"
    assert sha256(path.read_bytes()).hexdigest() == digest
    source = msm.h5msm.read(str(path))
    original = source.copy()
    prepared = source
    checks = []
    links = []
    # The opposite free end only closes the reference. It stays outside both maps.
    for cap, residue, label, anchor, ends, group in [
        ("ACE", "THR", "60", "N", ("ACE", "carboxylate"), 0),
        ("NME", "LEU", "164", "C", ("ammonium", "NME"), 1),
    ]:
        result, view = msm.physchem.get_peptide_chemical_template(
            [residue], *ends, hydrogen_policy="explicit_caps", return_recorda=True
        )
        template = result["template"]
        provenance = result["template_provenance"]
        receipt = recorda.inspect_operation(view.journal_path, view.operation_id)
        facts = receipt.operations[0]["outputs"]["peptide_template"]
        assert facts["graph_definition_sha256"] == provenance["checksum"]
        for chain in ("C", "E"):
            selected = msm.select(
                prepared, f'chain_id=="{chain}" and group_name=="{cap}"'
            )
            pairs = msm.topology.get_atom_name_correspondence(
                template,
                selection=f"group_index=={group}",
                reference_molecular_system=prepared,
                reference_selection=selected,
            )
            context = msm.topology.get_atom_name_correspondence(
                template,
                selection=f'group_index=={1 - group} and atom_name=="{anchor}"',
                reference_molecular_system=prepared,
                reference_selection=(
                    f'chain_id=="{chain}" and group_name=="{residue}" '
                    f'and group_id=="{label}" and atom_name=="{anchor}"'
                ),
            )
            assert pairs.shape == (6, 2) and context.shape == (1, 2)
            mapped = dict(np.vstack([pairs, context]).tolist())
            links.append([mapped[i] for i in result["report"]["cap_bond_pairs"][0]])
            options = dict(
                template=template,
                template_provenance=provenance,
                selection=selected,
                atom_correspondence=pairs,
                context_atom_correspondence=context,
            )
            audit = msm.physchem.assess_chemical_template(prepared, **options)
            assert (
                audit["status"] == "compatible" and len(audit["assigned_fields"]) == 54
            )
            applied = msm.physchem.apply_chemical_template(prepared, **options)
            assert applied["report"]["added_bonds"] == []
            prepared = applied["molecular_system"]
            checks.append(options)

    assert links == [[0, 6], [901, 907], [889, 895], [1790, 1796]]
    with TemporaryDirectory() as tmp:
        target = Path(tmp) / "prepared.h5msm"
        msm.convert(prepared, to_form=target)
        restored = msm.h5msm.read(str(target))
    indices = np.concatenate([opt["selection"] for opt in checks])
    assert len(np.unique(indices)) == 24 and _xyz(original).shape == (1, 1955, 3)
    before = original.chemical_states._states[0]
    for system in (prepared, restored):
        np.testing.assert_array_equal(_xyz(system), _xyz(original))
        state = system.chemical_states._states[0]
        assert (
            state.connectivity_completeness
            == before.connectivity_completeness
            == "partial"
        )
        for old, new, changed in [
            (before.atom_attributes, state.atom_attributes, indices),
            (
                before.bonds,
                state.bonds,
                np.flatnonzero(
                    before.bonds.atom1_index.isin(indices)
                    | before.bonds.atom2_index.isin(indices)
                ),
            ),
        ]:
            assert len(changed) == 24 and len(old) == len(new)
            pd.testing.assert_frame_equal(
                old.drop(index=changed),
                new.drop(index=changed)[old.columns],
                check_dtype=False,
            )
            assert (
                new.drop(index=changed)[new.columns.difference(old.columns)]
                .isna()
                .all()
                .all()
            )
        for i, j in links:
            row = state.bonds[
                (state.bonds.atom1_index == i) & (state.bonds.atom2_index == j)
            ]
            assert row.bond_order.item() == 1 and row.is_conjugated.item()
        records = system.chemical_states.get_preparation_history()
        assert len(records) == 8
        for opt, record in zip(checks, records[-4:], strict=True):
            for key in ("atom_correspondence", "context_atom_correspondence"):
                np.testing.assert_array_equal(record["report"][key], opt[key])
            checked = msm.physchem.assess_chemical_template(system, **opt)
            assert (
                checked["status"] == "compatible" and checked["assigned_fields"] == []
            )
            fields = msm.physchem.get_chemical_readiness(
                system, selection=opt["selection"]
            )["fields"]
            for key in (
                "formal_charge",
                "n_explicit_hydrogens",
                "n_implicit_hydrogens",
                "atom_is_aromatic",
                "bond_is_aromatic",
                "bond_order",
            ):
                assert fields[key]["status"] == "present"

    pd.testing.assert_frame_equal(source.chemical_states.get_bonds(), before.bonds)
    pd.testing.assert_frame_equal(
        source.chemical_states._states[0].atom_attributes, before.atom_attributes
    )
    np.testing.assert_array_equal(_xyz(source), _xyz(original))
    assert sha256(path.read_bytes()).hexdigest() == digest
    return links


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="BindingMT tp-phi-60.h5msm control")
    print(
        "Verified four cap transfers and H5MSM readback.",
        replay(parser.parse_args().path),
    )
