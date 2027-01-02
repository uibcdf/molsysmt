"""Compose complementary native domains behind the public conversion boundary."""


def topology_ordered_reference(item, form):
    """Identify readers that restrict an inventory in source atom order."""
    if form == "molsysmt.MolSys":
        return item.topology is not None
    return form in {
        "molsysmt.Topology",
        "file:h5msm",
        "molsysmt.H5MSMFileHandler",
        "file:pdb",
        "file:pdb.gz",
        "string:pdb_text",
        "molsysmt.PDBFileHandler",
        "file:mol2",
        "file:tpr",
    }


def needs_reference_projection(items, forms, target):
    """Resolve a reference and its trajectory before building a single external topology."""
    if len(forms) != 2 or target not in {
        "mdtraj.Topology",
        "mdtraj.Trajectory",
        "openmm.Topology",
        "openmm.Modeller",
    }:
        return False
    from molsysmt._private.structure_axis import structure_axis

    for index, form in enumerate(forms):
        if topology_ordered_reference(items[index], form) and supplies_only_structures(
            forms[1 - index]
        ):
            axis, counts = structure_axis(items, forms, caller="molsysmt.convert")
            return axis is not None and counts[index] in (0, 1) and counts[index] < axis
    return False


def supplies_only_structures(form):
    """Identify a coordinate provider with no independent inventory or chemistry."""
    from molsysmt.attribute import (
        is_chemical_state_attribute,
        is_structural_attribute,
        is_topological_attribute,
    )
    from molsysmt.form import _dict_modules

    capabilities = _dict_modules[form].attributes
    return capabilities.get("coordinates", False) and not any(
        supplied
        and (
            is_chemical_state_attribute(attribute, skip_digestion=True)
            or (
                is_topological_attribute(attribute, skip_digestion=True)
                and not is_structural_attribute(attribute, skip_digestion=True)
            )
        )
        for attribute, supplied in capabilities.items()
    )


def compose_mdtraj_gro(items, forms, selection, structure_indices, syntax):
    """Align a supplied MDTraj inventory with a GRO reader before restricting it."""
    from molsysmt._private.smonitor import StructuralInconsistencyError
    from molsysmt._private.variables import is_all
    from molsysmt._recorda import record_conversion
    from molsysmt.basic import select
    from molsysmt.form.mdtraj_GroTrajectoryFile.get_topological_attributes import (
        _topology,
    )
    from molsysmt.form.mdtraj_GroTrajectoryFile.to_molsysmt_MolSys import _assemble

    reader = items[forms.index("mdtraj.GroTrajectoryFile")]
    topology = items[forms.index("mdtraj.Topology")]
    source = _topology(reader)

    def labels(atom):
        group = atom.residue
        return (
            atom.name,
            atom.serial,
            atom.element,
            group.name,
            group.resSeq,
            group.index,
        )

    if topology.n_atoms != source.n_atoms or any(
        labels(a) != labels(b) for a, b in zip(topology.atoms, source.atoms)
    ):
        raise StructuralInconsistencyError(
            reason="The MDTraj topology and GRO reader must have matching ordered atoms.",
            caller="molsysmt.convert",
        )
    positions = selection
    if not is_all(selection):
        positions = select(
            reader,
            selection=selection,
            structure_indices=structure_indices,
            syntax=syntax,
        )
    record_conversion(
        forms,
        "molsysmt.MolSys",
        compose_mdtraj_gro,
        {"atom_indices": positions, "structure_indices": structure_indices},
    )
    return _assemble(reader, topology, positions, structure_indices, companion=True)


def compose_with_coordinate_source(items, forms, structure_indices):
    """Join explicit native chemistry with one coordinate-only foreign provider.

    The caller validates the original structure axis before this step. Consume
    its structure selection here, then apply atom selection to the assembled
    native result. Never discard a foreign inventory or chemical domain merely
    to make it fit this complementary-input route.
    """
    from molsysmt.basic import convert
    from molsysmt.native import (
        ChemicalStates,
        MolecularMechanics,
        Structures,
        Topology,
    )

    if "molsysmt.ChemicalStatesDict" in forms:
        items = [
            convert(item, to_form="molsysmt.ChemicalStates")
            if form == "molsysmt.ChemicalStatesDict"
            else item
            for item, form in zip(items, forms, strict=True)
        ]
    standalone = (Topology, ChemicalStates, Structures, MolecularMechanics)
    if not any(isinstance(item, ChemicalStates) for item in items):
        return None
    foreign = [
        index for index, item in enumerate(items) if not isinstance(item, standalone)
    ]
    if len(foreign) != 1:
        return None
    index = foreign[0]
    if not supplies_only_structures(forms[index]):
        return None
    providers = list(items)
    providers[index] = convert(
        items[index],
        to_form="molsysmt.Structures",
        structure_indices=structure_indices,
    )
    return _compose_standalone_domains(providers)


