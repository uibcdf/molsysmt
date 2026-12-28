"""Replaying the mapped protein in the three bundled 187L TRR structures."""

import argparse
import json
from hashlib import sha256
from importlib.resources import files
from pathlib import Path

import numpy as np

import molsysmt as msm
from devtools.scripts.replay_gromacs_solvated_181l_20261221 import (
    _MANIFEST,
    _digest,
    _input_paths,
)


def _read(system, element, *fields, selection="all"):
    return msm.get(
        system,
        element=element,
        selection=selection,
        output_type="dictionary",
        get_missing_bonds=False,
        **dict.fromkeys(fields, True),
    )


def _atom_keys(system, selection="all"):
    names = ("group_index", "group_id", "group_name", "atom_name", "atom_type")
    data = _read(system, "atom", *names, selection=selection)
    return list(zip(*(data[name] for name in names), strict=True))


def _check_axis(reference, mapped, positions):
    if (
        positions is None
        or len(reference) != len(positions)
        or len(set(positions)) != len(positions)
        or np.asarray(positions).dtype.kind not in "iu"
        or np.any(np.asarray(positions) < 0)
    ):
        raise ValueError("The protein requires one trajectory position per atom.")
    if len(set(reference)) != len(reference) or any(None in key for key in reference):
        raise ValueError("Protein atom identities must be unique and complete.")
    if reference != mapped:
        raise ValueError("Mapped trajectory identities disagree with the protein.")


def _inputs(root):
    # These pinned carrier and preparation files also generated the demo.
    carrier, preparation, _ = _input_paths(root, "187L")
    data = files("molsysmt.data.gromacs").joinpath("187l.json")
    manifest = json.loads(data.read_text())
    demo = msm.systems["187L GROMACS"]
    for name in ("187l.tpr", "187l.trr"):
        if _digest(demo[name]) != manifest["files"][name]["sha256"]:
            raise ValueError(f"Unexpected demo input {name}.")
    if manifest["input_manifest_sha256"] != _MANIFEST:
        raise ValueError("The demo refers to a different preparation.")

    # The wet model places the dry complex first, in AMBER particle order.
    # Check the complete wet-to-TPR permutation using the producer's v1 digest.
    size = manifest["n_atoms"]
    encoded = json.dumps([size, list(range(size))]).encode()
    if sha256(encoded).hexdigest() != manifest["preparation_map_sha256"]:
        raise ValueError("This replay requires the verified identity GROMACS export.")
    maps = json.loads(preparation.read_text())["atom_maps"]
    compose = msm.element.atom.compose_atom_maps
    receptor = compose([maps["receptor"]])
    complex_map = compose([maps["complex"]])
    original = msm.h5msm.read(carrier)
    indices = receptor["output_to_source_atom_indices"]
    if np.any(indices < 0) or len(indices) != 2637:
        raise ValueError("Missing protein atoms on the preparation axis.")
    positions = complex_map["source_to_output_atom_indices"][indices]
    if np.any(positions < 0) or np.any(positions >= size):
        raise ValueError("Missing protein particles on the trajectory axis.")
    if not np.array_equal(indices, np.arange(len(indices))) or not np.array_equal(
        positions, indices
    ):
        raise ValueError(
            "A different ordering requires a separate verified correspondence."
        )
    protein = msm.extract(original, selection=indices)
    raw = msm.convert(demo["187l.tpr"])
    _check_axis(_atom_keys(original, indices), _atom_keys(protein), indices)
    _check_axis(_atom_keys(protein), _atom_keys(raw, positions), positions)
    report = {
        "input_manifest_sha256": _MANIFEST,
        "carrier_sha256": _digest(carrier),
        "preparation_sha256": _digest(preparation),
        "preparation_map_sha256": manifest["preparation_map_sha256"],
        "files": {name: manifest["files"][name] for name in ("187l.tpr", "187l.trr")},
        "protein_to_carrier_atom_indices": indices.tolist(),
        "protein_to_trajectory_atom_indices": positions.tolist(),
    }
    return protein, demo["187l.trr"], positions, report


