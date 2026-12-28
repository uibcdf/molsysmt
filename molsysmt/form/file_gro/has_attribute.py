from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:gro")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form file:gro supports a specific attribute.


    Parameters
    ----------
    molecular_system : molecular system
        Path to a GRO file.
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

    from contextlib import closing

    from molsysmt.form.molsysmt_GROFileHandler.has_attribute import _OPTIONAL_FIELDS

    from . import attributes
    from .to_molsysmt_GROFileHandler import to_molsysmt_GROFileHandler

    if include_none or attribute not in _OPTIONAL_FIELDS:
        return attributes[attribute]
    with closing(
        to_molsysmt_GROFileHandler(molecular_system, skip_digestion=True)
    ) as handler:
        return getattr(handler.entry, _OPTIONAL_FIELDS[attribute]) is not None
