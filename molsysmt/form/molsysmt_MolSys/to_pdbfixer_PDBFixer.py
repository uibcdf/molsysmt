import numpy as np
from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all


@arg_digest(form="molsysmt.MolSys")
@dep_digest("pdbfixer")
@dep_digest("openmm")
def to_pdbfixer_PDBFixer(
    item,
    atom_indices="all",
    structure_indices="all",
    pdb_chain_id="chain_name",
    skip_digestion=False,
):
    """
    Converting from molsysmt.MolSys to pdbfixer.PDBFixer.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    pdb_chain_id : object, default='chain_name'
        Select chain_name or chain_id as the PDB chain label.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    pdbfixer.PDBFixer
        PDBFixer pose from the first selected structure. For single-location
        atoms, the source positions replace rounded PDB coordinates after
        checking the parsed inventory and serial order. The PDB reader still
        supplies its own connectivity and alternate-location interpretation.


    .. versionadded:: 1.0.0
    """

    from io import StringIO

    from pdbfixer.pdbfixer import PDBFixer

    from molsysmt._private.smonitor import StructuralInconsistencyError
    from molsysmt._recorda import record_conversion_result

    from .to_string_pdb_text import to_string_pdb_text

    # Use the same projected chemistry for the PDB records and bond recovery.
    if not (is_all(atom_indices) and is_all(structure_indices)):
        item = item.extract(
            atom_indices=atom_indices,
            structure_indices=structure_indices,
            copy_if_all=True,
            skip_digestion=True,
        )
    text = to_string_pdb_text(item, pdb_chain_id=pdb_chain_id, skip_digestion=True)
    with StringIO(text) as handle:
        fixer = PDBFixer(pdbfile=handle)

    atoms = list(fixer.topology.atoms())
    if len(atoms) != item.topology.n_atoms:
        raise StructuralInconsistencyError(
            reason="PDBFixer changed the selected atom count.", caller=__name__
        )
    precision = "pdb_alternate_location"
    if item.structures.alternate_location is None:
        _restore_positions(item, fixer, atoms)
        precision = "native_positions"
    existing = {tuple(sorted((a.index, b.index))) for a, b in fixer.topology.bonds()}
    stored = set()
    if item.chemical_states is not None:
        stored = {
            tuple(sorted((int(b.atom1_index), int(b.atom2_index))))
            for b in item.chemical_states._get_chemical_state_bonds().itertuples(
                index=False
            )
        }
    for i, j in sorted(stored - existing):
        fixer.topology.addBond(atoms[i], atoms[j])
    record_conversion_result(
        "pdbfixer_pose",
        positions=precision,
        n_atoms=len(atoms),
        n_restored_bonds=len(stored - existing),
        n_parser_only_bonds=len(existing - stored),
    )
    return fixer


def _restore_positions(item, fixer, atoms):
    import pandas as pd
    from openmm import unit

    from molsysmt import pyunitwizard as puw
    from molsysmt._private.smonitor import StructuralInconsistencyError

    # The writer numbers the selected atoms from one. The parser can rename
    # atoms, so use serials and the expected PDB rounding error as witnesses.
    xyz = puw.get_value(
        item.structures.get_coordinates(structure_indices=[0]), to_unit="nm"
    )[0]
    parsed = np.asarray(fixer.positions.value_in_unit(unit.nanometer))
    if (
        any(atom.id != str(i) for i, atom in enumerate(atoms, start=1))
        or parsed.shape != xyz.shape
        or not np.allclose(parsed, xyz, rtol=0, atol=5.00001e-5)
    ):
        raise StructuralInconsistencyError(
            reason="PDBFixer positions do not match the selected source atom axis.",
            caller=__name__,
        )
    for atom, label in zip(atoms, item.topology.atoms.atom_id, strict=True):
        if not pd.isna(label):
            atom.id = str(label)
    fixer.positions = unit.Quantity(
        np.array(xyz, copy=True, dtype=float), unit.nanometer
    )
