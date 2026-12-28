from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all


@arg_digest(form="molsysmt.MolSys")
def to_molsysviewer_View(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from molsysmt.MolSys to molsysviewer.View.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysviewer.View
        Resulting object in molsysviewer.View form.


    .. versionadded:: 1.0.0
    """

    from molsysviewer import View

    from molsysmt.basic import extract
    from molsysmt.form._graphics import require_axes

    require_axes(atom_indices, structure_indices)
    if not (is_all(atom_indices) and is_all(structure_indices)):
        tmp_item = extract(
            item,
            selection=atom_indices,
            structure_indices=structure_indices,
            skip_digestion=True,
        )
    else:
        tmp_item = item

    view = View()
    try:
        view.load(tmp_item, selection="all", structure_indices="all", syntax="MolSysMT")
    except Exception:
        view.close()
        raise

    return view
