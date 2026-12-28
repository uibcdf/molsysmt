from molsysmt._private.download import download_with_retries
from molsysmt._private.files_and_directories import temp_filename


def _rcsb_url(pdb_id):
    return f"https://files.rcsb.org/download/{pdb_id}.pdb"


def download(
    pdb_id=None,
    output_filename=None,
    tempfile=False,
    wwPDB_Partner="RCSB PDB",
    skip_digestion=False,
    retries=5,
    timeout=30,
    backoff_base=2.0,
):
    """
    Performing download on form file:pdb.


    Parameters
    ----------
    pdb_id : object, default=None
        Argument pdb_id.
    output_filename : str or pathlib.Path, default=None
        Output file path for serialization.
    tempfile : object, default=False
        Argument tempfile.
    wwPDB_Partner : object, default='RCSB PDB'
        Argument wwPDB_Partner.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    retries : object, default=5
        Argument retries.
    timeout : object, default=30
        Argument timeout.
    backoff_base : object, default=2.0
        Argument backoff_base.

    Returns
    -------
    object
        Resulting object in object form.


    Notes
    -----
    Each attempt uses owned staging beside the destination, which must have a
    writable parent directory. HTTP and streaming failures preserve an existing
    destination. Only a complete response is published. Successful output,
    including a generated temporary path, belongs to the caller. Cleanup errors
    remain visible; publication is not rolled back on a later retirement error.

    .. versionadded:: 1.0.0
    """

    if pdb_id.startswith("pdb_id:"):
        pdb_id = pdb_id.split(":")[-1]
    elif pdb_id.startswith("pdb_"):
        pdb_id = pdb_id[-4:]

    if wwPDB_Partner != "RCSB PDB":
        raise NotImplementedError("Only 'RCSB PDB' is supported at the moment.")

    if output_filename is None:
        if tempfile:
            output_filename = temp_filename(extension="pdb")
        else:
            output_filename = f"{pdb_id}.pdb"

    return download_with_retries(
        url=_rcsb_url(pdb_id),
        output_filename=output_filename,
        resource=f"{pdb_id}.pdb",
        provider=wwPDB_Partner,
        caller="molsysmt.form.file_pdb.download",
        retries=retries,
        timeout=timeout,
        backoff_base=backoff_base,
    )
