"""Build a source-mapped experimental one-water bridge from the pinned 4G0C mmCIF."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

import molsysmt as msm
from molsysmt import pyunitwizard as puw

SOURCE_SHA256 = "23e36ed2d63c8b1155a3ee77751a01812ae2c5a45caf821ae46544a25ea8d4b7"
ANALYSIS = "4G0C_deuterated_water_bridge_control"
NATIVE_ROLES = (4392, 4394, 3050, 4066, 4076, 4392)
ATOM_DECLARATIONS = (
    ("PRO", "201", "O", "O", None),
    ("AZM", "302", "N4", "N", None),
    ("AZM", "302", "DN4", "H", 2),
    ("DOD", "1106", "O", "O", None),
    ("DOD", "1106", "D1", "H", 2),
    ("DOD", "1106", "D2", "H", 2),
)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def category_rows(container, category):
    table = container.getObj(category)
    keys = table.getAttributeList()
    return [dict(zip(keys, row, strict=True)) for row in table.getRowList()]


def coordinates(system):
    return puw.get_value(system.structures.get_coordinates(), to_unit="nm")[0]


def json_data(value):
    if isinstance(value, (np.ndarray, np.generic)):
        return value.tolist()
    raise TypeError(f"Unsupported receipt value {type(value).__name__}.")


def guarded_fragment(source, kept, deposited):
    local = msm.extract(source, selection=kept, structure_indices=[0])
    atoms = local.topology.atoms
    native_names = local.topology.groups["group_name"].to_numpy()[
        atoms.group_index.to_numpy(dtype=np.int64)
    ]
    deposited_flags = {
        (row["comp_id"], row["atom_id"]): row["pdbx_aromatic_flag"]
        for row in category_rows(deposited, "chem_comp_atom")
    }
    template_atoms = []
    charges, atom_aromatic = [], []
    for group, row in zip(native_names, atoms.itertuples(index=False), strict=True):
        label = row.atom_name
        if (
            (group, label) not in deposited_flags
            and pd.notna(row.isotope)
            and row.isotope in (2, 3)
        ):
            label = "H" + label[1:]
        flag = deposited_flags[group, label]
        assert flag in {"Y", "N"}
        template_atoms.append((group, label))
        atom_aromatic.append(flag == "Y")
        charges.append(-1 if (group, label) == ("AZM", "N1") else 0)
    msm.set(local, formal_charge=charges, atom_is_aromatic=atom_aromatic)

    orders = {
        (row["comp_id"], frozenset((row["atom_id_1"], row["atom_id_2"]))): (
            row["value_order"],
            row["pdbx_aromatic_flag"],
        )
        for row in category_rows(deposited, "chem_comp_bond")
    }
    expected = {}
    for first, (group, atom) in enumerate(template_atoms):
        for second, (other, name) in enumerate(
            template_atoms[first + 1 :], start=first + 1
        ):
            if group == other and (group, frozenset((atom, name))) in orders:
                expected[first, second] = orders[group, frozenset((atom, name))]
    bonds = local.chemical_states.get_bonds()
    actual = list(
        bonds[["atom1_index", "atom2_index"]].itertuples(index=False, name=None)
    )
    assert set(actual) == expected.keys() and len(actual) == 34
    assert bonds["evidence"].tolist() == ["explicit"] * len(bonds)
    np.testing.assert_array_equal(
        bonds["bond_order"],
        [{"sing": 1, "doub": 2}[expected[key][0]] for key in actual],
    )
    assert all(expected[key][1] in {"Y", "N"} for key in actual)
    msm.set(
        local,
        element="bond",
        bond_is_aromatic=[expected[key][1] == "Y" for key in actual],
    )
    return local, charges


def measurements_at(xyz, roles):
    def angle(first, vertex, second):
        left, right = first - vertex, second - vertex
        turn = np.dot(left, right) / (np.linalg.norm(left) * np.linalg.norm(right))
        return np.arccos(np.clip(turn, -1.0, 1.0))

    observed = {}
    for branch, (donor, hydrogen, acceptor) in enumerate(
        xyz[np.asarray(roles)].reshape(2, 3, 3), 1
    ):
        observed.update(
            {
                f"leg_{branch}_donor_hydrogen_distance": np.linalg.norm(
                    donor - hydrogen
                ),
                f"leg_{branch}_donor_acceptor_distance": np.linalg.norm(
                    donor - acceptor
                ),
                f"leg_{branch}_hydrogen_acceptor_distance": np.linalg.norm(
                    hydrogen - acceptor
                ),
                f"leg_{branch}_dha_angle": angle(donor, hydrogen, acceptor),
                f"leg_{branch}_hda_angle": angle(hydrogen, donor, acceptor),
            }
        )
    return observed


def qualify(source_path, output, page_path):
    if digest(source_path) != SOURCE_SHA256:
        raise ValueError("The input does not match the frozen 4G0C mmCIF.")
    if output.exists() or page_path.exists():
        raise FileExistsError("Use new paths for the H5MSM and native page.")
    deposited = msm.convert(source_path, to_form="mmcif.PdbxContainers.DataContainer")
    source = msm.convert(deposited, to_form="molsysmt.MolSys", get_missing_bonds=False)
    rows = category_rows(deposited, "atom_site")
    native = source.topology.atoms
    assert len(rows) == len(native) == 4509
    assert int(native.isotope.eq(2).sum()) == 741
    assert [row["id"] for row in rows] == native.atom_id.tolist()
    xyz_before = coordinates(source).copy()
    deposited_xyz = np.asarray(
        [[row[f"Cartn_{axis}"] for axis in "xyz"] for row in rows], dtype=float
    )
    np.testing.assert_allclose(xyz_before, deposited_xyz * 0.1, rtol=0, atol=2e-15)
    groups = source.topology.groups
    for index, identity in zip(
        (3050, 4066, 4076, 4392, 4393, 4394), ATOM_DECLARATIONS, strict=True
    ):
        row = native.iloc[index]
        group = groups.iloc[row.group_index]
        assert (
            group.group_name,
            group.group_id,
            row.atom_name,
            row.atom_type,
        ) == identity[:4]
        assert (
            pd.isna(row.isotope) if identity[4] is None else row.isotope == identity[4]
        )
    group_indices = np.unique(native.group_index.iloc[list(NATIVE_ROLES)])
    kept = np.flatnonzero(native.group_index.isin(group_indices))
    local, charges = guarded_fragment(source, kept, deposited)
    assert local.topology.n_atoms == 35
    np.testing.assert_array_equal(coordinates(local), xyz_before[kept])
    np.testing.assert_array_equal(
        local.topology.atoms.atom_id, native.atom_id.iloc[kept]
    )
    local_roles = np.searchsorted(kept, NATIVE_ROLES)
    analysis = msm.interactions.water_bridges.get_water_bridges(
        local,
        selection=np.unique(local_roles),
        structure_indices=[0],
        chemical_state=0,
        hbond_method="baker_hubbard",
        assume_complete_connectivity=True,
        pbc=False,
    )
    assert analysis.n_interactions == 1
    np.testing.assert_array_equal(analysis.participant_atoms, local_roles)
    columns = msm.convert(analysis, to_form="molsysmt.InteractionsDict").to_dict()
    columns.update(
        source_id="pdb:4G0C:model:1:sha256:" + SOURCE_SHA256,
        source_n_atoms=len(native),
        atom_source_indices=kept,
    )
    analysis = msm.convert(
        msm.InteractionsDict(columns), to_form="molsysmt.Interactions"
    )
    initial = analysis.to_page(limit=1)
    expected = measurements_at(xyz_before, NATIVE_ROLES)
    assert initial["measurements"].keys() == expected.keys()
    for name, value in expected.items():
        np.testing.assert_allclose(
            initial["measurements"][name], [value], atol=2e-14, rtol=0
        )
    local.interactions = {ANALYSIS: analysis}
    report = {
        "schema": "molsysmt.4g0c_water_bridge_reference@1",
        "source_uri": "https://www.rcsb.org/structure/4G0C",
        "source_sha256": SOURCE_SHA256,
        "source_revision": "1.4",
        "source_model_id": "1",
        "source_structure_index": 0,
        "chemical_state_index": 0,
        "atom_source_indices": kept.tolist(),
        "group_source_indices": group_indices.tolist(),
        "chain_source_indices": np.unique(native.chain_index.iloc[kept]).tolist(),
        "source_roles_in_native_leg_order": list(NATIVE_ROLES),
        "analysis_name": ANALYSIS,
        "chemistry": "Deposited CCD graph for complete retained AZM, DOD and PRO201 atom groups.",
        "formal_charge_assignment": {
            "AZM N1": -1,
            "other_retained_atoms": 0,
            "source": "https://doi.org/10.1021/ja3068098",
        },
        "boundary": {
            "peptide_continuations": [
                {"source_atom_indices": [3035, 3047], "groups": ["THR200", "PRO201"]},
                {"source_atom_indices": [3049, 3061], "groups": ["PRO201", "PRO202"]},
            ],
            "omitted_coordination": "struct_conn metalc4, ZN A301 to AZM A302 N1",
            "generated_atoms": [],
            "scope_of_complete_connectivity_assumption": "Covalent graph of the retained three groups",
        },
        "n_atoms": len(kept),
        "n_bonds": 34,
    }
    local.chemical_states.append_preparation_history(
        [
            {
                "schema": "molsysmt.preparation_record@1",
                "index_scope": "operation",
                "output": {"n_atoms": 35, "n_bonds": 34, "chemical_state_index": 0},
                "report": report,
            }
        ],
        chemical_state=0,
    )
    msm.h5msm.write(local, output, format_version="1.0")
    restored = msm.h5msm.read(output)
    recovered = restored.interactions[ANALYSIS].to_page(limit=1)
    np.testing.assert_array_equal(coordinates(restored), xyz_before[kept])
    np.testing.assert_array_equal(restored.get(formal_charge=True), charges)
    pd.testing.assert_frame_equal(restored.topology.atoms, local.topology.atoms)
    pd.testing.assert_frame_equal(
        restored.chemical_states.get_bonds(), local.chemical_states.get_bonds()
    )
    assert restored.chemical_states.get_preparation_history()[-1]["report"] == report
    assert json.dumps(recovered, default=json_data, sort_keys=True) == json.dumps(
        initial, default=json_data, sort_keys=True
    )
    np.testing.assert_array_equal(
        recovered["atom_source_indices"][recovered["participant_atoms"]], NATIVE_ROLES
    )
    assert len(recovered["participant_roles"]) == 6
    assert digest(source_path) == SOURCE_SHA256
    page_path.write_text(
        json.dumps(recovered, default=json_data, indent=2, allow_nan=False) + "\n"
    )
    return dict(report, h5msm_sha256=digest(output), page_sha256=digest(page_path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Checksum-pinned 4G0C mmCIF")
    parser.add_argument("output", type=Path, help="New H5MSM output path")
    parser.add_argument(
        "--page", required=True, type=Path, help="New JSON page output path"
    )
    args = parser.parse_args()
    print(json.dumps(qualify(args.source, args.output, args.page), indent=2))


if __name__ == "__main__":
    main()
