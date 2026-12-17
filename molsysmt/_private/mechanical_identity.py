"""Shared encodings for the native inputs to mechanical models."""

import json
from hashlib import sha256

import numpy as np


def float64_sha256(values):
    """Hash the C-ordered little-endian float64 stream without encoding shape."""
    return sha256(np.ascontiguousarray(values, dtype="<f8")).hexdigest()


def coordinates_nm_sha256(values):
    """Hash validated Cartesian values in nm, in their supplied axis order."""
    return float64_sha256(values)


def report_sha256(report):
    """Preserve the original JSON spacing of nonbonded report digests."""
    return sha256(
        json.dumps(report, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def _json_value(value):
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray) and not np.ma.is_masked(value):
        return value.tolist()
    raise TypeError("Unsupported value in the parameterization identity.")


def json_sha256(value):
    """Use the compact, sorted JSON encoding of parameterization identity v1."""
    return sha256(
        json.dumps(
            value,
            default=_json_value,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    ).hexdigest()


def _table(frame):
    if frame is None:
        return None
    return frame.astype(object).where(frame.notna(), None).to_dict(orient="list")


def chemistry_sha256(source, index, *, include_atom_parameters=True):
    """Bind the chemical inventory, with atom columns for full AMBER carriers."""
    from molsysmt.chemical_states._chemical_graph import chemical_graph_digest

    topology = source.topology
    fields = dict(
        graph=chemical_graph_digest(source, index, include_template_names=True),
        atom_ids=topology.atoms["atom_id"].tolist(),
        groups=_table(topology.groups),
        chains=_table(topology.chains),
        state_id=source.chemical_states._resolve_chemical_state(index).state_id,
    )
    if include_atom_parameters:
        fields["atoms_ff"] = _table(
            getattr(source.molecular_mechanics, "atoms_ff", None)
        )
    return json_sha256(fields)


def stored_parameters_sha256(source):
    """Identify working atom and particle values independently of any engine."""
    from molsysmt.native._particle_parameters import evidence

    domain = source.molecular_mechanics
    block = getattr(domain, "_particle_parameters", None)
    return json_sha256(
        dict(
            atoms_ff=_table(getattr(domain, "atoms_ff", None)),
            particles=None
            if block is None
            else evidence(block, source.topology.n_atoms)["particle_parameters_sha256"],
        )
    )
