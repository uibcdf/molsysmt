"""Constrain the two MDCRD layout inputs without widening query flags."""

from numbers import Integral

from molsysmt._private.smonitor import ArgumentError

from .argument.atom_indices import digest_atom_indices
from .argument.filename import digest_filename
from .argument.item import digest_item
from .argument.skip_digestion import digest_skip_digestion
from .argument.structure_indices import digest_structure_indices

DIGEST_OPTIONS = {
    "digestion_source": "molsysmt._private.argdigest.mdcrd",
    "digestion_style": "registry",
    "strictness": "error",
}


def _atom_count(n_atoms, caller=None):
    if isinstance(n_atoms, Integral) and not isinstance(n_atoms, bool) and n_atoms > 0:
        return int(n_atoms)
    raise ArgumentError(
        "n_atoms",
        value=n_atoms,
        caller=caller,
        message="Supply the positive atom count from the matching topology.",
    )


def _box(box_shape, caller=None):
    if isinstance(box_shape, str) and box_shape in ("none", "orthorhombic"):
        return box_shape
    raise ArgumentError(
        "box_shape",
        value=box_shape,
        caller=caller,
        message="Specify 'none' or 'orthorhombic' from the simulation input. MDCRD does not supply angles.",
    )


ARGUMENT_DIGESTERS = dict(
    n_atoms=_atom_count,
    box_shape=_box,
    filename=digest_filename,
    item=digest_item,
    atom_indices=digest_atom_indices,
    structure_indices=digest_structure_indices,
    skip_digestion=digest_skip_digestion,
)
