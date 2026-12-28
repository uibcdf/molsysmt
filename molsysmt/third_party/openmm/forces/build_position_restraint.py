"""Mapped position and plane restraints with independent OpenMM scales."""

import numpy as np
from depdigest import dep_digest

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError
from molsysmt._recorda import captures_outputs, record_execution, recorded_call

from ._particle_axes import project_atoms, selected_atoms
from .set_restraint_scale import _enable_scale

_CALLER = "molsysmt.third_party.openmm.forces.build_position_restraint"


def _potential(plane, pbc):
    if plane:
        distance2 = "periodicdistance(d*nx,d*ny,d*nz,0,0,0)^2" if pbc else "d^2"
        return f"0.5*k*{distance2};d=(x-x0)*nx+(y-y0)*ny+(z-z0)*nz"
    distance2 = (
        "periodicdistance(x,y,z,x0,y0,z0)^2" if pbc else "((x-x0)^2+(y-y0)^2+(z-z0)^2)"
    )
    return "0.5*k*" + distance2


@recorded_call(_CALLER, "molecular_mechanics")
@arg_digest()
@dep_digest("openmm")
def build_position_restraint(
    molecular_system,
    n_particles,
    force_constant,
    scale_parameter,
    *,
    selection="all",
    structure_index=0,
    normal_vector=None,
    atom_to_particle=None,
    pbc=False,
    force_group=None,
    syntax="MolSysMT",
    return_report=False,
    return_recorda=False,
    skip_digestion=False,
):
    """Building a detached harmonic point or plane restraint on mapped particles.

    Parameters
    ----------
    molecular_system : molecular system
        Source of the initial reference positions and atom axis.
    n_particles : int
        Number of particles in the target OpenMM System.
    force_constant : quantity or str
        Positive finite scalar stiffness in energy per mole per length squared.
    scale_parameter : str
        Unique suffix of the dimensionless Context parameter msm_scale_SUFFIX.
        Use ASCII letters, digits and underscores, beginning with a letter.
    selection : str, list, tuple or numpy.ndarray, default='all'
        Distinct source atoms to restrain in the requested order.
    structure_index : int, default=0
        Source structure supplying all reference positions.
    normal_vector : array-like or None, default=None
        A nonzero Cartesian direction of length three. Each atom gets a plane
        through its reference position with this unit normal. None restrains
        each particle to its reference point in all three dimensions.
    atom_to_particle : array-like of int or None, default=None
        Particle index per source atom. Use -1 only outside the selection.
        None requires equal axis sizes and declares identity.
    pbc : bool, default=False
        Apply OpenMM periodic distance to the full displacement for points
        or to the projected displacement for planes.
    force_group : int or None, default=None
        OpenMM force group from 0 through 31. None retains group zero.
    syntax : str, default='MolSysMT'
        Selection syntax for resolving source atoms.
    return_report : bool, default=False
        Return the force with its report for live control.
    return_recorda : bool, default=False
        Request a Recorda operation view alongside the ordinary result.
    skip_digestion : bool, default=False
        Skip validation only for internally normalized arguments.

    Returns
    -------
    openmm.CustomExternalForce or dict
        Detached force or a dictionary containing force and report. The report
        records the atom and particle axes, reference positions in nm, stiffness
        in kJ/(mol nm²), normal, scale parameter and force digest.

    Raises
    ------
    ArgumentError
        If the name, stiffness, direction, atom map or reference is invalid.

    Notes
    -----
    Add the returned force to the System before creating the Context. Its
    energy is half the stiffness times the squared distance times a scale
    initially equal to one. Periodic planes use the projected-vector
    convention of add_plane_harmonic_restraint. For an orthorhombic cell
    with a Cartesian normal this wraps the height along that axis.

    See Also
    --------
    molsysmt.third_party.openmm.forces.set_restraint_scale
    molsysmt.third_party.openmm.forces.build_dihedral_restraint

    Examples
    --------
    >>> import molsysmt as msm
    >>> from molsysmt.native import Structures
    >>> atoms = Structures(coordinates=msm.pyunitwizard.quantity([[[0., 0., 0.]]], "nm"))
    >>> plane = msm.third_party.openmm.forces.build_position_restraint(
    ...     atoms, 2, "200 kJ/mol/nm**2", "head", normal_vector=[0, 0, 1],
    ...     atom_to_particle=[1], return_report=True)
    >>> plane["report"]["particle_indices"]
    [1]

    .. admonition:: Tutorial
       :class: dropdown

       See :ref:`Tutorial_OpenMM_Restraint_scales`.

    .. versionadded:: 1.0.0
    """
    from openmm import CustomExternalForce, version

    from molsysmt import __version__
    from molsysmt._private.scientific_attribution import credit_executed_software
    from molsysmt.basic import get

    k = np.asarray(puw.get_value(force_constant, to_unit="kJ/mol/nm**2"))
    if k.ndim or k.dtype.kind not in "iuf" or not np.isfinite(k) or k <= 0:
        raise ArgumentError("force_constant", value=force_constant, caller=_CALLER)
    n_atoms = get(molecular_system, n_atoms=True)
    n_structures = get(molecular_system, n_structures=True)
    if (
        isinstance(structure_index, bool)
        or n_structures is None
        or not 0 <= structure_index < n_structures
    ):
        raise ArgumentError("structure_index", value=structure_index, caller=_CALLER)
    source = selected_atoms(
        molecular_system,
        selection,
        n_atoms=n_atoms,
        structure_indices=[structure_index],
        syntax=syntax,
        caller=_CALLER,
    )
    particles = project_atoms(source, n_atoms, n_particles, atom_to_particle, _CALLER)
    reference = get(
        molecular_system,
        element="atom",
        selection=source,
        structure_indices=[structure_index],
        coordinates=True,
    )
    if reference is None:
        raise ArgumentError(
            "molecular_system", caller=_CALLER, message="Supply reference coordinates."
        )
    xyz = np.asarray(puw.get_value(reference, to_unit="nm"), dtype=float)
    if xyz.shape != (1, len(source), 3) or not np.isfinite(xyz).all():
        raise ArgumentError(
            "molecular_system",
            caller=_CALLER,
            message="Supply one finite reference position per selected atom.",
        )
    plane = normal_vector is not None
    force = CustomExternalForce(_potential(plane, pbc))
    normal = normal_vector.tolist() if plane else []
    for key in ["x0", "y0", "z0", "k"] + (["nx", "ny", "nz"] if plane else []):
        force.addPerParticleParameter(key)
    for particle, position in zip(particles, xyz[0], strict=True):
        force.addParticle(int(particle), [*position, float(k), *normal])
    if force_group is not None:
        force.setForceGroup(force_group)
    control = _enable_scale(force, scale_parameter)
    method = "plane" if plane else "point"
    credit_executed_software("openmm", version.version, _CALLER, method=method)
    if not return_report and not captures_outputs():
        return force
    settings = dict(
        schema="molsysmt.openmm_position_restraint@1",
        method=method,
        structure_index=int(structure_index),
        n_atoms=int(n_atoms),
        n_particles=n_particles,
        n_terms=len(particles),
        mapping="identity" if atom_to_particle is None else "explicit",
        force_constant_kj_mol_nm2=float(k),
        normal_vector=normal or None,
        pbc=pbc,
        force_group=force.getForceGroup(),
        software={"molsysmt": __version__, "openmm": version.version},
        **control,
    )
    terms = (
        dict(
            source_atom_indices=source.tolist(),
            particle_indices=particles.tolist(),
            reference_positions_nm=xyz[0].tolist(),
        )
        if return_report or len(source) <= 32
        else {}
    )
    if captures_outputs():
        from hashlib import sha256

        record_execution(
            "position_restraint",
            **settings,
            terms_included=len(source) <= 32,
            source_indices_sha256=sha256(source.astype("<i8").tobytes()).hexdigest(),
            **(terms if len(source) <= 32 else {}),
        )
    if return_report:
        return {"force": force, "report": {**settings, **terms}}
    return force
