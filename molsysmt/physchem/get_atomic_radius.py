import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentChoiceError
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)

_CALLER = "molsysmt.physchem.get_atomic_radius"


@recorded_call(_CALLER, "physchem")
@arg_digest()
def get_atomic_radius(
    molecular_system,
    element="atom",
    selection="all",
    definition="vdw",
    syntax="MolSysMT",
    skip_digestion=False,
    *,
    return_recorda=False,
):
    """
    Getting tabulated radii for a selected atom population.

    Returns a tabulated radius value for each atom based on its element type
    and the requested radius definition (e.g. van der Waals radius).  Values
    are returned as a PyUnitWizard quantity in nm.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    element : str, default='atom'
        Only 'atom' is supported. Other levels raise ArgumentChoiceError
        before resolving selection; no aggregate is inferred.
    selection : str, list, tuple, or numpy.ndarray, default='all'
        Selection string or boolean/integer array specifying elements.
    definition : str, default='vdw'
        Reference dataset used to assign the requested physical property.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    return_recorda : bool, default=False
        Return the quantity together with its Recorda operation view.

    Returns
    -------
    quantity or tuple
        Atomic radii as a PyUnitWizard quantity in nm.
        Shape: ``(n_atoms,)``.


    Raises
    ------
    ArgumentChoiceError
        If element requests an unsupported population level.
    NotImplementedError
        If an unsupported ``definition`` is requested.


    Notes
    -----
    Selection strings are resolved with the requested syntax on the atom
    axis. Explicit atom indices retain order and repetitions; an empty atom
    selection returns a length-zero quantity. Other element levels are rejected,
    rather than silently interpreted as atom indices. No aggregate is inferred.

    The default looks up elemental radii. For ProtOr types, assignment
    sources and unsupported defaults in the same evaluation, use
    :func:`molsysmt.physchem.get_protor_vdw_radius` with ``return_report=True``.


    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.convert(msm.systems['pentalanine']['traj_pentalanine.h5msm'],
    ...     structure_indices=[0])
    >>> result = msm.physchem.get_atomic_radius(molsys, element='atom', selection=[2, 0, 2])
    >>> len(result)
    3

    .. admonition:: Tutorial

       See :ref:`Tutorial_Get_atomic_radius` for selection, supported scope and reference definitions.

    .. versionadded:: 1.0.0
    """

    from molsysmt.basic import get

    if element != "atom":
        raise ArgumentChoiceError(
            argument="element",
            value=element,
            choices=["atom"],
            caller="molsysmt.physchem.get_atomic_radius",
        )

    from molsysmt.physchem.atoms.radius import units

    if definition == "protor":
        from molsysmt.physchem.atoms.protor import _evaluate_radii

        return _evaluate_radii(
            molecular_system, selection, syntax, "reference", False, _CALLER
        )

    if definition == "vdw":
        from molsysmt.physchem.atoms.radius import vdw as values
    else:
        raise NotImplementedError()

    indices, atom_types = get(
        molecular_system,
        element="atom",
        selection=selection,
        atom_index=True,
        atom_type=True,
        syntax=syntax,
    )

    output = []

    for ii in atom_types:
        var_aux = values[ii.capitalize()]
        output.append(var_aux)

    if captures_outputs():
        record_selection("radius_axis", atom_indices=indices)
        record_execution(
            "atomic_radius",
            definition="vdw",
            length_unit=units,
            n_atoms=len(indices),
            radii_nm_by_element={
                e.capitalize(): v for e, v in zip(atom_types, output, strict=True)
            },
        )
    output = puw.quantity(np.array(output), units)

    return output
