from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@dep_digest("yaml")
@arg_digest(form="molsysmt.TopologyDict")
def to_file_topology_yaml(
    item, output_filename, skip_digestion=False, *, atom_indices="all"
):
    """
    Converting from molsysmt.TopologyDict to file:topology_yaml.


    Parameters
    ----------
    item : molecular system
        Argument item.
    output_filename : str or pathlib.Path
        Output file path for serialization.
    atom_indices : str or array-like of int, default='all'
        Atom positions to keep in canonical source order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    file:topology_yaml
        Resulting object in file:topology_yaml form.


    .. versionadded:: 1.0.0
    """
    from molsysmt._private.yaml_reader import write_document

    from .extract import extract

    selected = extract(
        item, atom_indices=atom_indices, copy_if_all=False, skip_digestion=True
    )
    data = selected.to_dict(copy=False)
    return write_document(data, output_filename)
