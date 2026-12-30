from molsysmt._private.argdigest import arg_digest


@arg_digest()
def get_shape_from_box(box, skip_digestion=False):
    """
    Classifying box matrices by their mean cell angles.


    Parameters
    ----------
    box : PyUnitWizard quantity
        Periodic box vectors with shape `(n_structures, 3, 3)` in units of length.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    str or None
        One angle-based label for the input, or None if no box.

    Notes
    -----
    This applies ``get_shape_from_angles`` to the angles of all supplied
    structures. The label ``'cubic'`` indicates three mean right angles.
    For example, a box with orthogonal edges of 2, 3 and 4 nm receives
    that label. Use ``get_lengths_from_box`` and ``get_angles_from_box``
    to inspect the geometry of each structure.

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
