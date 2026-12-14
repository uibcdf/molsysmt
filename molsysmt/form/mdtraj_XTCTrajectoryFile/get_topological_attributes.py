import types

from molsysmt._private.argdigest import arg_digest

form = "mdtraj.XTCTrajectoryFile"


@arg_digest(form=form)
def get_n_atoms_from_system(item, skip_digestion=False):
    """
    Getting n atoms from system in form mdtraj.XTCTrajectoryFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form._mdtraj_trajectory import borrowed_reader

    with borrowed_reader(item, format_name="xtc"):
        item.seek(0)
        coordinates = item.read(n_frames=1)[0]
    return coordinates.shape[1]


# List of functions to be imported
__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
