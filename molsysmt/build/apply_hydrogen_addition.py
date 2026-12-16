"""Reapplying selected hydrogen placements to the original native graph."""

from molsysmt._private.argdigest import arg_digest
from molsysmt._recorda import captures_outputs, record_execution, recorded_call

_CALLER = "molsysmt.build.apply_hydrogen_addition"


@recorded_call(_CALLER, "molecular_preparation")
@arg_digest()
def apply_hydrogen_addition(
    molecular_system,
    addition,
    *,
    parent_selection="all",
    coordinates=None,
    attribute_policy="intersection",
    syntax="MolSysMT",
    return_report=False,
    return_recorda=False,
    skip_digestion=False,
):
    """Attaching selected hydrogens from a verified OpenMM pH addition.

    Parameters
    ----------
    molecular_system : molecular system
        Original native MolSys with one structure and one chemical state.
    addition : dict
        Unchanged result of add_missing_hydrogens with engine='OpenMM',
        mode='pH' and return_report=True, including projection evidence.
    parent_selection : str, list, tuple or numpy.ndarray, default='all'
        Parent atom positions on the original system. Keep every new H on
        each selected parent once, in addition order. Empty selects none.
    coordinates : quantity, default=None
        Updated positions on the complete addition axis, shape (1, n_atoms, 3)
        or (n_atoms, 3) in length units. Only selected new H positions are
        copied. By default use the original placement.
    attribute_policy : str or dict, default='intersection'
        Pass 'strict' to reject losses or request 'preserve' for occupancy
        and b_factor in a dictionary. New observations are missing.
    syntax : str, default='MolSysMT'
        Language for the parent selection expression.
    return_report : bool, default=False
        Include the two correspondence maps and observation coverage.
    return_recorda : bool, default=False
        Return the usual result and its Recorda operation view.
    skip_digestion : bool, default=False
        Whether to skip argument digestion.

    Returns
    -------
    molecular system or dict
        Independent native MolSys. With return_report=True, a dictionary
        with molecular_system and report. The atom_map starts at the original
        source and addition_atom_map starts at the hydrogenated system. Both
        end at the returned system and use -1 for missing correspondences.

    Raises
    ------
    ArgumentError
        If an argument, selection or coordinate unit is invalid.
    StructuralInconsistencyError
        If an input changed, parentage is ambiguous, or coordinates are
        incomplete or nonfinite.

    Notes
    -----
    Existing coordinates, identifiers and chemical assignments stay fixed.
    Each new H receives a new native ID and one single covalent bond.
    This operation cannot transfer a change in formal charge, tautomer,
    heavy-atom bonding or virtual hydrogen inventory. Review the proposed
    chemistry and geometry before using a projected system. A supplied
    coordinate array must already follow the complete addition order.
    Even an empty selection records the operation on an independent copy.
    Attaching any H applies the terminal attachment policy to atom
    assignments, particle parameters and saved sets. Review dropped_attributes
    and parameterize the expanded inventory before a calculation.

    See Also
    --------
    add_missing_hydrogens : Generate the verified placement.
    add_terminal_atoms : Attach atoms to declared parents.

    Examples
    --------
    >>> import molsysmt as msm
    >>> source = msm.convert(msm.systems["Met-enkephalin"]["met_enkephalin.pdb"],
    ...                      selection='atom_type != "H"')
    >>> placement = msm.build.add_missing_hydrogens(source, pH=7.4, return_report=True)
    >>> projected = msm.build.apply_hydrogen_addition(source, placement,
    ...     parent_selection=[0], attribute_policy={"occupancy": "preserve",
    ...     "b_factor": "preserve"}, return_report=True)
    >>> projected["molecular_system"].get_n_atoms() > source.get_n_atoms()
    True

    .. admonition:: User guide

       See :ref:`Tutorial_Apply_Hydrogen_Addition`.

    .. versionadded:: 1.0.0
    """
    from ._hydrogen_projection import project

    if not isinstance(skip_digestion, bool):
        from molsysmt._private.argdigest.argument.skip_digestion import (
            digest_skip_digestion,
        )

        digest_skip_digestion(skip_digestion, caller=_CALLER)

    output, report = project(
        molecular_system,
        addition,
        parent_selection,
        coordinates,
        attribute_policy,
        syntax,
    )
    if captures_outputs():
        from molsysmt._recorda import _recorded_indices

        record_execution(
            "hydrogen_projection",
            method=report["method"],
            status=report["status"],
            source_atom_count=molecular_system.get_n_atoms(),
            addition_atom_count=addition["molecular_system"].get_n_atoms(),
            output_atom_count=output.get_n_atoms(),
            parent_source_atom_indices=_recorded_indices(
                report["selected_parent_source_atom_indices"]
            ),
            n_attached=len(report["attached_addition_atom_indices"]),
            n_skipped=len(report["skipped_addition_atom_indices"]),
            pH=report["addition_parameters"]["pH"],
            placement_policy=report["placement_policy"],
            addition_evidence=report["addition_evidence"],
            coordinate_evidence=report["coordinate_evidence"],
            attached_coordinates_nm_sha256=report["attached_coordinates_nm_sha256"],
            structural_attributes=report["structural_attributes"],
            attribute_policy=attribute_policy,
            dropped_attributes=report["dropped_attributes"],
            chemical_scope=report["chemical_scope"],
        )
    return {"molecular_system": output, "report": report} if return_report else output
