"""Validate flat positional populations at the new correspondence boundaries."""

import numpy as np

from molsysmt._private.smonitor import ArgumentError

NATIVE_XYZ_CALLERS = {
    "molsysmt.form.molsysmt_MolSys.to_XYZ.to_XYZ",
    "molsysmt.form.molsysmt_Structures.to_XYZ.to_XYZ",
}

GRAPHICS_CALLERS = {
    f"molsysmt.form.{source}.{function}.{function}"
    for source, function in (
        ("molsysmt_MolSys", "to_molsysmt_ViewerJSON"),
        ("molsysmt_Topology", "to_molsysmt_ViewerJSON"),
        ("molsysmt_Structures", "to_molsysmt_ViewerJSON"),
        ("molsysmt_ViewerJSON", "to_molsysmt_MolSys"),
        ("molsysmt_ViewerJSON", "to_molsysmt_ViewerJSON"),
        ("molsysmt_MolSys", "to_molsysviewer_View"),
        ("molsysviewer_View", "to_molsysmt_MolSys"),
        ("molsysviewer_View", "to_molsysviewer_View"),
    )
}

PAIR_MOMENT_CALLERS = {
    "molsysmt.structure.get_distance_statistics.get_distance_statistics",
    "molsysmt.structure.get_orientational_order.get_orientational_order",
}

CALLERS = {
    *PAIR_MOMENT_CALLERS,
    *GRAPHICS_CALLERS,
    *NATIVE_XYZ_CALLERS,
    "molsysmt.structure.get_alpha_carbon_chirality.get_alpha_carbon_chirality",
    "molsysmt.structure.get_group_contacts.get_group_contacts",
    "molsysmt.structure.get_backbone_nh_directions.get_backbone_nh_directions",
    "molsysmt.chemical_states.get_peptide_links.get_peptide_links",
    "molsysmt.third_party.openmm.forces.build_distance_restraint.build_distance_restraint",
    "molsysmt.third_party.openmm.forces.build_position_restraint.build_position_restraint",
    "molsysmt.chemical_states.get_peptide_termini.get_peptide_termini",
    "molsysmt.structure.get_secondary_structure_segments.get_secondary_structure_segments",
    "molsysmt.structure.get_pairwise_rmsd.get_pairwise_rmsd",
    "molsysmt.structure.least_rmsd_align.least_rmsd_align",
    "molsysmt.structure.center.center",
    "molsysmt.form.file_pdbqt.iterators.__init__",
    "molsysmt.form.string_pdbqt_text.iterators.__init__",
    "molsysmt.form.molsysmt_PDBQTFileHandler.iterators.__init__",
    "molsysmt.build.project_atom_names.project_atom_names",
    "molsysmt.build.add_missing_virtual_sites.add_missing_virtual_sites",
    "molsysmt.form.file_pdbqt.read_poses.read_poses",
    "molsysmt.form.string_pdbqt_text.read_poses.read_poses",
    "molsysmt.form.file_pdbqt.read_hydrated_poses.read_hydrated_poses",
    "molsysmt.form.string_pdbqt_text.read_hydrated_poses.read_hydrated_poses",
    "molsysmt.native.pdbqt_file_handler.read_poses",
    "molsysmt.native.pdbqt_file_handler.PDBQTFileHandler.read_poses",
    "molsysmt.native.pdbqt_file_handler.get_coordinates",
    "molsysmt.native.pdbqt_file_handler.PDBQTFileHandler.get_coordinates",
    "molsysmt.chemical_states.get_atom_correspondences.get_atom_correspondences",
    "molsysmt.topology.get_atom_name_correspondence.get_atom_name_correspondence",
    "molsysmt.structure.get_symmetry_corrected_rmsd.get_symmetry_corrected_rmsd",
    "molsysmt.molecular_mechanics.get_forces.get_forces",
    "molsysmt.third_party.gromacs.evaluate_tpr.evaluate_tpr",
    "molsysmt.third_party.openmm.build_softcore_system.build_softcore_system",
}


SEQUENCE_CALLERS = {
    f"molsysmt.form.string_amino_acids_{width}.{function}.{function}"
    for width in (1, 3)
    for function in (
        "extract",
        "to_biopython_Seq",
        "to_biopython_SeqRecord",
        "to_string_amino_acids_1",
        "to_string_amino_acids_3",
        "to_molsysmt_Topology",
        "to_molsysmt_MolSys",
    )
}
SEQUENCE_CALLERS.update(
    f"molsysmt.form.biopython_Seq.{function}.{function}"
    for function in (
        "extract",
        "to_biopython_Seq",
        "to_biopython_SeqRecord",
        "to_file_fasta",
        "to_file_pir",
    )
)
SEQUENCE_CALLERS.update(
    {
        "molsysmt.basic.convert.convert",
        "molsysmt.form.molsysmt_Topology.to_string_amino_acids_1.to_string_amino_acids_1",
        "molsysmt.form.molsysmt_MolSys.to_string_amino_acids_1.to_string_amino_acids_1",
    }
)


def _has_units(value):
    return hasattr(value, "unit") or hasattr(value, "units")


def is_permutation(axis, size):
    """Check a normalized integer axis against a complete positional inventory."""
    return (
        isinstance(axis, np.ndarray)
        and size is not None
        and axis.shape == (size,)
        and np.all(axis >= 0)
        and np.all(axis < size)
        and np.all(np.bincount(axis, minlength=size) == 1)
    )


def flat_axis(value, argument, caller, *, allow_boolean=False, minimum=0):
    """Validate unit-free, flat positional integer axes before casting."""
    if np.ma.is_masked(value):
        raise ArgumentError(argument, value=value, caller=caller)
    if _has_units(value) or (
        isinstance(value, (list, tuple)) and any(_has_units(item) for item in value)
    ):
        raise ArgumentError(argument, value=value, caller=caller)
    if value is None:
        return value
    if isinstance(value, str):
        if argument == "selection" or value.lower() == "all":
            return value
        raise ArgumentError(argument, value=value, caller=caller)
    if isinstance(value, (list, tuple)) and any(
        isinstance(item, (bool, np.bool_)) for item in value
    ):
        if not allow_boolean or not all(
            isinstance(item, (bool, np.bool_)) for item in value
        ):
            raise ArgumentError(argument, value=value, caller=caller)
    try:
        array = np.asarray(value)
        if array.ndim == 0:
            array = array.reshape(1)
        if array.ndim == 1 and array.size == 0:
            return np.empty(0, dtype=np.int64)
        if allow_boolean and array.ndim == 1 and array.dtype.kind == "b":
            return array.copy()
        if (
            array.ndim == 1
            and array.dtype.kind in "iu"
            and np.all(array >= minimum)
            and np.all(array <= np.iinfo(np.int64).max)
        ):
            return array.astype(np.int64)
    except (TypeError, ValueError, OverflowError):
        pass
    raise ArgumentError(argument, value=value, caller=caller)
