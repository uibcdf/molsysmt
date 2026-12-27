import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest


@arg_digest(form="XYZ")
def to_file_xyznpy(
    item,
    atom_indices="all",
    structure_indices="all",
    output_filename=None,
    skip_digestion=False,
):
    """
    Converting from XYZ to file:xyznpy.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom positions in ascending source order, including repetitions.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    output_filename : str or pathlib.Path, default=None
        Output file path for serialization.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    file:xyznpy
        A rank-three array in nm preceded by its shape record.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.variables import is_all
    from molsysmt.form._coordinate_files import record_document, write_binary

    from .get_structural_attributes import get_coordinates_from_atom

    if not is_all(atom_indices):
        atom_indices = np.sort(np.asarray(atom_indices, dtype=int))
    selected = get_coordinates_from_atom(
        item,
        indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    write_binary(output_filename, puw.get_value(selected, to_unit="nm"))
    record_document("serialize", shape=selected.shape, atom_order="source")
    return output_filename
