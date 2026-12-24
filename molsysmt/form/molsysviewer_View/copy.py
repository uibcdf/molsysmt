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

    from molsysmt.basic import convert
    from molsysmt.basic import copy as molsys_copy
    from molsysmt.form.molsysmt_MolSys.to_molsysmt_MolSys import to_molsysmt_MolSys

    tmp_item = to_molsysmt_MolSys(item, skip_digestion=True)
    if tmp_item is None:
        return None

    tmp_item = molsys_copy(tmp_item, skip_digestion=True)
    return convert(tmp_item, to_form="molsysviewer.View", skip_digestion=True)