def _compose_standalone_domains(items):
    """Assemble explicit native providers; no chemical domain is inferred from topology."""
    from molsysmt._private.smonitor import StructuralInconsistencyError
    from molsysmt.basic import convert
    from molsysmt.native import (
        ChemicalStates,
        ChemicalStatesDict,
        MolecularMechanics,
        MolSys,
        Structures,
        Topology,
    )

    providers = (
        (Topology, "topology"),
        ((ChemicalStates, ChemicalStatesDict), "chemical_states"),
        (Structures, "structures"),
        (MolecularMechanics, "molecular_mechanics"),
    )
    domains = {}
    try:
        for item in items:
            name = next(name for cls, name in providers if isinstance(item, cls))
            if name in domains:
                raise ValueError(f"Complementary inputs repeat the {name} domain.")
            domains[name] = item
        mechanics = domains.pop("molecular_mechanics", None)
        for name in ("topology", "chemical_states"):
            if name in domains:
                domain = domains[name]
                domains[name] = (
                    convert(domain, to_form="molsysmt.ChemicalStates")
                    if isinstance(domain, ChemicalStatesDict)
                    else domain.copy()
                )
        result = MolSys._from_partial_domains(**domains)
        if mechanics is not None:
            if mechanics._atom_count() is not None:
                n_atoms = result._get_n_atoms()
                if n_atoms is None or mechanics._atom_count() != n_atoms:
                    raise ValueError(
                        "MolecularMechanics atom rows must match the complete declared atom domain."
                    )
            # Conversion/extraction owns independent copying and assignment-map
            # projection. Keep reports intact here; never certify/rebind them.
            result.molecular_mechanics = mechanics
        return result
    except ValueError as error:
        raise StructuralInconsistencyError(
            reason=str(error), caller="molsysmt.convert"
        ) from error


def compose_mechanics(items, forms, target):
    """Attach a complete mechanics domain before selecting or exporting atoms."""
    from molsysmt._private.h5msm import has_h5msm_path
    from molsysmt._private.mechanical_model import MECHANICS_FORMS
    from molsysmt._private.mechanics_parameters import ATOM_UNITS, SETTINGS
    from molsysmt._private.smonitor import StructuralInconsistencyError
    from molsysmt.native._mechanics_presence import has_stored_mechanics

    if (
        len(forms) != 2
        or "molsysmt.MolSys" not in forms
        or not MECHANICS_FORMS.intersection(forms)
        or (
            target
            not in {
                "molsysmt.MolSys",
                "parmed.Structure",
                "file:h5msm",
                *MECHANICS_FORMS,
            }
            and not has_h5msm_path(target)
        )
    ):
        return None
    carrier = forms.index("molsysmt.MolSys")
    source = items[carrier]
    companion = items[1 - carrier]
    if forms[1 - carrier] == "molsysmt.MolecularMechanicsDict":
        from molsysmt.form.molsysmt_MolecularMechanicsDict.to_molsysmt_MolecularMechanics import (
            to_molsysmt_MolecularMechanics,
        )

        companion = to_molsysmt_MolecularMechanics(companion)
    else:
        companion = companion.copy()
    size = source._get_n_atoms()
    for mechanics in (source.molecular_mechanics, companion):
        if (
            mechanics is not None
            and mechanics._atom_count() is not None
            and mechanics._atom_count() != size
        ):
            raise StructuralInconsistencyError(
                reason="Mechanical atom rows must match the complete MolSys atom axis.",
                caller="molsysmt.convert",
            )
    result = source.copy(deep=False)
    if not has_stored_mechanics(result.molecular_mechanics):
        result.molecular_mechanics = companion
        return result

    # The last contributor of a present field wins. A whole column and
    # the evidence for its origin must always travel together.
    first, last = (
        (result.molecular_mechanics, companion)
        if carrier == 0
        else (companion, result.molecular_mechanics)
    )
    if last.n_particles is not None:
        if first.n_particles is not None:
            raise StructuralInconsistencyError(
                reason="Two particle parameter tables require an explicit choice.",
                caller="molsysmt.convert",
            )
        first._particle_parameters = last._particle_parameters
    if last.n_parameter_sets:
        if first.n_parameter_sets:
            raise StructuralInconsistencyError(
                reason="Two parameter set collections require an explicit choice.",
                caller="molsysmt.convert",
            )
        first._parameter_sets = last._parameter_sets
    for name in SETTINGS:
        value = getattr(last, name)
        if value is not None:
            setattr(first, name, value)
    if last.atoms_ff is not None:
        for name in ATOM_UNITS:
            if name in last.atoms_ff:
                setattr(first, name, last.atoms_ff[name].array)
    for name, column in (
        ("partial_charge_assignment", "partial_charge"),
        ("atom_type_assignment", "atom_ff_type"),
    ):
        report = getattr(last, name)
        if report is not None:
            if (
                (last.atoms_ff is None or column not in last.atoms_ff)
                and first.atoms_ff is not None
                and column in first.atoms_ff
            ):
                raise StructuralInconsistencyError(
                    reason=f"Cannot attach a detached {name} to a different provider's values.",
                    caller="molsysmt.convert",
                )
            setattr(first, name, report)
    result.molecular_mechanics = first
    return result


