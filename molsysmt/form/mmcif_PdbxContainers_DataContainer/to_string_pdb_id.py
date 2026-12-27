from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mmcif.PdbxContainers.DataContainer")
def to_string_pdb_id(item, skip_digestion=False):
    """
    Converting from mmcif.PdbxContainers.DataContainer to string:pdb_id.


    Parameters
    ----------
    item : mmcif.PdbxContainers.DataContainer
        Parsed categories for one deposited entry.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    string:pdb_id
        The deposited PDB identifier from the single _entry.id row.

    Raises
    ------
    FormatError
        If the block does not identify exactly one valid PDB entry.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.smonitor import FormatError
    from molsysmt.form.string_pdb_id.is_form import is_form

    entry = item.getObj("entry")
    if (
        entry is not None
        and entry.getRowCount() == 1
        and "id" in entry.getAttributeList()
    ):
        value = entry.getValue("id")
        if is_form(value):
            return value
    raise FormatError(
        reason="Expected one PDB identifier in _entry.id.", caller=__name__
    )
