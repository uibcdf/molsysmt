"""Check parent positions and state-specific components on the source atom axis."""

from functools import partial

import numpy as np
import pandas as pd
import pytest

import molsysmt as msm
from molsysmt.native import MolSys
from tests.native import test_chemical_domain_separation as chemical

states = chemical.states


@pytest.mark.parametrize("native", [False, True])
@pytest.mark.parametrize("selection", ["all", [2, 1, 2, 0]])
@pytest.mark.parametrize("missing", [False, True])
def test_per_atom_projections_preserve_state_order_and_missing_values(
    states, native, selection, missing
):
    system = MolSys(n_atoms=3, n_groups=2, n_molecules=2, n_entities=2, n_chains=2)
    system.chemical_states = states
    topology = system.topology
    topology.atoms["group_index"] = pd.array(
        [1, 0, None if missing else 1], dtype="Int64"
    )
    topology.atoms["chain_index"] = pd.array(
        [0, None if missing else 1, 1], dtype="Int64"
    )
    topology.groups["molecule_index"] = pd.array([1, 0], dtype="Int64")
    topology.molecules["entity_index"] = pd.array([1, 0], dtype="Int64")
    if missing:
        msm.set(
            system.chemical_states,
            element="atom",
            selection=[1],
            chemical_state=1,
            component_index=None,
        )
    state = states._states[1]
    state.components["component_name"] = pd.array(
        [np.str_("α"), None if missing else "tail"], dtype="string"
    )

    query = system.get if native else partial(msm.get, system)
    expected = {
        "group_index": [1, 0, None if missing else 1],
        "chain_index": [0, None if missing else 1, 1],
        "molecule_index": [0, 1, None if missing else 0],
        "entity_index": [1, 0, None if missing else 1],
        "component_index": [0, None if missing else 0, 1],
        "component_name": ["α", None if missing else "α", None if missing else "tail"],
    }
    positions = range(3) if selection == "all" else selection
    options = dict(element="atom", chemical_state=1, selection=selection)
    combined = query(
        **options, output_type="dictionary", **{name: True for name in expected}
    )
    for name, values in expected.items():
        column = query(**options, **{name: True})
        assert type(column) is list
        assert column == combined[name] == [values[i] for i in positions]
        kind = str if name == "component_name" else int
        assert all(v is None or type(v) is kind for v in column)
        column[0] = "changed"
    assert query(element="atom", component_index=True) == [0, 0, 0]
    assert (
        query(element="atom", chemical_state=1, component_name=True)
        == expected["component_name"]
    )
    assert query(element="atom", group_index=True) == expected["group_index"]


def test_native_scalar_conversion_keeps_mixed_relations_detached():
    from molsysmt.basic.get import _coerce_native_scalars

    source = [0, None, np.int64(9), [np.uint32(3), np.str_("a")], (np.bool_(True),)]
    result = _coerce_native_scalars(source)
    assert result == [0, None, 9, [3, "a"], (True,)]
    assert [type(v) for v in (result[2], *result[3], *result[4])] == [
        int,
        int,
        str,
        bool,
    ]
    result[3][0] = None
    assert source[3][0] == 3
