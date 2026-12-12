"""Detached periodic torsions on mapped molecular-system atoms."""

import numpy as np
from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError
from molsysmt._recorda import captures_outputs, record_execution, recorded_call

_CALLER = "molsysmt.third_party.openmm.forces.build_dihedral_restraint"


def _particle_quartets(quartets, n_atoms, n_particles, forward):
    """Validate the full forward map before projecting the ordered quartets."""
    if n_atoms is None or np.any(quartets >= n_atoms):
        raise ArgumentError("quartets", value=quartets, caller=_CALLER)
    seen = set()
    for row in quartets:
        key = min(tuple(row), tuple(row[::-1]))
        if len(set(key)) != 4 or key in seen:
            raise ArgumentError(
                "quartets",
                caller=_CALLER,
                message="Use four distinct atoms and supply each quartet only once, including its reverse.",
            )
        seen.add(key)
    if forward is None:
        if n_atoms != n_particles:
            raise ArgumentError(
                "atom_to_particle",
                caller=_CALLER,
                message="Provide a map when the two axes differ in size.",
            )
        return quartets
    if forward.shape != (n_atoms,):
        raise ArgumentError(
            "atom_to_particle",
            caller=_CALLER,
            message="Supply one particle position per source atom.",
        )
    mapped = forward[forward >= 0]
    if (
        np.any(mapped >= n_particles)
        or len(np.unique(mapped)) != len(mapped)
        or np.any(forward[quartets] < 0)
    ):
        raise ArgumentError(
            "atom_to_particle",
            caller=_CALLER,
            message="Map every restrained atom and use each mapped particle at most once.",
        )
    return forward[quartets]


