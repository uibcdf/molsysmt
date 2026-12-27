from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MDCRDFileHandler")
def extract(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """Retaining the entire MDCRD layout or refusing a subset descriptor."""
    from molsysmt.form._whole_reader import require_whole_reader

    from .copy import copy

    require_whole_reader(
        atom_indices, structure_indices, method="MDCRDFileHandler.extract"
    )
    return copy(item, skip_digestion=True) if copy_if_all else item
