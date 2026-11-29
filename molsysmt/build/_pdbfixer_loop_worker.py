"""Run one PDBFixer attempt in a process with a parent-owned time budget."""

import json
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import numpy as np


def atom_identity(atom):
    group = atom.residue
    return [group.chain.id, group.id, group.name, atom.name]


def run(directory, seed):
    from openmm import Platform, Vec3, unit
    from pdbfixer import PDBFixer

    plan = json.loads((directory / "plan.json").read_text())
    platform = Platform.getPlatformByName("CPU")
    fixer = PDBFixer(filename=str(directory / "environment.cif"), platform=platform)
    transported = list(fixer.topology.atoms())
    expected = plan["atoms"]
    if len(transported) != len(expected) or any(
        atom.id != str(serial)
        or [atom.residue.chain.id, atom.residue.id] != identity[:2]
        for serial, (atom, identity) in enumerate(zip(transported, expected), start=1)
    ):
        raise ValueError("OpenMM transport changed the atom or group correspondence.")
    renamed = sum(
        atom_identity(atom)[2:] != identity[2:]
        for atom, identity in zip(transported, expected, strict=True)
    )

    xyz = np.load(directory / "environment.npy", allow_pickle=False)
    fixer.positions = [Vec3(*row) for row in xyz] * unit.nanometer
    chain = list(fixer.topology.chains())[plan["chain"]]
    before = [(group.id, group.name) for group in chain.residues()]
    position, names = plan["position"], plan["names"]
    fixer.missingResidues = {(chain.index, position): names}
    fixer.missingAtoms = {}
    fixer.missingTerminals = {}
    fixer.addMissingAtoms(seed=seed)

    chain = list(fixer.topology.chains())[plan["chain"]]
    after = list(chain.residues())
    end = position + len(names)
    retained = after[:position] + after[end:]
    if [(group.id, group.name) for group in retained] != before or [
        group.name for group in after[position:end]
    ] != names:
        raise ValueError("PDBFixer output does not match the requested gap.")

    positions = np.asarray(fixer.positions.value_in_unit(unit.nanometer))
    residues = []
    for group in after[position:end]:
        atoms = {atom.name: positions[atom.index].tolist() for atom in group.atoms()}
        if len(atoms) != len(list(group.atoms())):
            raise ValueError("The candidate contains duplicate atom names.")
        residues.append(atoms)
    try:
        pdbfixer_version = version("pdbfixer")
    except PackageNotFoundError:
        pdbfixer_version = None
    record = {
        "residues": residues,
        "transport_normalized_name_rows": renamed,
        "software": {
            "pdbfixer": pdbfixer_version,
            "openmm": Platform.getOpenMMVersion(),
        },
    }
    (directory / "result.json").write_text(json.dumps(record, allow_nan=False))


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
