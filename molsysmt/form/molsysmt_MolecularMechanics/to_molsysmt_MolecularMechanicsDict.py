from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MolecularMechanics")
def to_molsysmt_MolecularMechanicsDict(item, atom_indices="all", skip_digestion=False):
    """
    Converting from molsysmt.MolecularMechanics to molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
    atom_indices : str, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.MolecularMechanicsDict
        Detached settings and atom vectors. Named assignment reports stay with the native source.

    .. versionadded:: 1.0.0
    """

    from molsysmt._private.mechanics_parameters import ATOM_UNITS
    from molsysmt._recorda import record_conversion_result
    from molsysmt.form.molsysmt_MolecularMechanicsDict.extract import extract

    parameters = item.to_dict()
    # Native getters return None for an entirely missing column. Keep its
    # declared atom axis when projecting the stored table.
    if item.atoms_ff is not None:
        for name in ATOM_UNITS:
            if parameters[name] is None and name in item.atoms_ff:
                parameters[name] = item.atoms_ff[name].to_numpy(dtype=object)
    output = extract(parameters, atom_indices=atom_indices, skip_digestion=True)
    record_conversion_result(
        "mechanics_projection",
        omitted_parameter_sets=item.n_parameter_sets,
        omitted_reports=[
            name
            for name in ("partial_charge_assignment", "atom_type_assignment")
            if getattr(item, name) is not None
        ],
    )
    return output
