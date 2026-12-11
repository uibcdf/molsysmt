from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.State")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking which fields an OpenMM State captured.

    Parameters
    ----------
    molecular_system : molecular system
        OpenMM State to inspect without reading missing vector buffers.
    attribute : str
        MolSysMT attribute to check against the captured fields.
    include_none : bool, default=False
        Include fields supported by the form even when absent in this State.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    bool
        Whether the requested field is available under the chosen policy.

    .. versionadded:: 1.0.0
    """

    from . import attributes
    from ._snapshot import has_vectors

    if not include_none:
        if attribute in ("coordinates", "velocities", "n_atoms", "atom_index"):
            return has_vectors(molecular_system, attribute)
        if attribute == "structure_id":
            return False
    return attributes[attribute]