def _declare_reference(protein):
    # The pinned 164-group control uses charged termini and HIP31.
    names = msm.get(protein, element="group", group_name=True)
    if len(names) != 164 or names[30] != "HIS":
        raise ValueError("Unexpected 187L protein inventory.")
    names[30] = "HIP"
    bundle = msm.physchem.get_peptide_chemical_template(
        names, n_terminal_state="ammonium", c_terminal_state="carboxylate"
    )
    template = bundle["template"]

    # Template group IDs are independent. Its order is the supplied sequence.
    def sequence_keys(system):
        return [(g, name, element) for g, _, _, name, element in _atom_keys(system)]

    keys = sequence_keys(protein)
    heavy = {key: i for i, key in enumerate(keys) if key[-1] != "H"}
    declared = sequence_keys(template)
    if set(heavy) != set(declared) or len(declared) != len(heavy):
        raise ValueError("The declared template must match every heavy atom once.")
    mapped = [heavy[key] for key in declared]
    atom = _read(
        template, "atom", "formal_charge", "atom_is_aromatic", "n_explicit_hydrogens"
    )
    bond = _read(
        template, "bond", "bonded_atom_pairs", "bond_order", "bond_is_aromatic"
    )
    expected = {
        tuple(sorted((mapped[a], mapped[b]))): k
        for k, (a, b) in enumerate(bond["bonded_atom_pairs"])
    }
    actual = _read(protein, "bond", "bonded_atom_pairs", "bond_type")
    if set(actual["bond_type"]) != {"covalent"}:
        raise ValueError("Unexpected protein bond types.")
    orders, aromatic = [], []
    counts = np.zeros(len(keys), dtype=int)
    for a, b in actual["bonded_atom_pairs"]:
        if keys[a][-1] == "H" or keys[b][-1] == "H":
            if keys[a][-1] == keys[b][-1]:
                raise ValueError("Unexpected H-H bond.")
            counts[[a, b]] += 1
            orders.append(1)
            aromatic.append(False)
        else:
            index = expected.pop(tuple(sorted((a, b))), None)
            if index is None:
                raise ValueError("Extra or duplicate heavy-atom bond.")
            orders.append(bond["bond_order"][index])
            aromatic.append(bond["bond_is_aromatic"][index])
    required = np.ones(len(keys), dtype=int)
    required[mapped] = atom["n_explicit_hydrogens"]
    if expected or not np.array_equal(required, counts):
        raise ValueError(
            "Missing heavy-atom bonds or incompatible indexed hydrogen inventory."
        )

    # Neutral terminal H are already indexed. Do not add their counts a second time.
    charges = np.zeros(len(keys), dtype=int)
    charges[mapped] = atom["formal_charge"]
    flags = np.zeros(len(keys), dtype=bool)
    flags[mapped] = atom["atom_is_aromatic"]
    msm.set(
        protein,
        element="atom",
        formal_charge=charges.tolist(),
        atom_is_aromatic=flags.tolist(),
        allows_implicit_hydrogens=[False] * len(keys),
        n_explicit_hydrogens=[0] * len(keys),
        n_implicit_hydrogens=[0] * len(keys),
    )
    msm.set(protein, element="bond", bond_order=orders, bond_is_aromatic=aromatic)
    return {
        "template_provenance": bundle["template_provenance"],
        "group_30_state": "HIP",
        "n_terminus": "ammonium",
        "c_terminus": "carboxylate",
        "hydrogens": "indexed_neutral_single_bonds",
        "template_to_protein_atom_indices": mapped,
        "n_heavy": len(mapped),
        "n_indexed_hydrogens": len(keys) - len(mapped),
        "n_bonds": len(orders),
        "formal_charge_e": int(charges.sum()),
    }


def replay(root, output):
    """Write the explicitly assigned receptor, its trajectory maps and sources."""
    if not __debug__:
        raise RuntimeError(
            "Use regular Python to enforce the upstream manifest checks."
        )
    protein, trr, positions, report = _inputs(root)
    report["reference"] = _declare_reference(protein)
    protein.structures = msm.convert(
        trr, to_form="molsysmt.Structures", selection=positions
    )
    msm.set(protein, structure_chemical_state_index=[0, 0, 0])
    output.mkdir()
    name = output / "protein.h5msm"
    msm.h5msm.write(protein, name)
    restored = msm.h5msm.read(name)
    report["protein_sha256"] = _digest(name)
    report["structure_id"] = msm.get(restored, structure_id=True)
    report["time_ps"] = msm.pyunitwizard.get_value(
        restored.structures.time, to_unit="ps"
    ).tolist()
    report["chemical_state_index"] = msm.get(
        restored, structure_chemical_state_index=True
    )
    report["method"] = "smarts_donor_acceptor"
    report["donor_hydrogen_pairs"] = []
    for row in range(3):
        sites = msm.interactions.hbonds.get_hbond_sites(
            restored,
            selection=[1563, 1564],
            structure_indices=[row],
            chemical_state="reference",
            method=report["method"],
        )
        pairs = sites["donor_hydrogen_pairs"].tolist()
        if pairs != [[1563, 1564]] or len(sites["acceptor_atom_indices"]):
            raise ValueError("Unexpected Ala99 site assignment.")
        report["donor_hydrogen_pairs"].append(pairs)
        report["method_reference"] = sites["method_reference"]
    (output / "mapping.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bindingmt-data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    print(replay(options.bindingmt_data, options.output)["donor_hydrogen_pairs"])
