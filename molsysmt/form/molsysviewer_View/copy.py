from molsysmt._private.argdigest import arg_digest

form = "molsysviewer.View"


@arg_digest(form=form)
def copy(item, skip_digestion=False):
    """
    Creating a copy of an item of form molsysviewer.View.


    Parameters
    ----------
    item : molecular system
        Argument item.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysviewer.View
        Resulting object in molsysviewer.View form.


    .. versionadded:: 1.0.0
    """

    from ..molsysmt_MolSys.to_molsysviewer_View import to_molsysviewer_View
    from .to_molsysmt_MolSys import to_molsysmt_MolSys

    return to_molsysviewer_View(
        to_molsysmt_MolSys(item, skip_digestion=True), skip_digestion=True
    )
