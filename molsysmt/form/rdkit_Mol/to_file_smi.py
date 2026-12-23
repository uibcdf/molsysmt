from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError


@arg_digest(form="rdkit.Mol")
@dep_digest("rdkit")
def to_file_smi(
    item, output_filename=None, skip_digestion=False, *, atom_indices="all"
):
    """
    Converting from rdkit.Mol to file:smi.


    Parameters
    ----------
    item : molecular system
        Argument item.
    output_filename : str or pathlib.Path, default=None
        Output file path for serialization.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Unique positions of the atoms to serialize as a graph.

    Returns
    -------
    file:smi
        Resulting object in file:smi form.


    .. versionadded:: 1.0.0
    """

    if output_filename is None:
        raise ArgumentError(
            argument="output_filename",
            caller="molsysmt.form.rdkit_Mol.to_file_smi",
            message="output_filename is required to write a file:smi.",
        )

    from rdkit import Chem

    from .to_string_smiles import _graph_for_smiles, _record_smiles_projection

    mols = item if isinstance(item, list) else [item]
    graphs = [_graph_for_smiles(mol, atom_indices) for mol in mols]
    with Chem.SmilesWriter(str(output_filename), includeHeader=False) as writer:
        for mol, graph in zip(mols, graphs, strict=True):
            writer.write(graph)
            _record_smiles_projection(
                graph, mol.GetNumConformers(), "rdkit.Chem.SmilesWriter"
            )

    return output_filename
