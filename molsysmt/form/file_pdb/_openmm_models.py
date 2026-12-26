"""Read corresponding PDB models through OpenMM."""

from molsysmt._private.smonitor import NotImplementedMethodError
from molsysmt._private.variables import is_all

from ._model_records import checked_records, record_projection


def read_openmm(
    item, atom_indices, structure_indices, caller, *, single=False, text=False
):
    """Read the original ensemble and resolve its two axes before projection."""
    from openmm.app import PDBFile

    from molsysmt.basic._index_validation import validate_structure_indices
    from molsysmt.form.openmm_Topology._selection import retained_atoms

    if structure_indices is None:
        raise NotImplementedMethodError(
            method="reading a coordinate model with structure_indices=None",
            caller=caller,
        )
    from io import StringIO

    with StringIO(item) if text else open(item) as handle:
        reader = PDBFile(checked_records(handle))
    rows = validate_structure_indices(
        reader, structure_indices, caller, count_getter=lambda _: reader.getNumFrames()
    )
    if single:
        rows = [0] if is_all(rows) else rows[:1]
    atoms = retained_atoms(reader, atom_indices, caller)
    record_projection(
        "openmm.PDBFile",
        rows,
        connectivity_policy="openmm_pdb_reader",
        source_bond_count=reader.topology.getNumBonds(),
    )
    return reader, atoms, rows
