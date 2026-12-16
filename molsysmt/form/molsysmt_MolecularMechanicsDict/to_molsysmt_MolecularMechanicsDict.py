from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MolecularMechanicsDict")
def to_molsysmt_MolecularMechanicsDict(
    item,
    copy_if_all=True,
    skip_digestion=False,
    *,
    atom_indices="all",
    format_version=None,
):
    """
    Converting from molsysmt.MolecularMechanicsDict to molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    copy_if_all : bool, default=True
        Return an independent copy of a full input. False permits sharing it.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    atom_indices : int, list, tuple or numpy.ndarray, default='all'
        Atom positions in output order. A selection owns independent values.
    format_version : str or None, default=None
        Use "1.0" for typed columns, particles, named reports and saved sets.
        By default preserve the dictionary representation of an existing
        dictionary or export working values to a flat dictionary.

    Returns
    -------
    molsysmt.MolecularMechanicsDict
        Resulting object in molsysmt.MolecularMechanicsDict form.

    .. versionadded:: 1.0.0
    """

    from molsysmt.native.molecular_mechanics_dict import (
        _encode_mechanics,
        _validate_version,
    )

    from .extract import extract

    _validate_version(format_version)
    if type(item) is dict and format_version is not None:
        from molsysmt.form.molsysmt_MolecularMechanics.to_molsysmt_MolecularMechanicsDict import (
            _record_projection,
        )

        from .to_molsysmt_MolecularMechanics import to_molsysmt_MolecularMechanics

        native = to_molsysmt_MolecularMechanics(
            item, atom_indices=atom_indices, skip_digestion=True
        )
        output = _encode_mechanics(native)
        _record_projection(native, native)
        return output
    return extract(
        item, atom_indices=atom_indices, copy_if_all=copy_if_all, skip_digestion=True
    )
