from numbers import Integral

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError
from molsysmt.form._mdtraj_resident import identifier
from molsysmt.form._resident_edits import destinations as _destinations

form = "mdtraj.Topology"
__all__ = ["set_atom_id_to_atom"]


def _serial(label):
    if label is None:
        return None
    if isinstance(label, Integral) and not isinstance(label, bool):
        return int(label)
    if isinstance(label, str):
        return identifier(label)
    raise ArgumentError(
        "atom_id",
        caller="molsysmt.set",
        message="MDTraj serials must be integers, strings or None.",
    )


@arg_digest(form=form)
def set_atom_id_to_atom(item, indices="all", value=None, skip_digestion=False):
    """Setting atom serials on an MDTraj topology.

    Parameters
    ----------
    item : mdtraj.Topology
        Topology whose atom serials are edited in place.
    indices : int, list, tuple or numpy.ndarray, default='all'
        Distinct atom positions in assignment order.
    value : int, str or list, default=None
        One serial per atom or a single shared serial. Use a None list entry
        for a missing label. Labels retain leading zeros and nonnumeric text.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    _prepare_serials(item, indices, value)()


def _prepare_serials(item, indices, value):
    atoms = _destinations(indices, item.n_atoms, "indices")
    if not len(atoms):
        return lambda: None
    if value is None or len(value) not in (1, len(atoms)):
        raise ArgumentError(
            "atom_id",
            caller="molsysmt.set",
            message="Supply one serial or one per selected atom.",
        )
    serials = [_serial(label) for label in value]
    if len(serials) == 1:
        serials *= len(atoms)

    def apply():
        for index, serial in zip(atoms, serials, strict=True):
            item.atom(index).serial = serial

    return apply
