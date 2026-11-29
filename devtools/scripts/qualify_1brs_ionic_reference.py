"""Qualify a mapped 1BRS open interface with a native ionic observation."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

import molsysmt as msm
from molsysmt import pyunitwizard as puw

SOURCE_SHA256 = "aed172bd303f4de89f9458494985064d9ff878279726b2b01b46bb24a4791e82"
ANALYSIS = "1BRS_ARG83_ASP39_ionic_interface"
EDGE_COLUMNS = ["atom1_index", "atom2_index"]


def file_digest(path):
    return sha256(path.read_bytes()).hexdigest()


def coordinates(system):
    return puw.get_value(system.structures.coordinates, to_unit="nm")[0]


def assignment(system, chain, group_id, expected_name, terminal_nitrogen_map):
    atoms = system.topology.atoms
    groups = system.topology.groups
    (chain_index,) = system.topology.chains.index[
        system.topology.chains.chain_id == chain
    ]
    chain_groups = sorted(
        atoms.loc[atoms.chain_index == chain_index, "group_index"].unique()
    )
    (group_index,) = [
        index for index in chain_groups if groups.loc[index, "group_id"] == group_id
    ]
    assert groups.loc[group_index, "group_name"] == expected_name
    position = chain_groups.index(group_index)
    context = chain_groups[position - 1 : position + 2]
    assert len(context) == 3

    target = atoms.index[atoms.group_index == group_index].to_numpy(dtype=int)
    pairs = system.chemical_states.get_bonds(chemical_state=0)[EDGE_COLUMNS].to_numpy(
        dtype=int
    )
    membership = np.isin(pairs, target)
    cuts = membership.sum(axis=1) == 1
    assert cuts.sum() == 2
    outside = np.unique(pairs[cuts[:, None] & ~membership])

    reference = msm.physchem.get_peptide_chemical_template(
        groups.loc[context, "group_name"].tolist(),
        n_terminal_state="ammonium",
        c_terminal_state="carboxylate",
    )
    template = reference["template"]
    lookup = {
        (atom.group_index, atom.atom_name): int(index)
        for index, atom in template.topology.atoms.iterrows()
    }

    def template_index(index):
        atom = atoms.loc[index]
        name = atom.atom_name
        if atom.group_index == group_index:
            name = terminal_nitrogen_map.get(name, name)
        return lookup[context.index(atom.group_index), name]

    options = dict(
        selection=target.tolist(),
        chemical_state=0,
        template=template,
        template_provenance=reference["template_provenance"],
        atom_correspondence=[[template_index(i), int(i)] for i in target],
        context_atom_correspondence=[[template_index(i), int(i)] for i in outside],
    )
    result = msm.physchem.apply_chemical_template(system, **options)
    assert result["report"]["status"] == "applied"
    assert not result["report"]["added_bonds"]
    return result["molecular_system"], target


def deposited_atoms(source, source_xyz, rows, indices):
    identities = []
    for index in indices:
        atom = source.topology.atoms.loc[index]
        group = source.topology.groups.loc[atom.group_index]
        chain = source.topology.chains.loc[atom.chain_index]
        row_index, row = rows[atom.atom_id]
        assert row["label_atom_id"] == atom.atom_name
        assert row["label_comp_id"] == group.group_name
        assert row["auth_asym_id"] == chain.chain_id
        assert str(row["auth_seq_id"]) == group.group_id
        assert str(row["pdbx_PDB_model_num"]) == "1"
        np.testing.assert_allclose(
            source_xyz[index],
            [float(row[f"Cartn_{axis}"]) / 10 for axis in "xyz"],
            atol=1e-7,
            rtol=0,
        )
        identities.append(
            dict(
                atom_index=int(index),
                atom_id=atom.atom_id,
                atom_name=atom.atom_name,
                group_index=int(atom.group_index),
                group_id=group.group_id,
                group_name=group.group_name,
                chain_index=int(atom.chain_index),
                chain_id=chain.chain_id,
                atom_site_row_index=row_index,
                label_asym_id=row["label_asym_id"],
                label_seq_id=row["label_seq_id"],
                alternate_location=row["label_alt_id"],
                insertion_code=row["pdbx_PDB_ins_code"],
            )
        )
    return identities


def qualify(source_path, output):
    if file_digest(source_path) != SOURCE_SHA256:
        raise ValueError("Provide the bundled 1BRS BCIF with the pinned SHA-256.")
    source = msm.convert(source_path, to_form="molsysmt.MolSys", get_missing_bonds=True)
    archive = msm.convert(source_path, to_form="mmcif.PdbxContainers.DataContainer")
    assembly = archive.getObj("pdbx_struct_assembly_gen")
    assert assembly.getValue("assembly_id", 0) == "1"
    assert assembly.getValue("oper_expression", 0) == "1"
    assert {"A", "D"} <= set(assembly.getValue("asym_id_list", 0).split(","))
    table = archive.getObj("atom_site")
    rows = {}
    for index, values in enumerate(table.getRowList()):
        row = dict(zip(table.getAttributeList(), values, strict=True))
        rows[str(row["id"])] = (index, row)
    assert len(rows) == table.getRowCount()
    source_xyz = coordinates(source).copy()
    source_bonds = source.chemical_states.get_bonds(chemical_state=0).copy()

    # Map the two resonance-equivalent ARG terminal N atoms to the deposited bond orders.
    resonance = {"NH1": "NH2", "NH2": "NH1"}
    prepared, first = assignment(source, "A", "83", "ARG", resonance)
    prepared, second = assignment(prepared, "D", "39", "ASP", {})
    np.testing.assert_array_equal(coordinates(prepared), source_xyz)
    final_bonds = prepared.chemical_states.get_bonds(chemical_state=0)
    pd.testing.assert_frame_equal(final_bonds[EDGE_COLUMNS], source_bonds[EDGE_COLUMNS])
    kept = np.r_[first, second]
    np.testing.assert_array_equal(kept, np.sort(kept))
    interface = msm.extract(prepared, selection=kept, structure_indices=[0])
    state = interface.chemical_states.reference_chemical_state_index
    msm.set(interface, structure_indices=[0], structure_chemical_state_index=[state])
    np.testing.assert_array_equal(coordinates(interface), source_xyz[kept])
    np.testing.assert_array_equal(
        interface.topology.atoms.atom_id, source.topology.atoms.loc[kept, "atom_id"]
    )

    local = [np.arange(len(first)), np.arange(len(first), len(kept))]
    charges = np.asarray(interface.get(formal_charge=True), dtype=int)
    assert [int(charges[indices].sum()) for indices in local] == [1, -1]
    assert interface.get(n_atoms=True, n_bonds=True) == [19, 17]
    readiness = msm.physchem.get_chemical_readiness(interface)
    assert readiness["fields"]["atom_stereochemistry"]["status"] == "missing"
    assert not len(readiness["explicit_hydrogen_atom_indices"])

    analysis = msm.interactions.ionic.get_ionic_interactions(
        interface,
        distance_threshold="0.35 nm",
        selection=local[0],
        selection_2=local[1],
        selection_mode="between",
        chemical_state="structure",
        structure_indices=[0],
        pbc=False,
        assume_complete_connectivity=True,
    )
    assert analysis.parameters["chemical_state_index"] == state
    assert analysis.n_interactions == 1
    relation = analysis.relation(0)
    assert relation["interaction_type"] == "ionic_contact"
    participants = relation["participants"]
    assert [part["role"] for part in participants] == ["positive", "negative"]
    for side, part in zip(local, participants, strict=True):
        assert set(part["atom_indices"]) <= set(side)
    atom1 = interface.topology.atoms.index[
        interface.topology.atoms.atom_name == "NH2"
    ].item()
    atom2 = interface.topology.atoms.index[
        interface.topology.atoms.atom_name == "OD1"
    ].item()
    distance = np.linalg.norm(source_xyz[kept[atom1]] - source_xyz[kept[atom2]])
    np.testing.assert_allclose(
        analysis.measurements["distance"], [distance], atol=1e-12, rtol=0
    )

    origin_atoms = deposited_atoms(source, source_xyz, rows, kept)
    fragments = []
    for source_indices, local_indices in zip((first, second), local, strict=True):
        origin = [origin_atoms[i] for i in local_indices]
        edges = final_bonds[EDGE_COLUMNS].to_numpy(dtype=int)
        crosses = np.isin(edges, source_indices).sum(axis=1) == 1
        cut_bonds = []
        for proxy in final_bonds.loc[crosses].itertuples():
            endpoints = [proxy.atom1_index, proxy.atom2_index]
            cut_bonds.append(
                dict(
                    source_atoms=deposited_atoms(source, source_xyz, rows, endpoints),
                    relationship=proxy.bond_type,
                    order=int(proxy.bond_order),
                    evidence=proxy.evidence,
                )
            )
        assert len(cut_bonds) == 2
        fragments.append(
            dict(
                output_atom_indices=local_indices.tolist(),
                source_atoms=origin,
                output_group_index=int(
                    interface.topology.atoms.loc[local_indices[0], "group_index"]
                ),
                output_chain_index=int(
                    interface.topology.atoms.loc[local_indices[0], "chain_index"]
                ),
                cut_bonds=cut_bonds,
            )
        )

    report = dict(
        schema="molsysmt.1brs_ionic_receiving@1",
        name=ANALYSIS,
        pdb_id="1BRS",
        archive_revision="1.4",
        archive_model=1,
        source_uri="https://www.rcsb.org/structure/1BRS",
        archive_assembly="1",
        archive_operator="1",
        source_sha256=SOURCE_SHA256,
        source_structure_index=0,
        output_structure_index=0,
        source_chemical_state_index=0,
        output_chemical_state_index=state,
        chemistry="bounded Meeko-derived template assignments with explicit source context",
        arg_template_atom_name_for_source_name=resonance,
        hydrogen_policy="stored counts; no hydrogen coordinates or terminal caps generated",
        stereo_policy="unassigned",
        scope="Two open groups; side-chain charge centers have complete induced connectivity",
        assumes_complete_connectivity_for_selected_centers=True,
        evaluated_structure_indices=[0],
        fragments=fragments,
        observation=dict(
            method=analysis.method,
            parameters=analysis.parameters,
            software=analysis.software,
            evidence=analysis.to_page(limit=1)["evidence"].item(),
            relation_index=0,
            occurrence_index=0,
            participants=[
                dict(
                    role=part["role"],
                    output_atom_indices=part["atom_indices"].tolist(),
                    source_atom_indices=kept[part["atom_indices"]].tolist(),
                )
                for part in participants
            ],
            measurements={
                key: float(value[0]) for key, value in analysis.measurements.items()
            },
            measurement_units=analysis.measure_units,
        ),
    )
    interface.chemical_states.append_preparation_history(
        [
            dict(
                schema="molsysmt.preparation_record@1",
                index_scope="operation",
                output=dict(n_atoms=19, n_bonds=17, chemical_state_index=state),
                report=report,
            )
        ],
        chemical_state=state,
    )
    interface.interactions = {ANALYSIS: analysis}
    msm.h5msm.write(interface, output, format_version="1.0")
    restored = msm.h5msm.read(output)
    np.testing.assert_allclose(
        coordinates(restored), source_xyz[kept], atol=1e-12, rtol=0
    )
    np.testing.assert_array_equal(restored.get(formal_charge=True), charges)
    np.testing.assert_array_equal(
        restored.get(structure_chemical_state_index=True), [state]
    )
    np.testing.assert_array_equal(
        restored.get(n_explicit_hydrogens=True),
        interface.get(n_explicit_hydrogens=True),
    )
    pd.testing.assert_frame_equal(
        restored.chemical_states.get_bonds(), interface.chemical_states.get_bonds()
    )
    pd.testing.assert_frame_equal(restored.topology.atoms, interface.topology.atoms)
    assert restored.chemical_states.get_preparation_history()[-1]["report"] == report
    reread = restored.interactions[ANALYSIS]
    page = reread.query(structure_indices=[0]).to_page(limit=1)
    for key in (
        "evaluated_structure_indices",
        "structure_indices",
        "occurrence_indices",
        "relation_indices",
    ):
        np.testing.assert_array_equal(page[key], [0])
    for key, values in analysis.measurements.items():
        np.testing.assert_array_equal(page["measurements"][key], values)
    np.testing.assert_array_equal(page["participant_atoms"], analysis.participant_atoms)
    assert page["participant_roles"] == ("positive", "negative")
    assert reread.parameters == analysis.parameters
    assert page["measure_units"] == analysis.measure_units
    assert page["software"] == analysis.software
    assert page["evidence"].item() == report["observation"]["evidence"]
    np.testing.assert_array_equal(coordinates(source), source_xyz)
    pd.testing.assert_frame_equal(source.chemical_states.get_bonds(), source_bonds)
    assert file_digest(source_path) == SOURCE_SHA256
    return dict(report, output_sha256=file_digest(output))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New H5MSM output path")
    parser.add_argument("--source", type=Path)
    args = parser.parse_args()
    source = args.source or Path(msm.systems["Barnase-Barstar"]["1brs.bcif.gz"])
    print(json.dumps(qualify(source, args.output), indent=2))


if __name__ == "__main__":
    main()
