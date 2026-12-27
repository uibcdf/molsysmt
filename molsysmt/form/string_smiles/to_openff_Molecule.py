from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:smiles")
@dep_digest("openff.toolkit")
def to_openff_Molecule(item, skip_digestion=False, *, atom_indices="all"):
    """
    Converting from string:smiles to openff.Molecule.


    Parameters
    ----------
    item : molecular system
        Argument item.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Positions of written atoms, including explicit hydrogens. A graph
        subset uses RDKit and may change implicit hydrogen counts.

    Returns
    -------
    openff.Molecule
        Graph with implicit hydrogens expanded into atoms.

    Raises
    ------
    NotCompatibleConversionError
        If a retained atom carries an isotope label.


    .. versionadded:: 1.0.0
    """

    from openff.toolkit.topology import Molecule

    from molsysmt._private.smonitor import NotCompatibleConversionError
    from molsysmt._private.variables import is_all
    from molsysmt._recorda import record_conversion_result
    from molsysmt.form._smiles import has_isotope

    if is_all(atom_indices):
        graph = None
        isotope = has_isotope(item)
    else:
        from .to_rdkit_Mol import to_rdkit_Mol

        graph = to_rdkit_Mol(item, atom_indices=atom_indices, skip_digestion=True)
        isotope = any(atom.GetIsotope() for atom in graph.GetAtoms())
    if isotope:
        raise NotCompatibleConversionError(
            "string:smiles",
            "openff.Molecule",
            {"isotope"},
            caller=to_openff_Molecule,
            message="OpenFF cannot preserve the selected SMILES isotope labels.",
        )
    if graph is not None:
        from molsysmt.form.rdkit_Mol.to_openff_Molecule import (
            to_openff_Molecule as convert_graph,
        )

        return convert_graph(graph, skip_digestion=True)

    result = Molecule.from_smiles(item.removeprefix("smiles:"))
    record_conversion_result(
        "openff_molecule",
        engine="openff.Molecule.from_smiles",
        n_atoms=result.n_atoms,
        n_mapped_atoms=len(result.properties.get("atom_map", {})),
    )
    return result
