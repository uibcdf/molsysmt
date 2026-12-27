from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all


@arg_digest(form="file:xyz")
def extract(
    item,
    atom_indices="all",
    structure_indices="all",
    output_filename=None,
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Extracting a subset of elements or structures from form file:xyz.


    Parameters
    ----------
    item : molecular system
        ASCII dump with counts followed by one xyz triplet in nm per line.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom positions in request order, including repetitions.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    output_filename : str or pathlib.Path, default=None
        Destination for an independent file. None creates a session-owned
        temporary copy for whole-file extraction; supported subset writers
        follow the same independent-output policy.
    copy_if_all : bool, default=True
        Whether to copy a complete selection. False permits returning the
        source when no distinct destination is requested. A distinct explicit
        destination is honored regardless of this flag.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    file:xyz
        A path to an independent copy or a selected coordinate stream in nm.


    Raises
    ------
    ArgumentError
        If a requested copy destination aliases the source or names a directory.


    .. versionadded:: 1.0.0
    """

    import numpy as np

    from molsysmt._private.files_and_directories import copy_file, file_copy_destination
    from molsysmt.form._coordinate_files import read_text, record_document

    caller = "molsysmt.form.file_xyz.extract"
    if is_all(atom_indices) and is_all(structure_indices):
        if not copy_if_all and (
            output_filename is None or str(output_filename) == str(item)
        ):
            record_document("reuse")
            return item
        destination = copy_file(item, output_filename, caller=caller)
        record_document("byte_copy")
        return destination
    with file_copy_destination(item, output_filename, caller=caller) as destination:
        coords = read_text(item, atom_indices, structure_indices)
        with open(destination, "w", encoding="ascii") as stream:
            stream.write(f"{coords.shape[0]} {coords.shape[1]}\n")
            np.savetxt(stream, coords.reshape(-1, 3), fmt="%.17g")
        record_document("serialize", shape=coords.shape)
        return destination
