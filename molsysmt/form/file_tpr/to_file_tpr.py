from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:tpr")
def to_file_tpr(item, output_filename=None, skip_digestion=False):
    """Copying a complete compiled run input without rewriting its model."""
    from ._adapter import copy

    return copy(item, output_filename=output_filename, skip_digestion=True)
