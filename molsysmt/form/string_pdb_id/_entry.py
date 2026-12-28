"""Shared boundaries for whole PDB entries and their selected projections."""

from molsysmt._private.variables import is_all


def require_whole_entry(atom_indices, structure_indices):
    if not (is_all(atom_indices) and is_all(structure_indices)):
        from molsysmt._private.smonitor import NotImplementedMethodError

        raise NotImplementedMethodError(
            method="string:pdb_id",
            message="This target represents the entire PDB entry. Convert to MolSys to select a subset.",
        )


def accession(item):
    """Resolve the legacy accession, including its zero-padded PDB_ spelling."""
    from . import _extract_pdb_id

    value = _extract_pdb_id(item)
    return value[4:] if len(value) == 8 and value.startswith("0000") else value


def download_entry(
    item, extension, download, output_filename, atom_indices, structure_indices
):
    """Let the file provider publish a complete download in its own staging area."""
    from molsysmt._recorda import record_conversion_result

    require_whole_entry(atom_indices, structure_indices)
    code = accession(item)
    if output_filename is None:
        output_filename = f"{code}.{extension}"
    path = download(code, output_filename=output_filename)
    record_conversion_result("pdb_entry", accession=code, format=extension)
    return path


def container(item):
    from .to_mmcif_PdbxContainers_DataContainer import (
        to_mmcif_PdbxContainers_DataContainer,
    )

    return to_mmcif_PdbxContainers_DataContainer(
        item, copy_if_all=False, skip_digestion=True
    )


def native(item):
    """Share only the private getter projection, never an exported MolSys."""
    from molsysmt._private.query_readers import read_input

    return read_input(item, project)


def project(item, atom_indices="all", structure_indices="all", get_missing_bonds=True):
    from molsysmt.form.mmcif_PdbxContainers_DataContainer._model_axis import (
        project_ensemble,
    )

    return project_ensemble(
        container(item),
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        get_missing_bonds=get_missing_bonds,
    )
