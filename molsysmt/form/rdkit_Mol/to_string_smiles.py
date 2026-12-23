from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="rdkit.Mol")
@dep_digest("rdkit")
def to_string_smiles(item, skip_digestion=False, *, atom_indices="all"):
    """
    Converting from rdkit.Mol to string:smiles.


    Parameters
    ----------
    item : molecular system
        Argument item.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Unique positions of the atoms to serialize as a graph.

    Returns
    -------
    string:smiles
        Resulting object in string:smiles form.


    .. versionadded:: 1.0.0
    """

    from rdkit import Chem

    selected = _graph_for_smiles(item, atom_indices)
    result = Chem.MolToSmiles(selected)
    _record_smiles_projection(
        selected, item.GetNumConformers(), "rdkit.Chem.MolToSmiles"
    )
    return "smiles:" + result


def _graph_for_smiles(item, atom_indices):
    """Materialize the selected graph privately before serialization."""
    from molsysmt._private.smonitor import ArgumentError

    from .extract import extract

    selected = extract(
        item, atom_indices=atom_indices, structure_indices=[], skip_digestion=True
    )
    if selected.GetNumAtoms() == 0:
        raise ArgumentError(
            "atom_indices",
            caller=to_string_smiles,
            message="SMILES requires at least one selected atom.",
        )
    return selected


def _record_smiles_projection(graph, n_source_conformers, engine):
    from molsysmt._recorda import captures_outputs, record_conversion_result

    if captures_outputs():
        record_conversion_result(
            "smiles_projection",
            engine=engine,
            n_atoms=graph.GetNumAtoms(),
            n_atom_map_numbers=sum(
                bool(atom.GetAtomMapNum()) for atom in graph.GetAtoms()
            ),
            n_source_conformers=n_source_conformers,
        )
