"""Columnar dictionary form for discrete chemical states."""

from copy import deepcopy
from dataclasses import dataclass

import numpy as np
import pandas as pd

from molsysmt._private.argdigest import arg_digest

from .queries import NativeQueries


@dataclass
class ChemicalStatesDict(NativeQueries):
    """Holding a lossless, versioned chemical-state payload.

    State tables are stored as typed columns with explicit null masks. The
    representation uses NumPy arrays and is not directly JSON serializable.

    Notes
    -----
    get/info read stored typed columns directly. Explicit state selection does
    not decode other states or change the reference. Queries validate requested
    metadata/columns, not the entire payload or preparation history. Native
    graph editing requires conversion to ChemicalStates. For supported field
    assignments use ``msm.set``, which validates the selected state before
    replacing it. Raw payload edits bypass validation and owner notification.
    Converting native chemical states produces independent writable values and
    null-mask buffers, including when Pandas uses Copy-on-Write.
    Decoding retains declared column dtypes even when Pandas infers string
    storage from otherwise object-backed values.

    Examples
    --------
    >>> import molsysmt as msm
    >>> chemical_states = msm.ChemicalStates(n_atoms=2)
    >>> chemical_states.append_state()
    0
    >>> payload = msm.convert(chemical_states, to_form='molsysmt.ChemicalStatesDict')
    >>> payload.get(n_atoms=True, n_bonds=True, connectivity_completeness=True)
    [2, 0, 'unavailable']
    >>> payload.get(element='atom', selection=[1, 0, 1], atom_index=True)
    [1, 0, 1]

    .. versionadded:: 1.0.0
    """

    def __repr__(self):
        """Summarizing stored metadata without reading or rendering payloads."""
        from ._repr import size, summary

        data = vars(self).get("data") or {}
        return summary(
            self,
            n_atoms=data.get("n_atoms"),
            n_chemical_states=size(data.get("states")),
            reference_chemical_state_index=data.get("reference_chemical_state_index"),
        )

    data: dict

    def _resolve_index(self, state_index=None):
        from ._chemical_dict_queries import header
        from ._chemical_scope import resolve_index

        _, _, count, reference = header(self)
        return resolve_index(
            count, reference, state_index, "molsysmt.native.ChemicalStatesDict"
        )

    def _using_chemical_state(self, state_index):
        from ._chemical_scope import using_state

        return using_state(self, state_index)

    def to_dict(self, copy=True):
        """Returning the underlying typed payload."""

        return deepcopy(self.data) if copy else self.data

    def __copy__(self):
        """Copying independent mutable state through the native graph protocol."""
        return self.__deepcopy__({})

    def __deepcopy__(self, memo):
        """Copying current state with the containing graph's memo."""
        from ._copy import _clone

        return _clone(self, memo)

    @arg_digest()
    def copy(self, *, skip_digestion=False):
        """Copying typed chemical-state columns and metadata independently.

        Parameters
        ----------
        skip_digestion : bool, default=False
            Skip argument digestion only for inputs already satisfying this contract.

        Returns
        -------
        ChemicalStatesDict
            An independent wrapper preserving column dtypes and null masks.

        Notes
        -----
        Python copy.copy and copy.deepcopy detach mutable payload data with
        the same graph memo. Immutable numeric bytes may remain shared behind
        separate array headers. Copying neither decodes chemical states nor
        certifies the payload schema.

        Examples
        --------
        >>> payload = ChemicalStatesDict(data={'n_atoms': 2})
        >>> duplicate = payload.copy()
        >>> duplicate is payload
        False
        >>> duplicate.data['n_atoms']
        2

        .. admonition:: User guide

           See :ref:`user-foundations-resident-copying` for native and payload copy contracts.

        .. versionadded:: 1.0.0
        """
        from ._copy import _copy_independently

        return _copy_independently(self, skip_digestion)


def _encode_series(series):
    dtype = str(series.dtype)
    null_mask = np.asarray(series.array.isna(), dtype=np.bool_)
    if not null_mask.flags.writeable:
        null_mask = null_mask.copy()
    if dtype in {"string", "object", "str"}:
        values = series.to_numpy(dtype=np.str_, na_value="", copy=True)
    elif dtype in {"boolean", "bool"}:
        values = series.to_numpy(dtype=np.bool_, na_value=False, copy=True)
    elif dtype.startswith(("Int", "UInt", "Float")):
        values = series.to_numpy(dtype=np.dtype(dtype.lower()), na_value=0, copy=True)
    else:
        values = series.to_numpy(copy=True)
        if values.dtype.kind not in "iufbUS":
            raise ValueError(f"Unsupported ChemicalStatesDict dtype {dtype!r}.")
    return {"dtype": dtype, "values": values, "null_mask": null_mask}


