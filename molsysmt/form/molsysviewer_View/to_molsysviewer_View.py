from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all


@arg_digest(form="molsysviewer.View")
def to_molsysviewer_View(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from molsysviewer.View to molsysviewer.View.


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
    from molsysmt.form.molsysmt_MolSys.to_molsysmt_MolSys import to_molsysmt_MolSys

    if is_all(atom_indices) and is_all(structure_indices):
        return item

    tmp_item = to_molsysmt_MolSys(item, skip_digestion=True)
    if tmp_item is None:
        return None

    tmp_item = extract(
        tmp_item,
        selection=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )

    view = View()
    view.load(tmp_item, selection="all", structure_indices="all", syntax="MolSysMT")

    return view
