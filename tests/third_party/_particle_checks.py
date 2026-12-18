"""Numerical checks shared by native particle transfer experiments."""

from itertools import product

import numpy as np

import molsysmt as msm


def _measure(system, coordinates, *, finite_difference=False, parents=None):
    """Return Reference energies and forces in kJ/mol and kJ/(mol nm)."""
    import openmm as mm

    energy = mm.unit.kilojoule_per_mole
    nm = mm.unit.nanometer
    context = mm.Context(
        system, mm.VerletIntegrator(0.001), mm.Platform.getPlatformByName("Reference")
    )
    energies, forces, gradients = [], [], []

    def place(point):
        context.setPositions(point)
        if parents is not None:
            context.computeVirtualSites()

    for xyz in coordinates:
        place(xyz)
        state = context.getState(getEnergy=True, getForces=True)
        energies.append(state.getPotentialEnergy().value_in_unit(energy))
        forces.append(state.getForces(asNumpy=True).value_in_unit(energy / nm))
        if finite_difference:
            # Recompute dependent positions after each independent displacement.
            step = 1e-6
            indices = np.arange(len(xyz)) if parents is None else parents
            gradient = np.full_like(xyz, np.nan)
            for index in product(indices, range(3)):
                pair = []
                for delta in (-step, step):
                    point = xyz.copy()
                    point[index] += delta
                    place(point)
                    pair.append(
                        context.getState(getEnergy=True)
                        .getPotentialEnergy()
                        .value_in_unit(energy)
                    )
                gradient[index] = (pair[1] - pair[0]) / (2 * step)
            gradients.append(gradient)
    return np.array(energies), np.array(forces), np.array(gradients)


def _transport(source, table, tmp_path, *, charge_tolerance=1e-12, expected_charge=0):
    """Recover a state-bound table through H5MSM and the typed dictionary."""
    stored = source.copy()
    msm.set(stored, particle_parameters=table)
    index = stored.save_mechanical_parameters()
    msm.set(stored, particle_parameters=None)
    path = tmp_path / "model.h5msm"
    msm.convert(stored, to_form=path)
    reopened = msm.h5msm.read(path)
    assert reopened.molecular_mechanics.n_particles is None
    saved = reopened.get_mechanical_parameters(index)
    check = msm.molecular_mechanics.check_particle_charge(
        saved,
        charge_convention="formal",
        expected_total_charge=expected_charge,
        charge_tolerance=charge_tolerance,
    )
    assert check["status"] == "consistent"
    payload = msm.convert(
        saved, to_form="molsysmt.MolecularMechanicsDict", format_version="1.0"
    )
    return msm.get(payload, particle_parameters=True)
