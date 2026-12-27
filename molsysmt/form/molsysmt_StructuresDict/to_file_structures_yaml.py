from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@dep_digest("yaml")
@arg_digest(form="molsysmt.StructuresDict")
def to_file_structures_yaml(
    item,
    output_filename,
    skip_digestion=False,
    *,
    atom_indices="all",
    structure_indices="all",
):
    """
    Converting from molsysmt.StructuresDict to file:structures_yaml.


    Parameters
    ----------
    item : molecular system
        Argument item.
    output_filename : str or pathlib.Path
        Output file path for serialization.
    atom_indices : str or array-like of int, default='all'
        Atom positions to keep in request order.
    structure_indices : str or array-like of int, default='all'
        Structure positions in request order, including repetitions.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    file:structures_yaml
        Resulting object in file:structures_yaml form.

    Raises
    ------
    FormatError
        If a physical field lacks compatible units or sparse alternate-site
        indices, fields or shapes are invalid.

    Notes
    -----
    Writing schema 0.2 with verified PyUnitWizard quantity records, including
    sparse alternate coordinates and B factors. Atom keys are local integer
    indices. The reader retains support for schema 0.1 canonical units.

    Examples
    --------
    >>> import tempfile
    >>> from pathlib import Path
    >>> import numpy as np
    >>> import molsysmt as msm
    >>> molsys = {'coordinates': msm.pyunitwizard.quantity(np.zeros((1, 1, 3)), 'nm')}
    >>> with tempfile.TemporaryDirectory() as directory:
    ...     filename = to_file_structures_yaml(molsys, str(Path(directory) / 'example.yaml'))
    ...     restored = msm.convert(filename, to_form='molsysmt.StructuresDict')
    ...     restored['coordinates'].shape
    (1, 1, 3)

    .. versionadded:: 1.0.0
    """
    from molsysmt._private.yaml_reader import write_document

    from .extract import extract

    selected = extract(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=False,
        skip_digestion=True,
    )
    from molsysmt.form._structures_yaml import encode_structures

    data = encode_structures(selected)
    return write_document(data, output_filename)
