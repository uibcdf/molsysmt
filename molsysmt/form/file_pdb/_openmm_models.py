"""Read corresponding PDB models through OpenMM."""

from io import StringIO

from molsysmt._private.smonitor import NotImplementedMethodError
from molsysmt._private.variables import is_all

from ._model_records import checked_records, record_projection


def openmm_records(lines):
    """Keep source rows intact and omit a wholly blank cell only for OpenMM."""
    for line in lines:
        if line.startswith("CRYST1"):
            from molsysmt._recorda import record_conversion_result
            from molsysmt.native._pdb_file_handler_content import _cryst1_cell

            if _cryst1_cell(line) is None:
                record_conversion_result(
                    "pdb_cell",
                    record="CRYST1",
                    status="blank",
                    scope="source_models_before_selection",
                )
                continue
        yield line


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
    with StringIO(item) if text else open(item) as handle:
        reader = PDBFile(openmm_records(checked_records(handle)))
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


def read_pdbfixer(item, atom_indices, structure_indices, caller, *, text=False):
    """Read one model with its original headers and CONECT serials before subsetting."""
    from pdbfixer.pdbfixer import PDBFixer

    from molsysmt._private.smonitor import ArgumentError

    from ..pdbfixer_PDBFixer.extract import extract as extract_pdbfixer_PDBFixer

    if is_all(structure_indices):
        model = 0
    elif structure_indices is not None and len(structure_indices) == 1:
        from numbers import Integral

        if not isinstance(structure_indices[0], Integral) or structure_indices[0] < 0:
            raise ArgumentError(
                "structure_indices",
                value=structure_indices,
                caller=caller,
            )
        model = int(structure_indices[0])
    else:
        raise NotImplementedMethodError(
            method="representing zero or multiple structures in a PDBFixer object",
            caller=caller,
        )
    with StringIO(item) if text else open(item) as handle:
        fixer = PDBFixer(
            pdbfile=openmm_records(checked_records(handle, only_model=model))
        )
    if not text:
        fixer.source = item
    result = extract_pdbfixer_PDBFixer(
        fixer,
        atom_indices=atom_indices,
        copy_if_all=False,
        skip_digestion=True,
    )
    record_projection(
        "pdbfixer.PDBFixer",
        [model],
        connectivity_policy="openmm_pdb_reader",
        source_bond_count=fixer.topology.getNumBonds(),
        source_n_sequences=len(fixer.sequences),
        source_n_modified_residues=len(fixer.modifiedResidues),
        n_sequences=len(result.sequences),
        n_modified_residues=len(result.modifiedResidues),
    )
    return result
