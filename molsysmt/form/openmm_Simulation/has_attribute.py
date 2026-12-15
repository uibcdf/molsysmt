from molsysmt._private.argdigest import arg_digest
from molsysmt.form._engine_bonds import ANNOTATIONS, has_annotation


@arg_digest(form="openmm.Simulation")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form openmm.Simulation supports a specific attribute.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    attribute : str
        Catalog attribute to check against this object.
    include_none : bool, default=False
        Return form support even for fields absent from this object.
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
        return has_annotation(molecular_system.topology, attribute)
    if attribute == "structure_id":
        return False
    if attribute == "temperature":
        from .get_structural_attributes import get_temperature_from_system

        return (
            get_temperature_from_system(molecular_system, skip_digestion=True)
            is not None
        )
    if attribute in ("integrator", "friction"):
        from . import get_dynamical_attributes

        getter = getattr(get_dynamical_attributes, f"get_{attribute}_from_system")
        return getter(molecular_system, skip_digestion=True) is not None
    return True
