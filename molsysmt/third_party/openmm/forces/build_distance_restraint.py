"""Build a distance restraint between two atom selections for OpenMM."""

import numpy as np
from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest

_ENERGY_FUNCTIONS = {
    "harmonic": "0.5*k*(distance(g1,g2)-r0)^2",
    "flat_bottom": "0.5*k*max(distance(g1,g2)-r0,0)^2",
}
_OPENMMTOOLS_REFERENCE = {
    "id": "software:openmmtools:a42cbdc862a0a4fe996a579dd1b04611ce9916a4",
    "type": "software",
    "title": "OpenMMTools",
    "version": "a42cbdc862a0a4fe996a579dd1b04611ce9916a4",
    "url": "https://github.com/choderalab/openmmtools/blob/a42cbdc862a0a4fe996a579dd1b04611ce9916a4/openmmtools/forces.py#L939",
    "roles": ["reference_implementation"],
}


def _center_weights(weights, molecular_system, atoms, syntax, caller, *, argument):
    from molsysmt._private.weighted_geometry import prepare_weights

    if isinstance(weights, str) and weights == "masses":
        # Align canonical mass retrieval back to the supplied selection order.
        order = np.argsort(atoms)
        masses = prepare_weights(
            weights,
            len(atoms),
            molecular_system=molecular_system,
            selection=atoms[order],
            syntax=syntax,
            caller=caller,
            weights_argument=argument,
        )
        values = np.empty_like(masses)
        values[order] = masses
    else:
        values = prepare_weights(
            weights, len(atoms), caller=caller, weights_argument=argument
        )
    relative = values / np.max(values)
    return relative / np.sum(relative)


