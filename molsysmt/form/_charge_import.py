"""Store selected per-atom charge values without assigning a charge model."""

import numpy as np


def mechanics_from_charges(values, n_atoms, evidence, **facts):
    """Accept validated values in elementary charge units with NaN for gaps."""
    from molsysmt._recorda import captures_outputs, record_conversion_result
    from molsysmt.native import MolecularMechanics

    assigned = 0 if values is None else int(np.count_nonzero(np.isfinite(values)))
    mechanics = MolecularMechanics(partial_charge=values if assigned else None)
    if captures_outputs():
        from molsysmt._private.mechanical_identity import float64_sha256

        record_conversion_result(
            evidence,
            n_assigned=assigned,
            n_missing=n_atoms - assigned,
            unit="elementary_charge",
            values_sha256=float64_sha256(values) if assigned else None,
            **facts,
        )
    return mechanics
