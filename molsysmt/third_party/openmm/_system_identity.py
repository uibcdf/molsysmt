"""Identify a parameterized System and the state used for a measurement."""

from hashlib import sha256
from math import isfinite

from molsysmt._private.mechanical_identity import coordinates_nm_sha256, json_sha256


def system_sha256(system):
    """Hash the exact engine XML, including force and particle order."""
    from openmm import XmlSerializer

    return sha256(XmlSerializer.serialize(system).encode()).hexdigest()


def context_facts(context, parameters):
    """Bind the source model and platform to the current global values."""
    import openmm

    values = {k: v if isfinite(v) else str(v) for k, v in parameters.items()}
    include = len(values) <= 32 and all(0 < len(key) <= 128 for key in values)
    system = context.getSystem()
    return dict(
        openmm_version=openmm.__version__,
        platform=context.getPlatform().getName(),
        system_sha256=system_sha256(system),
        n_particles=system.getNumParticles(),
        n_global_parameters=len(values),
        global_parameters=values if include else None,
        global_parameters_status="included" if include else "omitted_by_size",
        global_parameters_sha256=json_sha256(values),
    )


def state_facts(context, snapshot, *, parameter_names=None):
    """Use the measured State without reading the Context again."""
    from openmm import unit

    parameters = snapshot.getParameters()
    if parameter_names is not None:
        parameters = {name: parameters[name] for name in parameter_names}
    positions = snapshot.getPositions(asNumpy=True).value_in_unit(unit.nanometer)
    box = snapshot.getPeriodicBoxVectors(asNumpy=True).value_in_unit(unit.nanometer)
    return dict(
        **context_facts(context, parameters),
        coordinates_nm_sha256=coordinates_nm_sha256(positions),
        box_nm=box.tolist(),
    )
