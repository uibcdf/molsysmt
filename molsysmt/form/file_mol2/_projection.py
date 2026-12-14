"""Prepare MOL2 inventory and coordinate axes once for external writers."""

from molsysmt._private.smonitor import ArgumentError, NotCompatibleConversionError
from molsysmt._private.variables import is_all


def selected_native(item, atom_indices, structure_indices, target):
    """Read a single record and select its induced chemistry before export."""
    from molsysmt._recorda import (
        _recorded_indices,
        captures_outputs,
        record_conversion_result,
    )
    from molsysmt.form._whole_reader import require_topology_only

    from .to_molsysmt_MolSys import to_molsysmt_MolSys

    if target == "mdtraj.Topology":
        require_topology_only(
            structure_indices, method="exporting a MOL2 inventory to MDTraj"
        )
    elif structure_indices is None or (
        target in {"openmm.Topology", "openmm.Modeller"}
        and not is_all(structure_indices)
        and len(structure_indices) != 1
    ):
        raise ArgumentError(
            "structure_indices",
            caller=selected_native,
            message=f"{target} requires a valid MOL2 structure selection. OpenMM stores a single pose or cell.",
        )
    native = to_molsysmt_MolSys(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )

    from molsysmt._private.atom_types import CHEMICAL_ATOM_TYPES, element_labels

    labels = native.topology.atoms.atom_type.tolist()
    elements = element_labels(labels)
    for label, symbol in zip(labels, elements, strict=True):
        if symbol not in CHEMICAL_ATOM_TYPES:
            raise NotCompatibleConversionError(
                "file:mol2",
                target,
                {"atom_type"},
                caller=selected_native,
                message=f"Cannot identify a supported chemical element from MOL2 type {label!r}.",
            )
    if captures_outputs():
        bonds = native.chemical_states._resolve_chemical_state().bonds
        record_conversion_result(
            "mol2_export",
            reader="parmed.Mol2File",
            via="molsysmt.MolSys",
            target=target,
            source_structure_indices=_recorded_indices(
                [0] if is_all(structure_indices) else structure_indices
            ),
            n_atoms=len(labels),
            n_bonds=len(bonds),
            n_projected_types=sum(
                a != b for a, b in zip(labels, elements, strict=True)
            ),
            partial_charges_omitted=native.molecular_mechanics.partial_charge
            is not None,
            atom_numbering="new_pdb_serials" if target == "file:pdb" else "source_ids",
            bonds="connectivity_only" if target == "file:pdb" else "typed",
            cell_included=target != "mdtraj.Topology"
            and native.structures.box is not None,
        )
    return native


def audit_export(item, target, selection, syntax):
    """Report what the selected MOL2 record actually supplies to each target."""
    from molsysmt._private.atom_types import element_labels
    from molsysmt.basic import select
    from molsysmt.basic.conversion_report import ConversionIssue

    from .to_molsysmt_MolSys import to_molsysmt_MolSys

    indices = (
        "all" if is_all(selection) else select(item, selection=selection, syntax=syntax)
    )
    native = to_molsysmt_MolSys(item, atom_indices=indices, skip_digestion=True)
    atoms = native.topology.atoms
    bonds = native.chemical_states._resolve_chemical_state().bonds
    issues = []

    def omitted(key, reason, scope="chemical_state"):
        issues.append(ConversionIssue(attribute=key, reason=reason, scope=scope))

    labels = atoms.atom_type.tolist()
    if labels != element_labels(labels):
        omitted(
            "atom_type",
            "The target uses elements in place of MOL2 type labels.",
            "topology",
        )
    if native.molecular_mechanics.partial_charge is not None and len(atoms):
        omitted(
            "partial_charge",
            "The target carries no MOL2 partial charges.",
            "molecular_mechanics",
        )
    if target in {"mdtraj.Topology", "openmm.Topology"}:
        omitted("coordinates", "A topology omits the MOL2 pose.", "structures")
    if target == "mdtraj.Topology" and native.structures.box is not None:
        omitted("box", "MDTraj stores cells on trajectories.", "structures")
    if len(bonds):
        omitted("bond_id", "The target does not preserve MOL2 bond identifiers.")
        omitted("bond_evidence", "The target omits the explicit origin of MOL2 bonds.")
    if target == "file:pdb":
        if atoms.atom_id.tolist() != [str(i + 1) for i in range(len(atoms))]:
            omitted("atom_id", "The PDB writer assigns new atom serials.", "topology")
        if "bond_order" in bonds and bonds.bond_order.notna().any():
            omitted(
                "bond_order",
                "CONECT records preserve endpoints without numeric orders.",
            )
        if "is_aromatic" in bonds and bonds.is_aromatic.any():
            omitted("bond_is_aromatic", "CONECT records have no aromatic flag.")
    if "fractional_bond_order" in bonds and bonds.fractional_bond_order.notna().any():
        omitted(
            "fractional_bond_order",
            "CONECT records omit fractional orders."
            if target == "file:pdb"
            else "Aromatic and amide bonds use categorical types without numeric fractional orders.",
        )
    return issues
