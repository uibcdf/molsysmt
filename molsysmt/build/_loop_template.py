"""Staging the observed chain with an explicit gap map."""

from hashlib import sha256

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import StructuralInconsistencyError

_CALLER = "molsysmt.build.model_missing_loop"


def sequence(names):
    from molsysmt.element.group import get_1_letter_code_from_name

    return "".join(get_1_letter_code_from_name(name) for name in names)


def stage_chain(directory, source, chain, position, names, *, provider):
    from molsysmt.basic import convert, extract, select

    groups = [int(index) for index in source.topology.chain_groups[chain]]
    if not source.topology.groups.group_type.iloc[groups].eq("amino acid").all():
        raise StructuralInconsistencyError(
            reason=f"{provider} requires a peptide chain made of amino-acid groups.",
            caller=_CALLER,
        )
    observed = sequence(source.topology.groups.group_name.iloc[groups])
    target = observed[:position] + sequence(names) + observed[position:]
    atoms = select(source, selection=f'chain_index=={chain} and atom_type!="H"')
    template = extract(source, selection=atoms)
    # A PDB with alternate records could select different coordinates on read.
    template.structures.alternate_location = None
    pdb = directory / "observed.pdb"
    convert(template, to_form=str(pdb))
    exported = convert(pdb, to_form="molsysmt.MolSys", get_missing_bonds=False)
    if (
        list(exported.topology.atoms.atom_name)
        != list(template.topology.atoms.atom_name)
        or list(exported.topology.atoms.group_index)
        != list(template.topology.atoms.group_index)
        or sequence(exported.topology.groups.group_name) != observed
        or len(exported.topology.chain_groups) != 1
    ):
        raise StructuralInconsistencyError(
            reason="PDB export changed the atom or group correspondence.",
            caller=_CALLER,
        )
    exported_xyz = puw.get_value(exported.structures.coordinates, to_unit="angstrom")
    template_xyz = puw.get_value(template.structures.coordinates, to_unit="angstrom")
    if not np.allclose(exported_xyz, template_xyz, atol=0.00051, rtol=0):
        raise StructuralInconsistencyError(
            reason="PDB export changed coordinates beyond its rounding precision.",
            caller=_CALLER,
        )

    return {
        "structure_index": 0,
        "template_pdb_sha256": sha256(pdb.read_bytes()).hexdigest(),
        "chain": chain,
        "position": position,
        "missing": list(names),
        "model_sequence": target,
        "template_sequence": observed[:position]
        + "-" * len(names)
        + observed[position:],
        "export_atom_to_source_atom_indices": list(map(int, atoms)),
        "export_group_to_source_group_indices": groups,
        "environment_n_atoms": source.get_n_atoms(),
        "provider_context": "selected_chain_heavy_atoms",
        "assessment_context": "original_observed_system",
    }
