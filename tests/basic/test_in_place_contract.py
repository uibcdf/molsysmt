"""Protect the observed return and mutation modes of representative edits."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw


@pytest.mark.parametrize("mode", [None, False, True])
@pytest.mark.parametrize(
    "operation,default",
    [
        ("add", True),
        ("append_structures", True),
        ("add_missing_bonds", True),
        ("remove", False),
        ("translate", False),
    ],
)
def test_edit_modes_select_the_destination_and_own_the_result(operation, default, mode):
    source = msm.convert(msm.systems["alanine dipeptide"]["alanine_dipeptide.h5msm"])
    target = source.copy()
    options = {} if mode is None else {"in_place": mode}
    in_place = default if mode is None else mode

    if operation == "translate":

        def coordinates(system):
            return puw.get_value(msm.get(system, coordinates=True), to_unit="nm")

        before = coordinates(target).copy()
        result = msm.structure.translate(
            target, translation=puw.quantity([1.0, 0.0, 0.0], "nm"), **options
        )
        np.testing.assert_allclose(
            coordinates(target if in_place else result), before + [1, 0, 0]
        )
        np.testing.assert_array_equal(coordinates(source), before)
        if not in_place:
            np.testing.assert_array_equal(coordinates(target), before)
            assert not np.shares_memory(coordinates(result), coordinates(target))
    else:
        if operation == "add":
            attribute, before, after = "n_atoms", 22, 44
            result = msm.add(target, source, **options)
        elif operation == "append_structures":
            attribute, before, after = "n_structures", 1, 2
            result = msm.append_structures(target, source, **options)
        elif operation == "add_missing_bonds":
            attribute, before, after = "n_bonds", 0, 21
            target.chemical_states.remove_bonds("all")
            result = msm.build.add_missing_bonds(target, **options)
        else:
            attribute, before, after = "n_atoms", 22, 21
            result = msm.remove(target, selection=[0], **options)

        assert msm.get(target, **{attribute: True}) == (after if in_place else before)
        if not in_place:
            assert msm.get(result, **{attribute: True}) == after
        assert msm.get(source, **{attribute: True}) == (21 if before == 0 else before)

    if in_place:
        assert result is None
    else:
        assert result is not target
