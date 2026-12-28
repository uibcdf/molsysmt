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
    from ._particle_axes import project_atoms

    return project_atoms(quartets, n_atoms, n_particles, forward, _CALLER)


@recorded_call(_CALLER, "molecular_mechanics")
@arg_digest()
@dep_digest("openmm")
def build_dihedral_restraint(
    molecular_system,
    n_particles,
    quartets,
    target_angles,
    amplitude=None,
    *,
    potential="cosine",
    stiffness=None,
    half_widths=None,
    atom_to_particle=None,
    pbc=False,
    force_group=None,
    scale_parameter=None,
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
    amplitude : quantity or str or None, default=None
        Required only for the cosine. Positive scalar molar energy shared
        by all torsions in kJ/mol or compatible units.
    potential : {'cosine', 'wrapped_harmonic'}, default='cosine'
        Choose a periodic cosine or a quadratic penalty on the shortest
        angular displacement outside a flat interval.
    stiffness : quantity or str or None, default=None
        Required only for the wrapped harmonic potential. Positive finite
        scalar shared by all rows, in kJ or kcal per mole per squared radian
        or degree. Supply angular units explicitly.
    half_widths : quantity or str or None, default=None
        Required only for the wrapped harmonic potential. One half-width in
        degrees or radians per quartet, from zero to pi radians inclusive.
        A scalar covers one quartet. Zero gives a point target.
    atom_to_particle : array-like of int or None, default=None
        Particle index for each source atom in source order. Use -1 only
        for omitted atoms outside the restrained population. None declares
        identity and requires equal axis sizes.
    pbc : bool, default=False
        Use periodic spatial displacements in OpenMM. The angle is periodic
        independently of this setting.
    force_group : int or None, default=None
        Force group from 0 through 31. None retains OpenMM group zero.
    scale_parameter : str or None, default=None
        Optional unique suffix for a dimensionless Context scale on a wrapped
        harmonic force. Use ASCII letters, digits or underscores, beginning
        with a letter. The default keeps the original force unchanged. For
        live control keep the result with return_report=True.
    return_report : bool, default=False
        Return a dictionary with the force and a JSON-compatible report.
    return_recorda : bool, default=False
        Request a Recorda operation view alongside the ordinary result.
    skip_digestion : bool, default=False
        Skip validation only for internally normalized arguments.

    Returns
    -------
    openmm.PeriodicTorsionForce or openmm.CustomTorsionForce or dict
        Detached force or a dictionary with keys ``force`` and ``report``.
        The report retains both ordered axes, angles in radians, the potential,
        amplitude in kJ/mol or stiffness in kJ/mol/rad², and OpenMM settings.

    Raises
    ------
    ArgumentError
        For missing or ambiguous mappings, invalid units or axes, repeated
        atoms, duplicate quartets including reversals, or mismatched targets.

    Notes
    -----
    The default energy is ``amplitude * (1 - cos(theta - target))``.
    The wrapped harmonic energy is ``stiffness * max(abs(d) - width, 0)^2 / 2``.
    The signed difference d is wrapped to [-pi, pi). At the antipodal cusp
    the force uses the negative-pi branch. The two limiting derivatives
    differ there unless the half-width is pi. The edges of the flat interval
    have zero force.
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
    >>> flat = msm.third_party.openmm.forces.build_dihedral_restraint(
    ...     molsys, msm.get(molsys, n_atoms=True), [0, 1, 2, 3], '120 degrees',
    ...     potential='wrapped_harmonic', stiffness='10 kJ/mol/rad**2',
    ...     half_widths='2.5 degrees')
    >>> flat.getNumTorsions()
    1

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
    if potential == "cosine":
        if scale_parameter is not None:
            raise ArgumentError(
                "scale_parameter",
                caller=_CALLER,
                message="Live scaling requires the wrapped harmonic potential.",
            )
        if amplitude is None or stiffness is not None or half_widths is not None:
            raise ArgumentError(
                "amplitude",
                caller=_CALLER,
                message="The cosine requires amplitude and accepts neither stiffness nor half_widths.",
            )
        force = PeriodicTorsionForce()
        for row, target in zip(particles, target_angles, strict=True):
            # OpenMM uses 1 + cos(theta - phase). Reduce before shifting by pi.
            phase = float(target % (2 * np.pi) - np.pi)
            force.addTorsion(*map(int, row), 1, phase, amplitude)
        context = {"method": "periodic_dihedral", "force_class": "PeriodicTorsionForce"}
        parameters = dict(
            potential="k*(1-cos(theta-target))", amplitude_kj_mol=amplitude
        )
    else:
        if amplitude is not None or stiffness is None:
            raise ArgumentError(
                "stiffness",
                caller=_CALLER,
                message="The wrapped harmonic potential requires stiffness and excludes amplitude.",
            )
        if half_widths is None or half_widths.shape != target_angles.shape:
            raise ArgumentError(
                "half_widths",
                caller=_CALLER,
                message="Supply one angular half-width per ordered quartet.",
            )
        force = _wrapped_harmonic(particles, target_angles, stiffness, half_widths)
        context = {"method": "wrapped_harmonic", "force_class": "CustomTorsionForce"}
        parameters = dict(
            potential="0.5*k*max(abs(wrap(theta-target))-half_width,0)^2",
            stiffness_kj_mol_rad2=stiffness,
            displacement_interval_rad="[-pi,pi)",
            antipodal_branch="negative_pi",
        )
    force.setUsesPeriodicBoundaryConditions(pbc)
    if force_group is not None:
        force.setForceGroup(force_group)
    if scale_parameter is not None:
        from .set_restraint_scale import _enable_scale

        parameters.update(_enable_scale(force, scale_parameter))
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
        **parameters,
        n_atoms=int(n_atoms),
        n_particles=n_particles,
        mapping="identity" if atom_to_particle is None else "explicit",
        n_quartets=len(quartets),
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
        if half_widths is not None:
            digest.update(np.asarray(half_widths, dtype="<f8").tobytes())
        record_execution(
            "dihedral_restraint",
            **settings,
            terms_sha256=digest.hexdigest(),
            terms_included=len(quartets) <= 32,
            **(
                _terms(quartets, particles, target_angles, half_widths)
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
            **_terms(quartets, particles, target_angles, half_widths),
            "attribution": result_attribution(references, _CALLER, context),
        },
    }


def _wrapped_harmonic(particles, targets, stiffness, widths):
    from openmm import CustomTorsionForce

    force = CustomTorsionForce(
        "0.5*k*max(abs(d)-width,0)^2;"
        f"d=x-{2 * np.pi!r}*floor((x+{np.pi!r})/{2 * np.pi!r});x=theta-target"
    )
    for name in ("target", "width", "k"):
        force.addPerTorsionParameter(name)
    for row, target, width in zip(particles, targets, widths, strict=True):
        # Keep the engine subtraction near zero even for a multi-turn input.
        reduced = float(target % (2 * np.pi))
        if reduced >= np.pi:
            reduced -= 2 * np.pi
        force.addTorsion(*map(int, row), [reduced, float(width), stiffness])
    return force


def _terms(quartets, particles, targets, widths):
    result = dict(
        source_atom_quartets=quartets.tolist(),
        particle_quartets=particles.tolist(),
        target_angles_rad=targets.tolist(),
    )
    if widths is not None:
        result["half_widths_rad"] = widths.tolist()
    return result
