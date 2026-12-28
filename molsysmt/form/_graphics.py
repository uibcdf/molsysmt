"""Shared selection constraints for graphics forms."""

from molsysmt._private.smonitor import ArgumentError


def require_axes(atoms, rows="all"):
    """Prevent disabled axes from turning into implicit full projections."""
    for name, positions in (("atom_indices", atoms), ("structure_indices", rows)):
        if positions is None:
            raise ArgumentError(
                name,
                caller="molsysmt.convert",
                message=f"Supply {name} for graphics conversion. Use 'all' or explicit positions.",
            )
