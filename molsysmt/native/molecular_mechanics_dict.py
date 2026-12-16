"""Typed mechanics transport and admitted fields of legacy flat dictionaries."""

from copy import deepcopy
from dataclasses import dataclass

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.mechanics_parameters import ATOM_UNITS, SETTINGS

from .queries import NativeQueries

molecular_mechanics_parameters = SETTINGS | set(ATOM_UNITS)
_SCHEMA = "molsysmt.molecular_mechanics_dict"
_HEADER = {"schema", "version", "n_atoms"}


@dataclass(eq=False)
class MolecularMechanicsDict(NativeQueries):
    """Holding working mechanics and ordered state-bound snapshots.

    Parameters
    ----------
    data : dict
        Typed version 1 payload with settings, optional atom columns, assignment
        reports and saved parameter sets. Use conversion to validate raw data.

    Notes
    -----
    A snapshot can include a versioned particle table with a distinct
    particle axis and a complete atom map. Use ``get`` to read the derived
    inverse, which marks extra particles with -1. A table can also carry
    its combining rule and ordered pair exceptions in particle order.
    Bonded tables retain their particle tuples, repeated terms, spatial
    image conventions and source torsion classifications. Distance targets
    and virtual site rules preserve the particle axis and parent order.
    The payload contains arrays and quantities. Use H5MSM for file storage.
    Working queries do not check the chemical compatibility of saved sets.
    Retrieve those on the associated MolSys. Direct edits to data bypass validation.

    Examples
    --------
    >>> import molsysmt as msm
    >>> payload = msm.convert({"partial_charge": [0.1, -0.1]},
    ...     to_form="molsysmt.MolecularMechanicsDict", format_version="1.0")
    >>> payload.get(n_atoms=True, n_parameter_sets=True)
    [2, 0]
    >>> msm.set(payload, element="atom", selection=[1], partial_charge=[-0.2])
    >>> payload.get(element="atom", partial_charge=True).tolist()
    [0.1, -0.2]

    .. versionadded:: 1.0.0
    """

    data: dict

    def __repr__(self):
        """Summarizing the declared axes without visiting the saved snapshots."""
        from ._repr import size, summary

        data = self.data if isinstance(self.data, dict) else {}
        block = data.get("particle_parameters")
        return summary(
            self,
            n_atoms=data.get("n_atoms"),
            n_particles=size(block.get("mass")) if isinstance(block, dict) else None,
            n_parameter_sets=size(data.get("parameter_sets")),
        )

    def __copy__(self):
        return self.__deepcopy__({})

    def __deepcopy__(self, memo):
        from ._copy import _clone

        return _clone(self, memo)

    @arg_digest()
    def copy(self, *, skip_digestion=False):
        """Copying working values, reports and saved parameter sets independently.

        Parameters
        ----------
        skip_digestion : bool, default=False
            Skip argument digestion only for validated inputs.

        Returns
        -------
        MolecularMechanicsDict
            A detached wrapper with independent arrays and metadata.

        Examples
        --------
        >>> import molsysmt as msm
        >>> payload = msm.convert({"rigid_water": True},
        ...     to_form="molsysmt.MolecularMechanicsDict", format_version="1.0")
        >>> payload.copy().data is payload.data
        False

        .. versionadded:: 1.0.0
        """
        from ._copy import _copy_independently

        return _copy_independently(self, skip_digestion)

    @arg_digest()
    def to_dict(self, *, skip_digestion=False):
        """Copying the entire typed payload into an independent dictionary.

        Parameters
        ----------
        skip_digestion : bool, default=False
            Skip argument digestion only for validated inputs.

        Returns
        -------
        dict
            Data suitable for reconstructing the wrapper with its data argument.

        Examples
        --------
        >>> import molsysmt as msm
        >>> payload = msm.convert({"rigid_water": True},
        ...     to_form="molsysmt.MolecularMechanicsDict", format_version="1.0")
        >>> msm.MolecularMechanicsDict(payload.to_dict()).get(rigid_water=True)
        True

        .. versionadded:: 1.0.0
        """
        return deepcopy(self.data)


def _header(item):
    from molsysmt._private.mechanics_payload import _atom_count

    data = item.data
    if (
        type(data) is not dict
        or set(data) - {"particle_parameters"}
        != _HEADER
        | {
            "settings",
            "atoms_ff",
            "partial_charge_assignment",
            "atom_type_assignment",
            "parameter_sets",
        }
        or type(data["schema"]) is not str
        or data["schema"] != _SCHEMA
        or type(data["version"]) is not int
        or data["version"] != 1
        or not isinstance(data["parameter_sets"], list)
        or (data["n_atoms"] is None)
        != (
            data["atoms_ff"] is None
            and not data["parameter_sets"]
            and "particle_parameters" not in data
        )
    ):
        raise ValueError(
            "Invalid MolecularMechanicsDict schema, version or atom domain."
        )
    return None if data["n_atoms"] is None else _atom_count(data["n_atoms"])


def _validate_reports(payload):
    """Restrict optional report data to the same declarative types as H5MSM."""
    from molsysmt._private.h5msm_storage.metadata import _prepare_tree

    for snapshot in (
        payload,
        *(entry["parameters"] for entry in payload["parameter_sets"]),
    ):
        for field in ("partial_charge_assignment", "atom_type_assignment"):
            if snapshot[field] is not None:
                _prepare_tree(snapshot[field])


def _encode_mechanics(mechanics):
    from molsysmt._private.mechanics_payload import encode_payload

    count = mechanics._atom_count()
    payload = encode_payload(mechanics, count)
    _validate_reports(payload)
    return MolecularMechanicsDict(
        {"schema": _SCHEMA, "version": 1, "n_atoms": count, **deepcopy(payload)}
    )


def _decode_mechanics(item):
    from molsysmt._private.mechanics_payload import decode_payload

    count = _header(item)
    payload = {key: value for key, value in item.data.items() if key not in _HEADER}
    restored = decode_payload(deepcopy(payload), count)
    _validate_reports(payload)
    return restored


def _validate_version(version):
    from molsysmt._private.smonitor import ArgumentChoiceError

    if version is not None and (not isinstance(version, str) or version != "1.0"):
        raise ArgumentChoiceError(
            "format_version", version, ["1.0"], caller="molsysmt.convert"
        )