def _decode_series(payload):
    values = np.asarray(payload["values"])
    null_mask = np.asarray(payload["null_mask"], dtype=np.bool_)
    if values.ndim != 1 or null_mask.shape != values.shape:
        raise ValueError("ChemicalStatesDict column values and null mask differ.")
    result = pd.Series(
        pd.array(values.copy(), dtype=payload["dtype"]), dtype=payload["dtype"]
    )
    if null_mask.any():
        result.loc[null_mask] = pd.NA
    return result


def _encode_table(table, column_dtypes=None):
    column_dtypes = {} if column_dtypes is None else column_dtypes
    return {
        "n_rows": len(table),
        "columns": {
            name: _encode_series(
                table[name].astype(column_dtypes[name])
                if name in column_dtypes
                else table[name]
            )
            for name in table.columns
        },
    }


def _decode_table(payload):
    n_rows = int(payload["n_rows"])
    table = pd.DataFrame(index=range(n_rows))
    for name, column in payload["columns"].items():
        series = _decode_series(column)
        if len(series) != n_rows:
            raise ValueError("ChemicalStatesDict table column has the wrong length.")
        table[name] = series
    return table


def _encode_chemical_states(states):
    from molsysmt._private.preparation_history import encode_history

    from ._chemical_state import (
        _BOND_OPTIONAL_DTYPES,
        _BOND_REQUIRED_COLUMNS,
        _chemical_state_schema,
    )

    bond_dtypes = {
        **_BOND_OPTIONAL_DTYPES,
        **dict.fromkeys(_BOND_REQUIRED_COLUMNS, "Int64"),
    }

    records = []
    for state in states._states:
        records.append(
            {
                "state_id": state.state_id,
                "connectivity_completeness": state.connectivity_completeness,
                "component_completeness": state.component_completeness,
                "component_evidence": state.component_evidence,
                "provenance_index": state.provenance_index,
                **(
                    {"preparation_history": encode_history(state._preparation_history)}
                    if state._preparation_history
                    else {}
                ),
                "component_indices": _encode_series(state.component_indices),
                "components": _encode_table(state.components),
                "atom_attributes": _encode_table(state.atom_attributes),
                "bonds": _encode_table(state.bonds, bond_dtypes),
            }
        )
    version = _chemical_state_schema(states._states)
    return ChemicalStatesDict(
        {
            "schema": "molsysmt.chemical_states_dict",
            "version": version,
            "n_atoms": states.n_atoms,
            "reference_chemical_state_index": states._reference_index,
            "states": records,
        }
    )


def _decode_chemical_states(payload):
    from molsysmt._private.preparation_history import decode_history

    from ._chemical_state import (
        _CHEMICAL_STATE_SCHEMAS,
        Bonds_DataFrame,
        Components_DataFrame,
        _ChemicalStateStorage,
    )
    from .chemical_states import ChemicalStates

    data = payload.data
    version = data.get("version")
    if (
        data.get("schema") != "molsysmt.chemical_states_dict"
        or isinstance(version, (bool, np.bool_))
        or not isinstance(version, (int, np.integer))
        or version not in _CHEMICAL_STATE_SCHEMAS
    ):
        raise ValueError("Unsupported ChemicalStatesDict schema or version.")
    n_atoms = int(data["n_atoms"])
    collection = ChemicalStates(n_atoms=n_atoms)
    records = []
    for record in data["states"]:
        if "preparation_history" in record and version < 2:
            raise ValueError(
                "Preparation history requires ChemicalStatesDict version 2."
            )
        components_table = _decode_table(record["components"])
        components = Components_DataFrame(n_components=len(components_table))
        for name in components_table:
            components[name] = components_table[name]

        bonds_table = _decode_table(record["bonds"])
        if "multiplicity_basis" in bonds_table and version < 4:
            raise ValueError(
                "Multiplicity basis requires ChemicalStatesDict version 4."
            )
        if "bond_order_evidence" in bonds_table and version < 3:
            raise ValueError(
                "Bond order evidence requires ChemicalStatesDict version 3."
            )
        bonds = Bonds_DataFrame(n_bonds=len(bonds_table))
        for name in bonds_table:
            bonds[name] = bonds_table[name]

        component_indices = _decode_series(record["component_indices"])
        if len(component_indices) != n_atoms:
            raise ValueError(
                "ChemicalStatesDict component indices have the wrong length."
            )
        state = _ChemicalStateStorage(
            n_atoms=n_atoms,
            bonds=bonds,
            components=components,
            component_indices=component_indices,
            state_id=record["state_id"],
            connectivity_completeness=record["connectivity_completeness"],
            component_completeness=record["component_completeness"],
            component_evidence=record["component_evidence"],
            provenance_index=record["provenance_index"],
            preparation_history=(
                decode_history(record["preparation_history"])
                if "preparation_history" in record
                else None
            ),
        )
        state.atom_attributes = _decode_table(record["atom_attributes"])
        state._ensure_compatibility(n_atoms)
        records.append(state)
    collection._replace_states(records, data["reference_chemical_state_index"])
    return collection
