"""Read PSF assignments independently of the OpenMM topology cache."""

from molsysmt._private.variables import is_all


def assignments(psf):
    """Use the current parsed atom list, including numeric CHARMM type labels."""
    from molsysmt.native import MolecularMechanics

    return MolecularMechanics(
        partial_charge=[atom.charge for atom in psf.atom_list],
        atom_ff_type=[
            str(atom.attype) if atom.attype is not None else None
            for atom in psf.atom_list
        ],
    )


def read_native(psf, atom_indices="all", structure_indices="all", **structures):
    """Select once after aligning PSF atoms, explicit edges and supplied coordinates."""
    from molsysmt.form.openmm_Topology._read_native import read_native as read_topology
    from molsysmt.native import Structures

    native = read_topology(
        psf.topology,
        get_missing_bonds=False,
        skip_digestion=True,
        retained_for_report=atom_indices,
    )
    native.molecular_mechanics = assignments(psf)
    native.structures = Structures()
    if any(value is not None for value in structures.values()):
        native.structures.append(**structures, skip_digestion=True)
    if not is_all(atom_indices) or not is_all(structure_indices):
        native = native.extract(
            atom_indices=atom_indices,
            structure_indices=structure_indices,
            skip_digestion=True,
        )
    record_read(psf, "molsysmt.MolSys", native.topology.n_atoms)
    return native


def record_read(psf, target, n_atoms):
    """Keep source counts separate from the retained inventory."""
    from molsysmt._recorda import captures_outputs, record_conversion_result

    if captures_outputs():
        record_conversion_result(
            "psf_read",
            reader="openmm.app.CharmmPsfFile",
            n_source_atoms=len(psf.atom_list),
            n_selected_atoms=n_atoms,
            n_source_bonds=len(psf.bond_list),
            assignments_retained=target == "molsysmt.MolSys",
            particle_masses_retained=False,
            bond_order_encoded=False,
            bonds_retained=target != "molsysmt.Topology",
        )


def read_issues(target):
    """Describe the fields lost when a PSF leaves its full representation."""
    from molsysmt.basic.conversion_report import ConversionIssue

    yield ConversionIssue(
        attribute="particle_mass",
        scope="molecular_mechanics",
        reason="PSF particle masses are not stored on this route. Preserve the original PSF for custom masses.",
    )
    if target in {"molsysmt.Topology", "openmm.Topology"}:
        for field in ("partial_charge", "atom_ff_type"):
            yield ConversionIssue(
                attribute=field,
                scope="molecular_mechanics",
                reason=f"{target} omits the PSF {field} column.",
            )