@arg_digest()
@dep_digest("openmm")
def build_distance_restraint(
    molecular_system,
    n_particles,
    selection,
    selection_2,
    distance,
    force_constant,
    *,
    method="harmonic",
    weights=None,
    weights_2=None,
    particle_indices=None,
    particle_indices_2=None,
    pbc=False,
    force_group=None,
    syntax="MolSysMT",
    return_report=False,
    skip_digestion=False,
):
    """Building a detached distance restraint between weighted atomic centers.

    Parameters
    ----------
    molecular_system : molecular system
        Any supported form supplying the selected atom indices and any
        requested masses. The force uses coordinates from its eventual Context.
    n_particles : int
        Total particle count of the receiving OpenMM System.
    selection : str or array-like of int
        First atom selection. Explicit numeric indices retain their order.
    selection_2 : str or array-like of int
        Second atom selection. Both selections must be nonempty.
    distance : quantity or str
        Finite nonnegative length. This is the equilibrium distance for
        'harmonic' and the outer radius of the flat region for 'flat_bottom'.
    force_constant : quantity or str
        Finite positive spring constant with units of energy per mole per
        squared length, for example kJ/(mol*nm**2).
    method : {'harmonic', 'flat_bottom'}, default='harmonic'
        A quadratic restraint for both signs of the distance difference,
        or a quadratic penalty restricted to distances outside the radius.
    weights : array-like, quantity, 'masses' or None, default=None
        Weights of the first center in selection order. None uses equal
        weights. 'masses' assigns standard atomic masses to the source atoms.
    weights_2 : array-like, quantity, 'masses' or None, default=None
        Weights of the second center under the same convention.
    particle_indices : array-like of int or None, default=None
        Target particle indices in first-selection order. None declares an
        unchanged positional axis with the same full number of atoms.
    particle_indices_2 : array-like of int or None, default=None
        Target particle indices in second-selection order. When the total
        number of particles differs, supply both target mappings explicitly.
    pbc : bool, default=False
        Use the periodic minimum image between the two centers.
    force_group : int or None, default=None
        OpenMM force group from 0 to 31. Set a dedicated group to inspect
        the restraint energy in a Context.
    syntax : str, default='MolSysMT'
        Syntax for text selections.
    return_report : bool, default=False
        Return the detached force together with its construction report.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.CustomCentroidBondForce or dict
        Detached force or a dictionary with 'force' and 'report'. The
        report records the ordered source and particle indices, normalized
        weights, physical settings and executed engine version.

    Raises
    ------
    ArgumentError
        If a selection, parameter or particle mapping is invalid.
    ArgumentLengthError
        If a weight array has a different length from its selection.
    ArgumentConflictError
        If the two mappings disagree about the same source or target atom.

    Notes
    -----
    Each center is a weighted average of particle coordinates. For periodic
    evaluation, keep each selection whole in a consistent image before
    OpenMM computes its center. The minimum-image convention then applies
    to the separation between the centers. Pass explicit weights when the
    center should use altered particle masses from the receiving model.

    OpenMM evaluates the potential and its derivatives through
    CustomCentroidBondForce. The one-sided flat-bottom potential follows
    the form documented for OpenMMTools FlatBottomRestraintForce.

    See Also
    --------
    molsysmt.structure.get_center
        Measuring weighted centers of atom selections.
    molsysmt.third_party.openmm.forces.build_rmsd_force
        Building an RMSD collective variable for mapped particles.

    Examples
    --------
    >>> import molsysmt as msm
    >>> from molsysmt.native import Structures
    >>> coordinates = msm.pyunitwizard.quantity([[[0, 0, 0], [1, 0, 0]]], 'nm')
    >>> molsys = Structures(coordinates=coordinates)
    >>> force = msm.third_party.openmm.forces.build_distance_restraint(
    ...     molsys, 2, [0], [1], '0.5 nm', '12 kJ/(mol*nm**2)', method='flat_bottom')
    >>> force.getNumBonds()
    1

    .. admonition:: User guide

       See :ref:`Tutorial_OpenMM_Distance_restraints`.

    .. versionadded:: 1.0.0
    """
    from openmm import CustomCentroidBondForce, version

    from molsysmt import __version__, _ackredit
    from molsysmt import pyunitwizard as puw
    from molsysmt._private.scientific_attribution import (
        executed_software_reference,
        result_attribution,
    )
    from molsysmt._private.smonitor import ArgumentConflictError, ArgumentError
    from molsysmt.basic import get

    from ._particle_axes import mapped_selection

    caller = "molsysmt.third_party.openmm.forces.build_distance_restraint"
    r0 = np.asarray(puw.get_value(distance, to_unit="nm"))
    if r0.ndim != 0 or not np.isfinite(r0) or r0 < 0:
        raise ArgumentError("distance", value=distance, caller=caller)
    k = np.asarray(puw.get_value(force_constant, to_unit="kJ/(mol*nm**2)"))
    if k.ndim != 0 or not np.isfinite(k) or k <= 0:
        raise ArgumentError("force_constant", value=force_constant, caller=caller)

    n_atoms = get(molecular_system, n_atoms=True)
    first, first_particles = mapped_selection(
        molecular_system,
        selection,
        particle_indices,
        n_atoms=n_atoms,
        n_particles=n_particles,
        syntax=syntax,
        caller=caller,
    )
    second, second_particles = mapped_selection(
        molecular_system,
        selection_2,
        particle_indices_2,
        n_atoms=n_atoms,
        n_particles=n_particles,
        syntax=syntax,
        caller=caller,
        selection_argument="selection_2",
        particle_argument="particle_indices_2",
    )
    pairs = np.unique(
        np.column_stack(
            (
                np.concatenate((first, second)),
                np.concatenate((first_particles, second_particles)),
            )
        ),
        axis=0,
    )
    if any(np.unique(column).size != len(pairs) for column in pairs.T):
        raise ArgumentConflictError(
            "particle_indices",
            "particle_indices_2",
            caller=caller,
            reason="The two selections must agree on a one-to-one atom-to-particle map.",
        )
    first_weights = _center_weights(
        weights, molecular_system, first, syntax, caller, argument="weights"
    )
    second_weights = _center_weights(
        weights_2, molecular_system, second, syntax, caller, argument="weights_2"
    )

    force = CustomCentroidBondForce(2, _ENERGY_FUNCTIONS[method])
    force.addPerBondParameter("k")
    force.addPerBondParameter("r0")
    group_1 = force.addGroup(first_particles.tolist(), first_weights.tolist())
    group_2 = force.addGroup(second_particles.tolist(), second_weights.tolist())
    force.addBond([group_1, group_2], [float(k), float(r0)])
    force.setUsesPeriodicBoundaryConditions(pbc)
    if force_group is not None:
        force.setForceGroup(force_group)
    context = {"method": method, "force_class": "CustomCentroidBondForce"}
    references = [executed_software_reference("openmm", version.version)]
    if method == "flat_bottom":
        references.append(_OPENMMTOOLS_REFERENCE)
    with _ackredit.scope(caller) as provider:
        _ackredit.credit(provider, references, caller, contextual=True, context=context)
    if not return_report:
        return force

    return {
        "force": force,
        "report": {
            "schema": "molsysmt.openmm_distance_restraint@1",
            "method": method,
            "attribution": result_attribution(references, caller, context),
            "n_particles": n_particles,
            "source_atom_indices": (
                first.astype(np.int64, copy=True),
                second.astype(np.int64, copy=True),
            ),
            "particle_indices": (
                first_particles.astype(np.int64, copy=True),
                second_particles.astype(np.int64, copy=True),
            ),
            "weights": (first_weights, second_weights),
            "distance": puw.standardize(puw.quantity(float(r0), "nm")),
            "force_constant": puw.standardize(puw.quantity(float(k), "kJ/(mol*nm**2)")),
            "pbc": pbc,
            "force_group": force.getForceGroup(),
            "software": {"molsysmt": __version__, "openmm": version.version},
        },
    }
