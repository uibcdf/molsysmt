from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MDCRDFileHandler")
def copy(item, skip_digestion=False):
    """Copying a layout descriptor that references the same read-only file."""
    from copy import copy as clone

    return clone(item)
