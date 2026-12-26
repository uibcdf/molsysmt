"""Check which AMBER parameters a mapped partner inherits."""

import numpy as np
from depdigest import dep_digest
from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.amber_inheritance import DIGEST_OPTIONS
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)


@recorded_call(
    "molsysmt.molecular_mechanics.compare_amber_parameter_inheritance",
    "molecular_mechanics",
)
@signal(tags=["api", "molecular_mechanics"])
@arg_digest(**DIGEST_OPTIONS)
@dep_digest("openmm")
@dep_digest("parmed")
def compare_amber_parameter_inheritance(
    reference_model, partner_model, *, skip_digestion=False, return_recorda=False
):
    """Comparing a mapped AMBER partner with its parameterized reference.

    Parameters
    ----------
    reference_model : dict
        Result of ``import_amber_model`` containing the complete reference
        parameterized model, or its get_amber_polar_model companion.
        The AMBER input must still be readable.
    partner_model : dict
        Result of ``import_amber_model`` for the partner mapped onto the same
        ordered carrier inventory and assigned chemical state. Use the same
        surface profile for both inputs.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's argument digestion.
    return_recorda : bool, default=False
        Whether to return the Recorda operation view alongside the result.

    Returns
    -------
    dict or tuple
        JSON-ready evidence with an ``inherited`` verdict, checked counts, both
        topology hashes and a list of differences on the zero-based carrier
        atom axis. Bond parameters are in Å and kcal/(mol Å²), angles in
        degrees and kcal/(mol rad²), and torsions in kcal/mol, periodicity
        and degrees. Effective charges use elementary charge, radii nm and
        masses dalton. Effective LJ coefficients use kJ/mol times nm to the
        twelfth and sixth powers, respectively.
        With return_recorda, also return the operation view.

    Raises
    ------
    ArgumentError
        If an input is invalid or its original file is unreadable.
    StructuralInconsistencyError
        If source/model identity has changed or the projection cuts a
        covalent term or a nonbonded exception.
    NotImplementedMethodError
        If a force or parameter form falls outside standard AMBER OBC2/ACE.

    Notes
    -----
    Compares stored bond, angle, proper and improper terms with multiplicity.
    Full reversal preserves a term's identity. Other permutations retain their
    distinct order. Reads compiled charges, GB terms, exclusions, scaled 1–4
    interactions and the accessible 12–6 pair coefficients. An accessible
    pair is present within the partner and has no exception in either model.
    Coefficient comparisons allow roundoff between OpenMM's mixed and
    tabulated 12–6 representations. This operation evaluates no energies.

    Examples
    --------
    >>> import molsysmt as msm
    >>> try:
    ...     msm.third_party.openmm.amber.compare_amber_parameter_inheritance({}, {})
    ... except msm.ArgumentError:
    ...     print('Mapped AMBER imports are required.')
    Mapped AMBER imports are required.

    .. admonition:: User guide

       See :ref:`Tutorial_Import_Amber_Model` for a mapped triplet.

    .. versionadded:: 0.24.0
       Available in molecular_mechanics. The OpenMM AMBER path is unreleased.
    """
    from ._amber_parameter_inheritance import (
        ATOL,
        LJ_ATOL,
        LJ_RTOL,
        bonded,
        bonded_changes,
        evaluate_lj,
        invalid,
        parameters,
        read_model,
    )

    reference, reference_report, reference_atoms, reference_parm = read_model(
        reference_model, "reference_model"
    )
    partner, partner_report, partner_atoms, partner_parm = read_model(
        partner_model, "partner_model"
    )
    if reference_report["schema"] != partner_report["schema"]:
        invalid("Both models must use the same OBC2 surface profile.")
    population = set(partner_atoms)
    if (
        reference_report["carrier_sha256"] != partner_report["carrier_sha256"]
        or reference_report["chemical_state_index"]
        != partner_report["chemical_state_index"]
        or not population <= set(reference_atoms)
    ):
        invalid(
            "The partner must map to the reference carrier inventory and assigned state."
        )

    def compare_dict(first, second, kind, *, rtol=0, atol=ATOL):
        changes = []
        for atom in sorted(first.keys() | second.keys()):
            left, right = first.get(atom), second.get(atom)
            if (
                left is None
                or right is None
                or not np.allclose(left, right, rtol=rtol, atol=atol)
            ):
                changes.append(
                    dict(
                        kind=kind,
                        carrier_atom_indices=list(atom)
                        if isinstance(atom, tuple)
                        else [atom],
                        reference=None if left is None else list(left),
                        partner=None if right is None else list(right),
                    )
                )
        return changes

    left_terms = bonded(reference_parm, reference_atoms, population)
    right_terms = bonded(partner_parm, partner_atoms, population)
    changes = bonded_changes(left_terms, right_terms)
    left_particles, left_exceptions, left_lj, left_coefficients = parameters(
        reference, reference_atoms
    )
    right_particles, right_exceptions, right_lj, right_coefficients = parameters(
        partner, partner_atoms
    )
    changes.extend(
        compare_dict(
            {atom: left_particles[atom] for atom in population},
            right_particles,
            "particle_parameters",
        )
    )
    if any((a in population) != (b in population) for a, b in left_exceptions):
        invalid("The mapped partner cuts a nonbonded exception in the reference.")
    left_exceptions = {
        pair: values
        for pair, values in left_exceptions.items()
        if pair[0] in population
    }
    left_excluded, right_excluded = left_exceptions.keys(), right_exceptions.keys()
    changes.extend(
        dict(
            kind="exclusion",
            carrier_atom_indices=list(pair),
            reference=pair in left_excluded,
            partner=pair in right_excluded,
        )
        for pair in sorted(left_excluded ^ right_excluded)
    )
    common = left_excluded & right_excluded
    changes.extend(
        compare_dict(
            {pair: left_exceptions[pair] for pair in common},
            {pair: right_exceptions[pair] for pair in common},
            "scaled_14",
            rtol=1e-10,
        )
    )
    checked_pairs, lj_changes = evaluate_lj(
        left_lj,
        right_lj,
        left_coefficients,
        right_coefficients,
        left_excluded | right_excluded,
    )
    changes.extend(lj_changes)
    result = dict(
        schema="molsysmt.amber_parameter_inheritance@1",
        inherited=not changes,
        reference_topology_sha256=reference_report["topology_sha256"],
        partner_topology_sha256=partner_report["topology_sha256"],
        carrier_sha256=reference_report["carrier_sha256"],
        chemical_state_index=reference_report["chemical_state_index"],
        checked=dict(
            n_particles=len(population),
            bonded_terms={
                kind: sum(rows.values()) for kind, rows in sorted(left_terms.items())
            },
            n_exclusions=len(left_excluded | right_excluded),
            n_scaled_14=sum(
                any(left_exceptions[pair]) or any(right_exceptions[pair])
                for pair in common
            ),
            n_accessible_lj_pairs=checked_pairs,
        ),
        particle_parameter_order=[
            "charge_e",
            "gb_charge_e",
            "gb_radius_nm",
            "gb_screen",
            "mass_da",
        ],
        exception_parameter_order=[
            "charge_product_e2",
            "a_kj_per_mol_nm12",
            "b_kj_per_mol_nm6",
        ],
        lj_parameter_order=["a_kj_per_mol_nm12", "b_kj_per_mol_nm6"],
        bonded_parameter_order={
            "bond": ["length_angstrom", "k_kcal_per_mol_angstrom2"],
            "angle": ["angle_degrees", "k_kcal_per_mol_rad2"],
            "torsion": ["k_kcal_per_mol", "periodicity", "phase_degrees"],
            "improper": ["k_kcal_per_mol", "periodicity", "phase_degrees"],
        },
        tolerance=dict(
            lj_rtol=LJ_RTOL, lj_atol=LJ_ATOL, absolute=ATOL, scaled_14_rtol=1e-10
        ),
        differences=changes,
    )
    if captures_outputs():
        from collections import Counter

        record_selection("amber_partner", atom_indices=partner_atoms)
        record_execution(
            "amber_inheritance",
            profile=reference_report["schema"],
            reference_system_sha256=reference_report["system_sha256"],
            partner_system_sha256=partner_report["system_sha256"],
            reference_atom_map_sha256=reference_report["atom_map_sha256"],
            partner_atom_map_sha256=partner_report["atom_map_sha256"],
            **{
                k: result[k]
                for k in (
                    "schema",
                    "inherited",
                    "reference_topology_sha256",
                    "partner_topology_sha256",
                    "carrier_sha256",
                    "chemical_state_index",
                    "checked",
                    "tolerance",
                )
            },
            differences_by_kind=dict(Counter(change["kind"] for change in changes)),
        )
    return result
