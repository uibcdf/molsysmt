from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.Topology")
def to_file_topology_yaml(
    item, output_filename, skip_digestion=False, *, atom_indices="all"
):
    """
    Converting from molsysmt.Topology to file:topology_yaml.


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

    from molsysmt.form.molsysmt_TopologyDict.to_file_topology_yaml import (
        to_file_topology_yaml as dict_to_file,
    )

    from .to_molsysmt_TopologyDict import to_molsysmt_TopologyDict

    tmp_item = to_molsysmt_TopologyDict(
        item, atom_indices=atom_indices, skip_digestion=True
    )
    return dict_to_file(tmp_item, output_filename=output_filename, skip_digestion=True)
