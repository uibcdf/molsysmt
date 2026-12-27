from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.mdcrd import DIGEST_OPTIONS


@arg_digest(form="file:mdcrd", **DIGEST_OPTIONS)
def to_molsysmt_MDCRDFileHandler(
    item,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
    *,
    n_atoms,
    box_shape,
):
    """Binding an AMBER MDCRD to its explicit record layout.

    Parameters
    ----------
    item : file:mdcrd
        Uncompressed AMBER coordinate trajectory with a title line.
    atom_indices : array-like of int or str, default='all'
        Only the complete atom axis is valid for a reader.
    structure_indices : array-like of int or str, default='all'
        Only the complete structure axis is valid for a reader.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.
    n_atoms : int
        Particle count per structure, from the matching topology.
    box_shape : {'none', 'orthorhombic'}
        Use 'none' for coordinates alone or 'orthorhombic' for three box
        lengths with independently confirmed right angles.

    Returns
    -------
    molsysmt.MDCRDFileHandler
        Read-only layout attached to the source file.

    .. versionadded:: 1.0.0
    """
    from molsysmt._recorda import record_conversion_result
    from molsysmt.form._whole_reader import require_whole_reader
    from molsysmt.native.mdcrd_file_handler import MDCRDFileHandler

    require_whole_reader(
        atom_indices,
        structure_indices,
        method="file:mdcrd to molsysmt.MDCRDFileHandler",
    )
    result = MDCRDFileHandler(item, n_atoms=n_atoms, box_shape=box_shape)
    record_conversion_result(
        "amber_mdcrd",
        n_atoms=result.n_atoms,
        n_structures=len(result),
        box_shape=result.box_shape,
        layout_source="caller",
        source_unit="angstrom",
        title_omitted=False,
    )
    return result
