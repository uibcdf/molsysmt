from molsysmt._private.argdigest import arg_digest


@arg_digest()
def get_shape_from_box(box, skip_digestion=False):
    """
    Inferring the box shape from its matrix.


    Parameters
    ----------
    box : PyUnitWizard quantity
        Periodic box vectors with shape `(n_structures, 3, 3)` in units of length.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    str or None
        Shape label inferred from the box angles, or `None` if no box.

    Examples
    --------
    >>> import molsysmt as msm
    >>> box = msm.pbc.get_box_with_shape(shape="cubic", length="2 nm")
    >>> msm.pbc.get_shape_from_box(box)
    'cubic'

    .. versionadded:: 1.0.0
    """

    from molsysmt.pbc.get_angles_from_box import get_angles_from_box
    from molsysmt.pbc.get_shape_from_angles import get_shape_from_angles

    if box is None:
        return None
    else:
        angles = get_angles_from_box(box, skip_digestion=True)
        return get_shape_from_angles(angles, skip_digestion=True)
