from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@dep_digest("yaml")
@arg_digest(form="file:topology_yaml")
def to_file_topology_yaml(
    item, output_filename, skip_digestion=False, *, atom_indices="all"
):
    """
    Converting from file:topology_yaml to file:topology_yaml.


    Parameters
    ----------
    item : molecular system
        Argument item.
    output_filename : str or pathlib.Path
        Destination for a byte copy of the complete document or a new
        serialization of the selected data.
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
    from molsysmt._private.variables import is_all
    from molsysmt._private.yaml_reader import copy_document
    from molsysmt.form.molsysmt_TopologyDict.to_file_topology_yaml import (
        to_file_topology_yaml as write,
    )

    from .to_molsysmt_TopologyDict import to_molsysmt_TopologyDict

    if is_all(atom_indices):
        return copy_document(item, output_filename)
    selected = to_molsysmt_TopologyDict(
        item, atom_indices=atom_indices, skip_digestion=True
    )
    return write(selected, output_filename=output_filename, skip_digestion=True)
