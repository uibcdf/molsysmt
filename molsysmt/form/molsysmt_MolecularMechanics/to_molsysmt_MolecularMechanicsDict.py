from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MolecularMechanics")
def to_molsysmt_MolecularMechanicsDict(
    item, atom_indices="all", skip_digestion=False, *, format_version=None
):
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
    format_version : str or None, default=None
        Use "1.0" for typed columns, particles, named reports and saved sets.
        By default preserve the dictionary representation of an existing
        dictionary or export working values to a flat dictionary.

    Returns
    -------
    molsysmt.MolecularMechanicsDict
        Working values in a flat dictionary or the full typed payload.

    .. versionadded:: 1.0.0
    """

    from molsysmt.native.molecular_mechanics_dict import (
        _encode_mechanics,
        _validate_version,
    )

    from .extract import extract as extract_native

    _validate_version(format_version)
    selected = item
    if format_version is not None:
        selected = extract_native(
            item, atom_indices=atom_indices, copy_if_all=False, skip_digestion=True
        )
        output = _encode_mechanics(selected)
    else:
        output = _flat_dictionary(item, atom_indices)
    _record_projection(item, selected if format_version is not None else None)
    return output


def _flat_dictionary(item, atom_indices):
    from molsysmt._private.mechanics_parameters import ATOM_UNITS
    from molsysmt.form.molsysmt_MolecularMechanicsDict.extract import extract

    parameters = item.to_dict()
    # Native getters return None for an entirely missing column. Keep its
    # declared atom axis when projecting the stored table.
    if item.atoms_ff is not None:
        for name in ATOM_UNITS:
            if parameters[name] is None and name in item.atoms_ff:
                parameters[name] = item.atoms_ff[name].to_numpy(dtype=object)
    return extract(parameters, atom_indices=atom_indices, skip_digestion=True)


def _record_projection(item, retained):
    from molsysmt._recorda import captures_outputs, record_conversion_result

    if not captures_outputs():
        return

    count = retained.n_parameter_sets if retained is not None else 0
    facts = {}
    if item.n_particles is not None:
        from molsysmt.native._particle_parameters import evidence

        facts["source_particles"] = evidence(
            item._particle_parameters, item._atom_count()
        )
        facts["omitted_particles"] = retained is None or retained.n_particles is None
    record_conversion_result(
        "mechanics_projection",
        **facts,
        format_version="1.0" if retained is not None else None,
        n_parameter_sets=count,
        omitted_parameter_sets=item.n_parameter_sets - count,
        omitted_reports=[
            name
            for name in ("partial_charge_assignment", "atom_type_assignment")
            if getattr(item, name) is not None and getattr(retained, name, None) is None
        ],
    )
