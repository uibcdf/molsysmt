from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MolSys")
def to_molsysmt_MolecularMechanicsDict(
    item, atom_indices="all", skip_digestion=False, *, format_version=None
):
    """
    Converting from molsysmt.MolSys to molsysmt.MolecularMechanicsDict.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom positions to retain in native inventory order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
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

    from molsysmt.form.molsysmt_MolecularMechanics.to_molsysmt_MolecularMechanicsDict import (
        _flat_dictionary,
        _record_projection,
    )
    from molsysmt.native.molecular_mechanics_dict import (
        _encode_mechanics,
        _validate_version,
    )

    from .to_molsysmt_MolecularMechanics import to_molsysmt_MolecularMechanics

    _validate_version(format_version)
    selected = to_molsysmt_MolecularMechanics(
        item, atom_indices=atom_indices, skip_digestion=True
    )
    output = (
        _encode_mechanics(selected)
        if format_version is not None
        else _flat_dictionary(selected, "all")
    )
    _record_projection(
        item.molecular_mechanics, selected if format_version is not None else None
    )
    return output
