from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="parmed.Structure")
@dep_digest("parmed")
def to_file_psf(
    item,
    atom_indices="all",
    structure_indices="all",
    output_filename=None,
    skip_digestion=False,
):
    """
    Writing a typed PSF with partial charges in elementary charge units.

    Parameters
    ----------
    item : molecular system
        Source inventory and its available assignments.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Retain distinct atoms in source topology order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Validate explicit structure positions. PSF stores no coordinates.
    output_filename : str or pathlib.Path, default=None
        New .psf path to publish after successful serialization.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    str or pathlib.Path
        Supplied destination path.

    Notes
    -----
    Supply force-field type labels and finite charges for every selected
    atom. The writer uses segment IDs, then chain labels, then SYS.
    PSF preserves masses in daltons and connectivity. It omits force
    constants and chemical bond orders. Group numbers lost through
    insertion-code collisions cannot be represented by this writer.

    .. versionadded:: 1.0.0
    """

    from math import isfinite

    from parmed.formats.psf import PSFFile

    from molsysmt._private.files_and_directories import atomic_new_file

    from ._file_export import incompatible, select_for_file
    from ._projection import record_projection

    selected, atoms, _ = select_for_file(
        item, atom_indices, structure_indices, output_filename, "file:psf", to_file_psf
    )
    previous = None
    for group in selected.residues:
        group.segid = group.segid or group.chain or "SYS"
        key = (group.segid, group.number)
        if key == previous:
            incompatible(
                "file:psf",
                "group_id",
                "Adjacent groups would merge under the same PSF segment and group number.",
            )
        previous = key
    for atom in selected.atoms:
        if atom.type in {None, ""}:
            incompatible(
                "file:psf",
                "atom_ff_type",
                "PSF needs assigned force-field types. Atom names cannot supply them.",
            )
        if not isfinite(atom.mass) or atom.mass < 0:
            incompatible(
                "file:psf", "particle_mass", "PSF requires finite nonnegative masses."
            )
        for token in (atom.name, str(atom.type), atom.residue.name, atom.residue.segid):
            if not token or any(c.isspace() for c in token):
                incompatible(
                    "file:psf",
                    "atom_name",
                    "PSF labels must be nonempty single tokens.",
                )
    with atomic_new_file(output_filename, suffix=".psf") as staged:
        with staged.open("w") as stream:
            PSFFile.write(selected, stream)

    record_projection(item, atoms, "file:psf")
    return output_filename
