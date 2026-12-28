from os import remove
from os.path import exists

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.files_and_directories import temp_filename


@arg_digest(form="string:pdb_id")
def to_mmcif_PdbxContainers_DataContainer(
    item,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
    *,
    copy_if_all=True,
):
    """
    Converting from string:pdb_id to mmcif.PdbxContainers.DataContainer.


    Parameters
    ----------
    item : str
        PDB accession such as ``1VII`` or ``pdb_id:1VII``.
    atom_indices : str, default='all'
        Only the full atom inventory can be represented.
    structure_indices : str, default='all'
        Only the complete set of deposited models can be represented.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    copy_if_all : bool, default=True
        Return an independent container. Internal projections can borrow
        the parsed document for the lifetime of the caller's query.

    Returns
    -------
    mmcif.PdbxContainers.DataContainer
        Complete deposition from the first readable response in the order
        BinaryCIF.gz, BinaryCIF, CIF.gz, CIF.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.query_readers import read_input
    from molsysmt._recorda import record_conversion_result

    from .._structure_entry import require_whole_entry

    require_whole_entry(atom_indices, structure_indices, form="string:pdb_id")
    document, source = read_input(item, _read_container)
    record_conversion_result("pdb_entry", **source)
    if copy_if_all:
        from copy import deepcopy

        return deepcopy(document)
    return document


def _read_container(item):
    from hashlib import file_digest

    from molsysmt._recorda import captures_outputs
    from molsysmt.form.file_bcif.to_mmcif_PdbxContainers_DataContainer import (
        to_mmcif_PdbxContainers_DataContainer as file_bcif_to_mmcif_PdbxContainers_DataContainer,
    )
    from molsysmt.form.file_bcif_gz.to_mmcif_PdbxContainers_DataContainer import (
        to_mmcif_PdbxContainers_DataContainer as file_bcif_gz_to_mmcif_PdbxContainers_DataContainer,
    )
    from molsysmt.form.file_cif.to_mmcif_PdbxContainers_DataContainer import (
        to_mmcif_PdbxContainers_DataContainer as file_cif_to_mmcif_PdbxContainers_DataContainer,
    )
    from molsysmt.form.file_cif_gz.to_mmcif_PdbxContainers_DataContainer import (
        to_mmcif_PdbxContainers_DataContainer as file_cif_gz_to_mmcif_PdbxContainers_DataContainer,
    )

    from ._entry import accession
    from .to_file_bcif import to_file_bcif
    from .to_file_bcif_gz import to_file_bcif_gz
    from .to_file_cif import to_file_cif
    from .to_file_cif_gz import to_file_cif_gz

    strategies = [
        (
            "bcif.gz",
            "bcif.gz",
            to_file_bcif_gz,
            file_bcif_gz_to_mmcif_PdbxContainers_DataContainer,
        ),
        ("bcif", "bcif", to_file_bcif, file_bcif_to_mmcif_PdbxContainers_DataContainer),
        (
            "cif.gz",
            "cif.gz",
            to_file_cif_gz,
            file_cif_gz_to_mmcif_PdbxContainers_DataContainer,
        ),
        ("cif", "cif", to_file_cif, file_cif_to_mmcif_PdbxContainers_DataContainer),
    ]

    errors = []

    for format_name, extension, downloader, converter in strategies:
        output_filename = temp_filename(extension=extension)
        try:
            tmp_item = downloader(
                item, output_filename=output_filename, skip_digestion=True
            )
            document = converter(tmp_item, skip_digestion=True)
            source = {
                "accession": accession(item),
                "format": format_name,
                "failed_formats": [name for name, _ in errors],
            }
            if captures_outputs():
                with open(tmp_item, "rb") as stream:
                    source["sha256"] = file_digest(stream, "sha256").hexdigest()
            return document, source
        except Exception as exc:
            errors.append((format_name, exc))
        finally:
            if exists(output_filename):
                remove(output_filename)

    details = "; ".join(
        f"{format_name}: {type(exc).__name__}: {exc}" for format_name, exc in errors
    )
    raise RuntimeError(
        f"Unable to convert PDB ID '{item}' to mmcif.PdbxContainers.DataContainer. "
        f"Attempted formats: bcif.gz, bcif, cif.gz, cif. Causes: {details}"
    ) from errors[-1][1]
