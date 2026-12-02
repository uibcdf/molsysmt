"""Keep mutable Context assignment distinct from immutable State refusal."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw


@pytest.mark.parametrize("element", ["atom", "system"])
def test_direct_023_call_retains_positional_validation_switch(
    openmm_reference_context, element
):
    from openmm import unit

    from molsysmt.form.openmm_Context.set import (
        set_coordinates_to_atom,
        set_coordinates_to_system,
    )

    value = puw.quantity([[[1, 2, 3], [4, 5, 6]]], "nm")
    if element == "atom":
        set_coordinates_to_atom(openmm_reference_context, "all", value, False)
    else:
        set_coordinates_to_system(openmm_reference_context, value, False)
    result = openmm_reference_context.getState(getPositions=True).getPositions(
        asNumpy=True
    )
    np.testing.assert_array_equal(
        result.value_in_unit(unit.nanometer), [[1, 2, 3], [4, 5, 6]]
    )


@pytest.mark.parametrize("element", ["atom", "system"])
@pytest.mark.parametrize("length,time", [("nm", "ps"), ("pm", "fs")])
def test_public_context_coordinate_assignment_accepts_shared_structure_selector(
    openmm_reference_context, element, length, time
):
    from openmm import unit

    source = openmm_reference_context
    arguments = {"selection": [1]} if element == "atom" else {}
    requested = [[[4, 5, 6]]] if element == "atom" else [[[4, 5, 6], [7, 8, 9]]]
    expected = [[0, 0, 0], [4, 5, 6]] if element == "atom" else requested[0]
    with puw.context(standard_units=[length, time, "radians"]):
        msm.set(
            source,
            element=element,
            structure_indices=[0],
            coordinates=puw.quantity(requested, "nm"),
            **arguments,
        )
        positions = source.getState(getPositions=True).getPositions(asNumpy=True)
        np.testing.assert_allclose(
            positions.value_in_unit(unit.nanometer), expected, rtol=0, atol=1e-12
        )
