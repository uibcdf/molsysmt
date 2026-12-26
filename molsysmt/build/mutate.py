from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import (
    NotImplementedMethodError,
)
from molsysmt._recorda import recorded_call


@recorded_call("molsysmt.build.mutate", "molecular_preparation")
@signal(tags=["build", "mutation"])
@arg_digest()
def mutate(
    molecular_system,
    mutations=None,
    keys="group_index",
    selection="all",
    syntax="MolSysMT",
    engine="MolSysMT",
    *,
    attribute_policy="intersection",
    return_report=False,
    return_recorda=False,
    skip_digestion=False,
):
    """
    Applying amino-acid substitutions with explicit reconstruction limits.

    This function replaces specified residues with different amino acids, rebuilds
    supported missing heavy atoms, and re-adds hydrogens when present in the input.
    The native engine can return an incomplete target group with an explicit
    warning; inspect its remaining heavy-atom inventory. The mutated structure
    is returned in the same form as the input.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    mutations : dict, str, list or tuple, default=None
        Target substitutions as a group-keyed dictionary or mutation strings
        such as ``"VAL-1-GLY"`` (source name, group ID and target name).
        Required unless an empty dictionary or list is supplied for a copy.
    keys : str, default='group_index'
        Dictionary key meaning: ``group_index``, ``group_id`` or ``group_name``.
        Group indices are positions; group IDs are literal string labels.
        Use ``keys='group_name'`` explicitly for name-keyed dictionaries.
    selection : str, list, tuple, or numpy.ndarray, default='all'
        Atom selection restricting every mutation specification. Selecting any
        atom enables its entire group. Integers are atom indices; a Boolean mask
        has one entry per source atom. Repeated atoms enable each group once.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    engine : str, default='MolSysMT'
        Reconstruction engine: ``MolSysMT`` for bounded native placement or
        ``PDBFixer`` for that optional provider's reconstruction.
    attribute_policy : str or dict, default='intersection'
        Use the native reconstruction policy. Request 'preserve' for
        occupancy or b_factor in a dictionary to copy retained observations
        and fill generated sites with NaN. Absent fields stay absent.
    return_report : bool, default=False
        Return the original-to-final atom map and substitution evidence.
        Reports and custom policies require a native MolSys without
        hydrogens, one chemical state and the MolSysMT engine.
    return_recorda : bool, default=False
        Return the ordinary result alongside its Recorda operation view.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
        Keyword-only; safety-critical target checks still apply.

    Returns
    -------
    molecular system, dict or tuple
        A new molecular system with target amino-acid names and supported heavy
        atoms rebuilt. Unsupported native gaps remain missing with a warning.
        Hydrogens are re-added if the original system contained them. Returned
        in the same form as the input; the source is unchanged.
        Empty or disjoint valid requests return an independent copy without
        invoking reconstruction. With return_report, the dictionary contains
        molecular_system and report. The molsysmt.atom_map@1 report uses
        -1 for deleted source atoms and generated output atoms. Group maps
        refer to occurrences. The preparation history archives the report
        when a report or a custom policy is requested.


    Raises
    ------
    ArgumentError
        If atom/group indices, mutation names or string specifications are
        invalid, a group ID is unknown, or target substitutions conflict.
    ArgumentChoiceError
        If a selected mutation string's source name differs from the actual
        group name.

    StructuralInconsistencyError
        If an ID identifies several selected groups, or the optional provider's
        chain/ID addressing cannot distinguish the requested group. The native
        engine also refuses removal of an intergroup covalent link.

    NotImplementedMethodError
        Raised if the requested ``engine`` is not supported.


    Notes
    -----
    Selection is resolved once on the source atom axis. Every request is
    intersected with its enabled groups, including index-keyed requests.
    Unmatched source-name keys are ignored. Unknown group IDs and out-of-range
    group indices are errors, even when selection is empty. Source-name checks
    apply to selected string requests. Selected ambiguous IDs require a narrower
    selection. Identical repeated substitutions are deduplicated; conflicting
    targets for one selected group are rejected before engine edits.

    Target amino-acid names are converted to uppercase. Native mutation retains
    the observed backbone and delegates side-chain reconstruction to
    ``add_missing_heavy_atoms(side_chain_method='rotamer')`` on target groups.
    It evaluates rotamer centers from the Top8000 reference in frequency order.
    Geometry and short contacts are evaluated separately in each structure.
    Proline placement checks ring closure against the observed backbone and
    the preceding peptide attachment, when present.
    The internal isoleucine layout names its distal carbon CD1 and checks
    handedness at both CA and CB during rotamer placement.
    The native preparation history records the heavy-atom completion stage.
    Inspect the remaining inventory with ``get_missing_heavy_atoms`` if placement
    emits an ``UnassessedResidueWarning``. Resolve covalent links such as a
    disulfide explicitly before substituting the linked residue.

    The explicit ``PDBFixer`` engine uses ``applyMutations``,
    ``findMissingResidues``, ``findMissingAtoms`` and ``addMissingAtoms``.
    It can reconstruct inventories outside native coverage; matching atom counts
    does not independently validate those coordinates. No automatic engine
    fallback is performed.
    PDBFixer requires non-negative integer target IDs and unique integer IDs
    among groups sharing an addressed chain ID; ambiguous addresses are refused.
    Its PDB-text conversion rounds retained coordinates to 0.001 angstrom.
    For a native MolSys the PDBFixer rebuild retains independent mechanical
    requests. A warning lists discarded atom parameters, assignment reports,
    particle parameters and saved sets. A request without target groups
    returns a copy with the original model. On a round trip with separate
    native mechanics, PDBFixer leaves requests on their corresponding outputs.
    PDBFixer heavy-atom repair and hydrogen completion in either engine retain
    their whole-system scope: selection restricts substitutions, not every
    possible repair. Native heavy-atom repair is restricted to target groups.

    See Also
    --------
    molsysmt.build.get_missing_heavy_atoms
        Inspecting unresolved heavy-atom inventories after mutation.
    molsysmt.build.add_missing_heavy_atoms
        Reconstructing gaps within the selected engine's geometric coverage.

    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.build.build_peptide('AlaValPro')
    >>> new_molsys = msm.build.mutate(molsys, mutations={1: 'GLY'})
    >>> msm.get(new_molsys, element='group', group_name=True)
    ['ALA', 'GLY', 'PRO']
    >>> msm.build.get_missing_heavy_atoms(new_molsys)
    {}
    >>> atom_indices = msm.select(molsys, 'group_index==1')
    >>> new_molsys = msm.build.mutate(molsys, {'VAL': 'GLY'},
    ...     keys='group_name', selection=atom_indices[:1])
    >>> msm.get(new_molsys, element='group', group_name=True)
    ['ALA', 'GLY', 'PRO']

    >>> new_molsys = msm.build.mutate(molsys, mutations={1: 'TRP'})
    >>> msm.build.get_missing_heavy_atoms(new_molsys)
    {}

    >>> heavy = msm.extract(molsys, selection='atom_type != "H"')
    >>> result = msm.build.mutate(heavy, {1: "GLY"}, return_report=True)
    >>> report = result["report"]
    >>> report["n_source_atoms"] == heavy.get_n_atoms()
    True
    >>> report["removed_source_atom_indices"].size
    3

    .. admonition:: User guide

       See :ref:`Tutorial_Mutate` for mutation specifications and reconstruction limits.

    .. versionadded:: 0.6.0b0
    """

    from molsysmt.basic import contains, convert, copy, get_form
    from molsysmt.build._mutation_report import mapped_mutation, record_mutation
    from molsysmt.build._mutation_targets import resolve_mutation_targets

    if engine not in ("MolSysMT", "PDBFixer"):
        raise NotImplementedMethodError
    targets = resolve_mutation_targets(
        molecular_system, mutations, keys, selection, syntax
    )
    mapped = return_report or attribute_policy != "intersection"
    if mapped and (
        engine != "MolSysMT"
        or get_form(molecular_system) != "molsysmt.MolSys"
        or molecular_system.chemical_states is None
        or molecular_system.chemical_states.n_chemical_states != 1
        or molecular_system.structures is None
        or contains(molecular_system, selection='atom_type=="H"')
    ):
        raise NotImplementedMethodError(
            method="Mapped mutation",
            caller="molsysmt.build.mutate",
            message="Mutation reports and custom policies require a native MolSys without hydrogens, one chemical state and the MolSysMT engine.",
        )
    if not targets:
        output = copy(molecular_system)
        if mapped:
            result = mapped_mutation(
                molecular_system, output, targets, None, attribute_policy
            )
            return result if return_report else output
        record_mutation(engine, targets, attribute_policy)
        return output
    group_indices, to_group_names = map(list, zip(*targets))

    if engine == "PDBFixer":
        from molsysmt.build._mechanical_rebuild import transfer_after_rebuild
        from molsysmt.build._mutation_targets import pdbfixer_mutation_arguments

        form_in = get_form(molecular_system)
        had_h = contains(molecular_system, selection='atom_type=="H"')
        tmp_molecular_system = convert(molecular_system, to_form="pdbfixer.PDBFixer")

        arguments = pdbfixer_mutation_arguments(tmp_molecular_system, targets)
        for mutation_string, in_chain_id in arguments:
            tmp_molecular_system.applyMutations([mutation_string], in_chain_id)

        tmp_molecular_system.findMissingResidues()
        tmp_molecular_system.findMissingAtoms()
        tmp_molecular_system.addMissingAtoms()

        if had_h:
            tmp_molecular_system.addMissingHydrogens(7.4)

        tmp_molecular_system = convert(tmp_molecular_system, to_form=form_in)

        transfer_after_rebuild(
            molecular_system,
            tmp_molecular_system,
            engine=engine,
            caller="molsysmt.build.mutate",
        )
        record_mutation(engine, targets, attribute_policy, with_hydrogens=had_h)
        return tmp_molecular_system

    elif engine == "MolSysMT":
        from molsysmt.build._mutation_targets import (
            check_removed_crosslinks,
            remove_side_chains,
        )
        from molsysmt.build.add_missing_heavy_atoms import add_missing_heavy_atoms
        from molsysmt.build.add_missing_hydrogens import add_missing_hydrogens

        # Backbone heavy atoms that are kept across any amino-acid mutation.
        # OXT is retained when present (C-terminal residues).
        _BACKBONE_HEAVY = frozenset({"N", "CA", "C", "O", "OXT"})

        # ── convert to native form ───────────────────────────────────────────
        form_in = get_form(molecular_system)
        had_h = not mapped and contains(molecular_system, selection='atom_type=="H"')
        tmp = convert(molecular_system, to_form="molsysmt.MolSys", skip_digestion=True)

        atoms = tmp.topology.atoms
        atoms_to_remove = atoms.index[
            atoms.group_index.isin(group_indices)
            & ~atoms.atom_name.isin(_BACKBONE_HEAVY)
        ].tolist()
        check_removed_crosslinks(tmp, atoms_to_remove)
        # Rename groups only after checking their covalent links.
        for group_index, new_name in zip(group_indices, to_group_names):
            tmp.topology.groups.at[group_index, "group_name"] = new_name
            tmp.topology.groups.at[group_index, "group_type"] = "amino acid"
        tmp.topology._groups_dirty = True

        tmp, retained = remove_side_chains(tmp, atoms_to_remove)

        can_report = (
            tmp.chemical_states is not None
            and tmp.chemical_states.n_chemical_states == 1
            and tmp.structures is not None
        )
        reconstructed = add_missing_heavy_atoms(
            tmp,
            selection=group_indices,
            engine="MolSysMT",
            side_chain_method="rotamer",
            return_report=can_report,
            attribute_policy=attribute_policy,
        )
        tmp = reconstructed["molecular_system"] if can_report else reconstructed

        if mapped:
            result = mapped_mutation(
                molecular_system,
                tmp,
                targets,
                retained,
                attribute_policy,
                reconstructed["report"],
            )
            return result if return_report else tmp

        # Re-add hydrogens if original system had them.
        if had_h:
            tmp = add_missing_hydrogens(tmp, engine="MolSysMT")

        output = convert(tmp, to_form=form_in, skip_digestion=True)
        record_mutation(engine, targets, attribute_policy, with_hydrogens=had_h)
        return output

    else:
        raise NotImplementedMethodError
