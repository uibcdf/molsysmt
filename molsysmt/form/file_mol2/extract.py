from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import NotImplementedMethodError
from molsysmt._private.variables import is_all


@arg_digest(form="file:mol2")
def extract(
    item,
    atom_indices="all",
    structure_indices="all",
    output_filename=None,
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Copying or borrowing an entire MOL2 file without parsing it.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' is supported for a byte-preserving file copy.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' is supported for a byte-preserving file copy.
    output_filename : str or pathlib.Path, default=None
        Output file path for serialization.
    copy_if_all : bool, default=True
        Create an independent session file when no destination is supplied.
        False returns the source path when the destination is absent or
        repeats the source path exactly. A distinct destination gets a copy.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    file:mol2
        Resulting object in file:mol2 form.


    .. versionadded:: 1.0.0
    """

    if not (is_all(atom_indices) and is_all(structure_indices)):
        raise NotImplementedMethodError(
            method="serializing a MOL2 subset",
            message="Convert to parmed.Structure and export one selected structure to a new MOL2 file.",
        )
    if not copy_if_all and (
        output_filename is None or str(output_filename) == str(item)
    ):
        return item
    from .copy import copy

    return copy(item, output_filename=output_filename, skip_digestion=True)
