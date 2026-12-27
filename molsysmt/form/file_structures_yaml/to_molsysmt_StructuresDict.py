from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@dep_digest("yaml")
@arg_digest(form="file:structures_yaml")
def to_molsysmt_StructuresDict(
    item, skip_digestion=False, *, atom_indices="all", structure_indices="all"
):
    """
    Converting from file:structures_yaml to molsysmt.StructuresDict.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : str or array-like of int, default='all'
        Atom positions to keep in request order.
    structure_indices : str or array-like of int, default='all'
        Structure positions in request order, including repetitions.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.StructuresDict
        Resulting object in molsysmt.StructuresDict form.


    Raises
    ------
    FormatError
        If the schema version is unsupported or a quantity record, unit,
        field binding or sparse-site axis is invalid. Legacy alternate
        coordinates and B factors without negotiated units are rejected.

    Notes
    -----
    Schema 0.1 uses its historical canonical units for top-level fields;
    schema 0.2 verifies each quantity record and its expected field and unit.

    .. versionadded:: 1.0.0
    """

    from molsysmt._private.yaml_reader import read_document

    data = read_document(item)

    from molsysmt.form._structures_yaml import decode_structures
    from molsysmt.form.molsysmt_StructuresDict.extract import extract

    source = decode_structures(data)
    return extract(
        source,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=False,
        skip_digestion=True,
    )
