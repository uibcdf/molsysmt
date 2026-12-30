from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:inpcrd")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form file:inpcrd supports a specific attribute.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    attribute : object
        Argument attribute.
    include_none : object, default=False
        Argument include_none.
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
    if attribute == "structure_id":
        return False
    if attribute in {"velocities", "box"} or attribute.startswith("box_"):
        from molsysmt.form.openmm_AmberInpcrdFile.has_attribute import (
            has_attribute as reader_has,
        )

        from .to_openmm_AmberInpcrdFile import to_openmm_AmberInpcrdFile

        reader = to_openmm_AmberInpcrdFile(molecular_system, skip_digestion=True)
        return reader_has(reader, attribute, skip_digestion=True)
    return True
