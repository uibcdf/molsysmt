from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import NotCompatibleConversionError


def _loaded_system(item):
    """Borrow the resident system for inspection without exporting a second copy."""
    try:
        return item.molsys
    except AttributeError:
        return getattr(item, "_molsys", None)


@arg_digest(form="molsysviewer.View")
def to_molsysmt_MolSys(
    item,
    atom_indices="all",
    structure_indices="all",
    get_missing_bonds=True,
    skip_digestion=False,
):
    """
    Converting from molsysviewer.View to molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        A view with a loaded molecular system.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    get_missing_bonds : object, default=True
        Reserved for compatibility. Only the loaded bonds are returned.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.MolSys
        Independent molecular snapshot. Presentation settings stay in the view.

    Raises
    ------
    NotCompatibleConversionError
        When no molecular system is loaded.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form._graphics import require_axes

    require_axes(atom_indices, structure_indices)
    molsys = _loaded_system(item)
    if molsys is None:
        raise NotCompatibleConversionError(
            "molsysviewer.View",
            "molsysmt.MolSys",
            {"molecular_system"},
            caller="molsysviewer.View.to_molsysmt_MolSys",
            message="Load a molecular system into the view before exporting it.",
        )
    return molsys.extract(
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=True,
        skip_digestion=True,
    )
