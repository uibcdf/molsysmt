from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.mdcrd import DIGEST_OPTIONS


@arg_digest(form="file:mdcrd", **DIGEST_OPTIONS)
def to_molsysmt_Structures(
    item,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
    *,
    n_atoms,
    box_shape,
):
    """Reading an AMBER MDCRD with its explicit record layout.

    Parameters
    ----------
    item : file:mdcrd
        Uncompressed AMBER coordinate trajectory with a title line.
    atom_indices : array-like of int or str, default='all'
        Particle positions in request order.
    structure_indices : array-like of int or str, default='all'
        Record positions in request order.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.
    n_atoms : int
        Particle count per structure, from the matching topology.
    box_shape : {'none', 'orthorhombic'}
        Use 'none' for coordinates alone or 'orthorhombic' for three box
        lengths with independently confirmed right angles.

    Returns
    -------
    molsysmt.Structures
        Independent positions and optional box vectors, in nm by default.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_MDCRDFileHandler.to_molsysmt_Structures import (
        to_molsysmt_Structures as read,
    )
    from molsysmt.native.mdcrd_file_handler import MDCRDFileHandler

    reader = MDCRDFileHandler(item, n_atoms=n_atoms, box_shape=box_shape)
    return read(reader, atom_indices, structure_indices, skip_digestion=True)