@recorded_call(_CALLER, "molecular_mechanics")
@arg_digest()
@dep_digest("openmm")
def build_dihedral_restraint(
    molecular_system,
    n_particles,
    quartets,
    target_angles,
    amplitude,
    *,
    atom_to_particle=None,
    pbc=False,
    force_group=None,
    return_report=False,
    return_recorda=False,
    skip_digestion=False,
):
    """Building a detached periodic torsion restraint for ordered atom quartets.

    Parameters
    ----------
    molecular_system : molecular system
        Source of the atom axis. Coordinates and connectivity are optional.
    n_particles : int
        Number of particles in the target OpenMM System.
    quartets : array-like of int
        Four distinct source atom indices per row, shape (n, 4) or (4,).
        Order defines the signed dihedral. Rows may share atoms.
    target_angles : quantity or str
        One signed target per row as a vector in degrees or radians. A scalar
        is accepted for one quartet. No target is inferred or broadcast.
    amplitude : quantity or str
        Positive scalar molar energy k, shared by the torsions, in kJ/mol
        or compatible units. Each term ranges from zero to 2k.
    atom_to_particle : array-like of int or None, default=None
        Particle index for each source atom in source order. Use -1 only
        for omitted atoms outside the restrained population. None declares
        identity and requires equal axis sizes.
    pbc : bool, default=False
        Use periodic spatial displacements in OpenMM. The angle is periodic
        independently of this setting.
    force_group : int or None, default=None
        Force group from 0 through 31. None retains OpenMM group zero.
    return_report : bool, default=False
        Return a dictionary with the force and a JSON-compatible report.
    return_recorda : bool, default=False
        Request a Recorda operation view alongside the ordinary result.
    skip_digestion : bool, default=False
        Skip validation only for internally normalized arguments.

    Returns
    -------
    openmm.PeriodicTorsionForce or dict
        Detached force or a dictionary with keys ``force`` and ``report``.
        The report retains both ordered axes, targets in radians, amplitude
        in kJ/mol and effective OpenMM settings.

    Raises
    ------
    ArgumentError
        For missing or ambiguous mappings, invalid units or axes, repeated
        atoms, duplicate quartets including reversals, or mismatched targets.

    Notes
    -----
    Each term has periodicity one and energy ``k * (1 - cos(theta - target))``.
    The angle follows ``get_dihedral_angles``. The builder creates no Context
    and attaches nothing to a System. Use a fresh force for each System.

    See Also
    --------
    molsysmt.structure.get_dihedral_angles
        Measuring the signed angle of each quartet.
    molsysmt.third_party.openmm.build_parameterized_system
        Obtaining the source-to-particle map for a prepared system.

    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.convert(msm.systems['trialanine']['ala3.pdb'], to_form='molsysmt.MolSys')
    >>> force = msm.third_party.openmm.forces.build_dihedral_restraint(
    ...     molsys, msm.get(molsys, n_atoms=True), [0, 1, 2, 3],
    ...     '60 degrees', '5 kJ/mol', force_group=7)
    >>> force.getNumTorsions(), force.getForceGroup()
    (1, 7)

    .. admonition:: User guide

       See :ref:`Tutorial_OpenMM_Dihedral_restraints`.

    .. versionadded:: 1.0.0
    """
    from openmm import PeriodicTorsionForce, version

    from molsysmt import __version__, _ackredit
    from molsysmt._private.scientific_attribution import (
        executed_software_reference,
        result_attribution,
    )
    from molsysmt.basic import get

    if target_angles.shape != (len(quartets),):
        raise ArgumentError(
            "target_angles",
            caller=_CALLER,
            message="Supply exactly one target for each ordered quartet.",
        )
    n_atoms = get(molecular_system, n_atoms=True)
    particles = _particle_quartets(quartets, n_atoms, n_particles, atom_to_particle)
    force = PeriodicTorsionForce()
    for row, target in zip(particles, target_angles, strict=True):
        # OpenMM uses 1 + cos(theta - phase). Reduce before shifting by pi.
        phase = float(target % (2 * np.pi) - np.pi)
        force.addTorsion(*map(int, row), 1, phase, amplitude)
    force.setUsesPeriodicBoundaryConditions(pbc)
    if force_group is not None:
        force.setForceGroup(force_group)
    context = {"method": "periodic_dihedral", "force_class": "PeriodicTorsionForce"}
    references = [executed_software_reference("openmm", version.version)]
    with _ackredit.scope(_CALLER) as provider:
        _ackredit.credit(
            provider, references, _CALLER, contextual=True, context=context
        )
    if not return_report and not captures_outputs():
        return force
    settings = dict(
        schema="molsysmt.openmm_dihedral_restraint@1",
        **context,
        periodicity=1,
        angle_convention="molsysmt.structure.get_dihedral_angles",
        potential="k*(1-cos(theta-target))",
        n_atoms=int(n_atoms),
        n_particles=n_particles,
        mapping="identity" if atom_to_particle is None else "explicit",
        n_quartets=len(quartets),
        amplitude_kj_mol=amplitude,
        pbc=pbc,
        force_group=force.getForceGroup(),
        software={"molsysmt": __version__, "openmm": version.version},
    )
    if captures_outputs():
        from hashlib import sha256

        digest = sha256()
        for values, dtype in (
            (quartets, "<i8"),
            (particles, "<i8"),
            (target_angles, "<f8"),
        ):
            digest.update(np.asarray(values, dtype=dtype).tobytes())
        record_execution(
            "dihedral_restraint",
            **settings,
            terms_sha256=digest.hexdigest(),
            terms_included=len(quartets) <= 32,
            **(
                _terms(quartets, particles, target_angles)
                if len(quartets) <= 32
                else {}
            ),
        )
    if not return_report:
        return force
    return {
        "force": force,
        "report": {
            **settings,
            **_terms(quartets, particles, target_angles),
            "attribution": result_attribution(references, _CALLER, context),
        },
    }


def _terms(quartets, particles, targets):
    return dict(
        source_atom_quartets=quartets.tolist(),
        particle_quartets=particles.tolist(),
        target_angles_rad=targets.tolist(),
    )
