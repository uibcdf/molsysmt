from molsysmt._private.argdigest import arg_digest
from molsysmt.form._engine_bonds import ANNOTATIONS, has_annotation


@arg_digest(form="openmm.Topology")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form openmm.Topology supports a specific attribute.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    attribute : str
        Catalog attribute to check on this topology.
    include_none : bool, default=False
        Return form support even if the topology has no known values.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    bool
        True if condition is satisfied, False otherwise.


    .. versionadded:: 1.0.0
    """

    from . import attributes

    if include_none or not attributes[attribute]:
        return attributes[attribute]
    if attribute in ANNOTATIONS:
        return has_annotation(molecular_system, attribute)
    if attribute == "box" or attribute.startswith("box_"):
        return molecular_system.getPeriodicBoxVectors() is not None
    return True
