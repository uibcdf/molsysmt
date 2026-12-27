from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MDCRDFileHandler")
def to_molsysmt_MDCRDFileHandler(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """Copying the original MDCRD binding without changing the file."""
    from .extract import extract

    return extract(item, atom_indices, structure_indices, skip_digestion=True)
