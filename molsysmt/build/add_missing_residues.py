import numpy as np
from smonitor import signal

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.residue_insertions import DIGEST_OPTIONS
from molsysmt._private.smonitor import StructuralInconsistencyError

from ._residue_insertion_plan import CALLER, plan_insertions


def _measurement_coverage(structures):
    from molsysmt.native._atom_attribute_projection import PARTIAL_ATOM_ATTRIBUTES

    coverage = {}
    for name in PARTIAL_ATOM_ATTRIBUTES:
        values = getattr(structures, name)
        if values is None:
            coverage[name] = {"status": "absent", "n_missing_entries": None}
        else:
            raw = (
                puw.get_value(values, to_unit="nm**2") if name == "b_factor" else values
            )
            missing = int(np.count_nonzero(np.isnan(raw)))
            coverage[name] = {
                "status": "partial" if missing else "complete",
                "n_missing_entries": missing,
            }
    return coverage


@signal(tags=["api", "build", "reconstruction"])
@arg_digest(**DIGEST_OPTIONS)
def add_missing_residues(
    molecular_system,
    missing_residues,
    residue_coordinates,
    *,
    detection_report=None,
    attribute_policy="intersection",
    return_report=False,
    skip_digestion=False,
):
    """Inserting standard amino-acid residues with caller-supplied coordinates.

    Parameters
    ----------
    molecular_system : molecular system
        Input convertible to a native MolSys with one coordinate structure,
        a group and chain inventory, and one chemical state.
    missing_residues : dict
        Mapping of ``(chain_index, insertion_position)`` to ordered residue
        names, as returned by ``get_missing_residues()``. Positions are on the
        observed input chain before any insertions. The end position appends
        to the chain.
    residue_coordinates : dict
        The same position keys, with one atom-name mapping per listed residue.
        Each value in an atom-name mapping is a length quantity with shape
        ``(3,)``. Supply every standard heavy atom. OXT may be supplied on
        the final new residue of a C-terminal insertion.
    detection_report : dict or None, default=None
        Optional report from ``get_missing_residues(return_report=True)`` on a
        selection of the supplied input. It declares the source chains and
        flanking groups. The selection must have retained every observed
        group of each edited chain. Declared reference labels supply group IDs
        when available. Otherwise the operation allocates unused numeric labels.
    attribute_policy : str or dict, default='intersection'
        'intersection' drops attributes that cannot cover the edited atom axis.
        'strict' rejects these losses. A dictionary such as
        {'b_factor': 'preserve', 'occupancy': 'preserve'} keeps the named
        measurements on retained atoms and gives generated atoms NaN. Other
        attributes follow 'intersection'.
    return_report : bool, default=False
        Return the new system together with its insertion and geometry report.
    skip_digestion : bool, default=False
        Skip argument digestion for already validated inputs.

    Returns
    -------
    molsysmt.MolSys or dict
        A new native system. With ``return_report=True``, the dictionary contains
        ``molecular_system`` and ``report``. The report includes a composable
        ``atom_map``, group correspondence, new peptide bonds, removed terminal
        atoms and replaced bonds, and measurements of the supplied geometry.
        The `structural_attributes` entry describes B-factor and occupancy
        coverage as 'absent', 'partial' or 'complete', with the number of
        missing entries for each present array.

    Raises
    ------
    ArgumentError
        If a gap, a detection report or its coordinates violate the input contract.
    StructuralInconsistencyError
        If the source lacks the required domains, an anchor has incompatible
        connectivity, or the strict attribute policy refuses a loss.

    Notes
    -----
    Retained atoms preserve their coordinates. The operation rewires the
    junction explicitly, removes obsolete OXT and terminal hydrogens where
    applicable, and records these atom removals. The output state marks
    connectivity as partial and retains unassigned endpoint chemistry.
    Supplied coordinates are measured and retained as provided. Heavy-atom
    closeness and junction geometry are diagnostic observations. The
    insertion and its evidence are retained in native preparation history.
    Preserved B factors retain squared-length units. Occupancies are
    dimensionless. The public query returns NaN for missing entries in a
    present array and None for an absent attribute.

    See Also
    --------
    get_missing_residues
        Locate reference-sequence gaps and report their source axes.
    assess_peptide_junctions
        Measure peptide junction geometry before or after an edit.

    Examples
    --------
    >>> import molsysmt as msm
    >>> reference = msm.build.build_peptide("AlaGlyVal")
    >>> source = msm.extract(reference, selection="group_index!=1")
    >>> indices = msm.select(reference, selection='group_index==1 and atom_type!="H"')
    >>> names = msm.get(reference, selection=indices, atom_name=True)
    >>> points = reference.structures.get_coordinates(indices=indices)[0]
    >>> geometry = {(0, 1): [dict(zip(names, points, strict=True))]}
    >>> restored = msm.build.add_missing_residues(source, {(0, 1): ["GLY"]}, geometry)
    >>> restored.topology.groups["group_name"].tolist()
    ['ALA', 'GLY', 'VAL']
    >>> import numpy as np
    >>> source.structures.occupancy = np.ones((1, source.topology.n_atoms))
    >>> preserved = msm.build.add_missing_residues(
    ...     source, {(0, 1): ["GLY"]}, geometry,
    ...     attribute_policy={"occupancy": "preserve"}, return_report=True,
    ... )
    >>> preserved["report"]["structural_attributes"]["occupancy"]["status"]
    'partial'

    .. admonition:: User guide

       :ref:`Tutorial_Add_missing_residues`

    .. versionadded:: 0.24.0
    """
    from molsysmt.basic import convert
    from molsysmt.native import MolSys

    source = (
        molecular_system
        if isinstance(molecular_system, MolSys)
        else convert(molecular_system, to_form="molsysmt.MolSys")
    )
    if (
        source.topology is None
        or source.structures is None
        or source.structures.n_structures != 1
        or source.structures._coordinates is None
        or source.chemical_states is None
        or source.chemical_states.n_chemical_states != 1
    ):
        raise StructuralInconsistencyError(
            reason="Residue insertion requires a topology, one coordinate structure and one chemical state.",
            caller=CALLER,
        )
    plans = plan_insertions(
        source.topology, missing_residues, residue_coordinates, detection_report
    )
    if not plans:
        output = source.copy()
        if not return_report:
            return output
        from molsysmt._private.reconstruction import expansion

        atoms = range(source.topology.n_atoms)
        groups = np.arange(source.topology.n_groups, dtype=np.int64)
        report = dict(
            schema="molsysmt.residue_insertion@1",
            status="unchanged",
            atom_map=expansion(source, output, atoms, []),
            source_to_output_group_indices=groups,
            output_to_source_group_indices=groups.copy(),
            structural_attributes=_measurement_coverage(output.structures),
            geometry=None,
            insertions=[],
        )
        return dict(molecular_system=output, report=report)

    from molsysmt import __version__
    from molsysmt._private.preparation_history import append_report
    from molsysmt._private.reconstruction import template_evidence

    from ._residue_insertion import insert
    from .assess_peptide_junctions import assess_peptide_junctions

    output, report = insert(source, plans, attribute_policy)
    geometry = assess_peptide_junctions(
        output,
        report["introduced_group_pairs"],
        selection=report["generated_atom_indices"],
    )
    templates = {
        residue.name: residue.template for plan in plans for residue in plan.residues
    }
    report.update(
        schema="molsysmt.residue_insertion@1",
        status="changed",
        method="explicit_residue_coordinates",
        coordinate_evidence="supplied_by_caller",
        coordinate_unit="nm",
        geometry=geometry,
        structural_attributes=_measurement_coverage(output.structures),
        templates=[template_evidence(name, value) for name, value in templates.items()],
        software={"molsysmt": __version__},
    )
    append_report(output.chemical_states._states[0], report, 0)
    if return_report:
        return dict(molecular_system=output, report=report)
    return output
