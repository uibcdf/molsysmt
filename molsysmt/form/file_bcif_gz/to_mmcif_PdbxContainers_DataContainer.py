from os import fspath

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import (
    FormatError,
)


@arg_digest(form="file:bcif.gz")
def to_mmcif_PdbxContainers_DataContainer(
    item, atom_indices="all", skip_digestion=False
):
    """
    Converting from file:bcif.gz to mmcif.PdbxContainers.DataContainer.


    Parameters
    ----------
    item : str or pathlib.Path
        Path to the BinaryCIF file to read.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    mmcif.PdbxContainers.DataContainer
        Resulting object in mmcif.PdbxContainers.DataContainer form.


    .. versionadded:: 1.0.0
    """

    from mmcif.io.BinaryCifReader import BinaryCifReader
    from smonitor.integrations import context_extra, emit_from_catalog

    from molsysmt._private.smonitor import CATALOG

    binary_cif_reader = BinaryCifReader()
    containers = binary_cif_reader.deserialize(fspath(item))

    if len(containers) > 1:
        emit_from_catalog(
            CATALOG["warnings"]["MultiContainerWarning"],
            extra=context_extra(
                caller="molsysmt.form.file_bcif_gz.to_mmcif_PdbxContainers_DataContainer",
                operation="parse",
                extra={"format": "BCIF_GZ"},
            ),
        )

    if len(containers) == 0:
        raise FormatError(
            "PDB ID has no DataContainer",
            caller="molsysmt.form.file_bcif_gz.to_mmcif_PdbxContainers_DataContainer",
        )

    tmp_item = containers[0]

    return tmp_item
