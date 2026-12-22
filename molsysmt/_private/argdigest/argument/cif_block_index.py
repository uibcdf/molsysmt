from numbers import Integral

from molsysmt._private.smonitor import ArgumentError


def digest_cif_block_index(cif_block_index, caller=None):
    """Checking a CIF data block position or the all-block request."""
    if cif_block_index is None:
        return None
    if isinstance(cif_block_index, str) and cif_block_index == "all":
        return cif_block_index
    if isinstance(cif_block_index, Integral) and not isinstance(cif_block_index, bool):
        if cif_block_index >= 0:
            return int(cif_block_index)
    raise ArgumentError(
        "cif_block_index",
        value=cif_block_index,
        caller=caller,
        message="Select a CIF data block with a nonnegative integer index or 'all'.",
    )