def compose_partial_molsys(items):
    """Join declared shared axes before selection, without resolving conflicts.

    This bounded route handles complementary partial MolSys objects, including
    materialized H5MSM 0.5 files, and standalone native provider lists carrying
    MolecularMechanics or explicit Topology plus ChemicalStates (including a
    ChemicalStatesDict provider). The input list declares positional
    correspondence. Other combinations retain their routes.
    """
    from molsysmt._private.smonitor import StructuralInconsistencyError
    from molsysmt.native import (
        ChemicalStates,
        ChemicalStatesDict,
        MolecularMechanics,
        MolecularMechanicsDict,
        MolSys,
        Structures,
        Topology,
    )

    if isinstance(items, (list, tuple)) and len(items) >= 2:
        chemistry = (ChemicalStates, ChemicalStatesDict)
        standalone = (Topology, *chemistry, Structures, MolecularMechanics)

        if any(
            isinstance(item, (dict, MolecularMechanicsDict)) for item in items
        ) and any(
            isinstance(item, (Topology, *chemistry, Structures)) for item in items
        ):
            from molsysmt.form.molsysmt_MolecularMechanicsDict.is_form import (
                is_form as is_mechanics_dict,
            )

            if not all(
                isinstance(item, standalone) or (is_mechanics_dict(item) and item)
                for item in items
            ):
                return None
            from molsysmt.form.molsysmt_MolecularMechanicsDict.to_molsysmt_MolecularMechanics import (
                to_molsysmt_MolecularMechanics,
            )

            items = [
                to_molsysmt_MolecularMechanics(item)
                if is_mechanics_dict(item)
                else item
                for item in items
            ]
        if all(isinstance(item, standalone) for item in items) and (
            any(isinstance(item, MolecularMechanics) for item in items)
            or (
                any(isinstance(item, Topology) for item in items)
                and any(isinstance(item, chemistry) for item in items)
            )
        ):
            return _compose_standalone_domains(items)

    if (
        not isinstance(items, (list, tuple))
        or len(items) < 2
        or not all(isinstance(item, MolSys) for item in items)
        or any(
            all(
                getattr(item, name) is not None
                for name in ("topology", "chemical_states", "structures")
            )
            for item in items
        )
    ):
        return items

    domains, analyses = {}, {}
    state_indices = None
    try:
        for item in items:
            for name in ("topology", "chemical_states", "structures"):
                domain = getattr(item, name)
                if domain is not None:
                    if name in domains:
                        raise ValueError(
                            f"Complementary inputs repeat the {name} domain."
                        )
                    domains[name] = domain
            for name, analysis in item.interactions.items():
                if name in analyses:
                    raise ValueError(
                        f"Complementary inputs repeat interaction analysis {name!r}."
                    )
                analyses[name] = analysis
            from molsysmt.native._mechanics_presence import has_stored_mechanics

            if has_stored_mechanics(item.molecular_mechanics):
                if "molecular_mechanics" in domains:
                    raise ValueError(
                        "Complementary inputs repeat the molecular_mechanics domain."
                    )
                domains["molecular_mechanics"] = item.molecular_mechanics
            if item._structure_chemical_state_indices is not None:
                state_indices = item._structure_chemical_state_indices.copy()
        for name in ("topology", "chemical_states"):
            if name in domains:
                domains[name] = domains[name].copy()
        mechanics = domains.pop("molecular_mechanics", None)
        result = MolSys._from_partial_domains(
            **domains, interactions=analyses if state_indices is None else None
        )
        if mechanics is not None:
            if mechanics._atom_count() not in (None, result._get_n_atoms()):
                raise ValueError(
                    "MolecularMechanics atom rows must match the declared atom domain."
                )
        if state_indices is not None:
            result._set_structure_chemical_state_indices(state_indices)
            result.interactions = analyses
        if mechanics is not None:
            result.molecular_mechanics = mechanics
        return result
    except ValueError as error:
        raise StructuralInconsistencyError(
            reason=str(error),
            caller="molsysmt.convert",
        ) from error
