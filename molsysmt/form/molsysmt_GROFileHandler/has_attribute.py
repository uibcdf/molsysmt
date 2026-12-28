from molsysmt._private.argdigest import arg_digest

_OPTIONAL_FIELDS = {"structure_id": "step", "time": "time", "velocities": "velocities"}


@arg_digest(form="molsysmt.GROFileHandler")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form molsysmt.GROFileHandler supports a specific attribute.


    Parameters
    ----------
    molecular_system : molecular system
        Parsed native GRO handler.
    attribute : str
        Canonical attribute name to check.
    include_none : bool, default=False
        Check declared support even if the first entry lacks the observation.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    bool
        True for supported queries. Time, step and velocities require a stored
        value unless include_none is True.


    .. versionadded:: 1.0.0
    """

    from . import attributes

    if include_none or attribute not in _OPTIONAL_FIELDS:
        return attributes[attribute]
    return getattr(molecular_system.entry, _OPTIONAL_FIELDS[attribute]) is not None
