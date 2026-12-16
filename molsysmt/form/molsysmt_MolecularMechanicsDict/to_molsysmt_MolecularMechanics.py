from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MolecularMechanicsDict")
def to_molsysmt_MolecularMechanics(item, atom_indices="all", skip_digestion=False):
    """
    Converting from molsysmt.MolecularMechanicsDict to molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    atom_indices : str, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.MolecularMechanics
        Resulting object in molsysmt.MolecularMechanics form.

    .. versionadded:: 1.0.0
    """

    from molsysmt._private.mechanics_parameters import ATOM_UNITS, SETTING_UNITS
    from molsysmt.native import MolecularMechanics
    from molsysmt.native.molecular_mechanics import _normalize_parameter
    from molsysmt.native.molecular_mechanics_dict import (
        MolecularMechanicsDict,
        _decode_mechanics,
    )

    from .extract import extract

    if isinstance(item, MolecularMechanicsDict):
        from molsysmt.form.molsysmt_MolecularMechanics.extract import (
            extract as extract_native,
        )
        from molsysmt.form.molsysmt_MolecularMechanics.to_molsysmt_MolecularMechanicsDict import (
            _record_projection,
        )

        native = _decode_mechanics(item)
        selected = extract_native(
            native, atom_indices=atom_indices, copy_if_all=False, skip_digestion=True
        )
        _record_projection(native, selected)
        return selected

    parameters = extract(item, atom_indices=atom_indices, skip_digestion=True)
    # Preserve provider-specific labels. Physical values and atom vectors
    # share the same unit and positional checks as native updates.
    for name, value in parameters.items():
        if name in ATOM_UNITS or name in SETTING_UNITS:
            parameters[name] = _normalize_parameter(
                name, value, None, "molsysmt.convert"
            )
    return MolecularMechanics(**parameters)
