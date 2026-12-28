import numpy as np

from molsysmt._private.smonitor import ArgumentError

from ...variables import is_all


def digest_atom_indices(atom_indices, caller=None, native_molecule_membership=False):
    """Checks if atom_indices has the expected type and value.

    Parameters
    ----------
    indices : str or int or list or tuple or range.
        The indices

    caller: str, optional
        Name of the function or method that is being digested.
        For debugging purposes.

    Returns
    -------
    str or ndarray or None
        Either None, 'all' or an numpy array of integers with the indices.

    Raises
    -------
    ArgumentError
        If the given indices are not of the correct type.
    """

    if native_molecule_membership:
        from ._correspondence_axes import flat_axis

        return flat_axis(atom_indices, "atom_indices", caller)

    if caller == "molsysmt.basic.permute_atoms.permute_atoms":
        from ._correspondence_axes import flat_axis

        output = flat_axis(atom_indices, "atom_indices", caller)
        if output is None or isinstance(output, str) or np.ndim(atom_indices) != 1:
            raise ArgumentError("atom_indices", caller=caller)
        return output

    from ._correspondence_axes import (
        GRAPHICS_CALLERS,
        NATIVE_XYZ_CALLERS,
        SEQUENCE_CALLERS,
        flat_axis,
    )

    if caller in SEQUENCE_CALLERS or caller in {
        *GRAPHICS_CALLERS,
        *NATIVE_XYZ_CALLERS,
        "molsysmt.form.openmm_Topology.to_pdbfixer_PDBFixer.to_pdbfixer_PDBFixer",
        "molsysmt.form.openmm_Modeller.to_pdbfixer_PDBFixer.to_pdbfixer_PDBFixer",
    }:
        return flat_axis(atom_indices, "atom_indices", caller)

    if atom_indices is None:
        return None
    elif is_all(atom_indices):
        return "all"
    elif isinstance(atom_indices, (int, np.int64, np.int32)):
        return np.array([atom_indices], dtype="int64")
    elif isinstance(atom_indices, (np.ndarray, list, tuple, range)):
        if all(isinstance(ii, (int, np.int64, np.int32)) for ii in atom_indices):
            return np.array(atom_indices, dtype="int64")
        else:
            return [digest_atom_indices(ii) for ii in atom_indices]

    raise ArgumentError("atom_indices", caller=caller, message=None)
