from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mdtraj.HDF5TrajectoryFile")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form mdtraj.HDF5TrajectoryFile supports a specific attribute.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    attribute : object
        Catalog field to check against the stored trajectory.
    include_none : object, default=False
        Check declared capability without opening any datasets.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    bool
        Whether the file supplies the field or the form declares it when include_none is true.


    .. versionadded:: 1.0.0
    """

    from . import attributes

    if include_none or not attributes[attribute]:
        return attributes[attribute]

    from .._mdtraj_hdf5_query import present_attributes

    return attribute in present_attributes(molecular_system, {attribute})
