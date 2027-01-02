"""Building capability- and instance-aware chemical conversion preflight reports."""

from molsysmt.basic.conversion_report import ConversionIssue, ConversionReport

from .charmm_composition import is_psf_crd_pair
from .sequence_conversion import (
    SEQUENCE_FILES,
    TEXT,
    TEXT_PROJECTIONS,
    audit_record,
    audit_text,
    unsupported_axis,
)
from .smiles_conversion import SMILES, audit_smiles, unsupported_smiles_axis

_CHEMICAL_ATTRIBUTES = (
    "isotope",
    "formal_charge",
    "atom_is_aromatic",
    "n_unpaired_electrons",
    "n_implicit_hydrogens",
    "n_explicit_hydrogens",
    "allows_implicit_hydrogens",
    "atom_stereochemistry",
    "bond_id",
    "bond_order",
    "fractional_bond_order",
    "bond_type",
    "bond_is_aromatic",
    "bond_is_conjugated",
    "bond_stereochemistry",
    "bond_stereo_atom_indices",
    "bond_donor_atom_index",
    "bond_acceptor_atom_index",
    "bond_joins_components",
    "bond_evidence",
    "connectivity_completeness",
    "component_completeness",
    "component_evidence",
)

# Static route coverage is deliberately conservative. A pair belongs here only
# after its complete source semantics are traversed by the preflight and covered
# by executable evidence. Stage A2 activates native declarative pairs as their
# schema-driven audits land.
_STRUCTURES_TO_STRUCTURES_DICT_PROFILE = {
    "directly_preserved": frozenset(
        {
            "structure_id",
            "time",
            "box",
            "coordinates",
            "velocities",
            "occupancy",
            "b_factor",
            "alternate_location",
            "temperature",
            "potential_energy",
            "kinetic_energy",
        }
    ),
    "derived_without_loss": frozenset(
        {
            "atom_index",
            "n_atoms",
            "structure_index",
            "box_shape",
            "box_angles",
            "box_lengths",
            "box_volume",
            "n_structures",
        }
    ),
    "covered_by_dependencies": {
        "n_bioassemblies": "bioassembly",
        "total_energy": ("potential_energy", "kinetic_energy"),
    },
    "loss_candidates": ("bioassembly",),
}

_TOPOLOGY_TO_TOPOLOGY_DICT_PROFILE = {
    "directly_preserved": frozenset(
        {
            "atom_id",
            "atom_name",
            "atom_type",
            "isotope",
            "group_id",
            "group_name",
            "group_type",
            "chain_id",
            "chain_name",
            "chain_type",
            "molecule_id",
            "molecule_name",
            "molecule_type",
            "entity_id",
            "entity_name",
            "entity_type",
        }
    ),
    "derived_without_loss": frozenset(
        {
            "atom_index",
            "group_index",
            "chain_index",
            "molecule_index",
            "entity_index",
            "n_atoms",
            "n_groups",
            "n_chains",
            "n_molecules",
            "n_entities",
            "n_amino_acids",
            "n_nucleotides",
            "n_ions",
            "n_waters",
            "n_small_molecules",
            "n_peptides",
            "n_proteins",
            "n_dnas",
            "n_rnas",
            "n_lipids",
            "n_polysaccharides",
            "n_saccharides",
        }
    ),
    "covered_by_dependencies": {},
    "loss_candidates": (),
}

_MOLSYS_TO_MOLSYS_DICT_PROFILE = {
    "directly_preserved": (
        _TOPOLOGY_TO_TOPOLOGY_DICT_PROFILE["directly_preserved"]
        | frozenset(
            {
                "structure_id",
                "time",
                "box",
                "coordinates",
                "allows_implicit_hydrogens",
                "alternate_location",
                "atom_is_aromatic",
                "atom_stereochemistry",
                "b_factor",
                "bioassembly",
                "bond_acceptor_atom_index",
                "bond_donor_atom_index",
                "bond_evidence",
                "bond_id",
                "bond_index",
                "bond_is_aromatic",
                "bond_is_conjugated",
                "bond_joins_components",
                "bond_order",
                "bond_stereo_atom_indices",
                "bond_stereochemistry",
                "bond_type",
                "bonded_atom_pairs",
                "bonded_atoms",
                "chemical_state_id",
                "chemical_state_index",
                "component_completeness",
                "component_evidence",
                "component_id",
                "component_index",
                "component_name",
                "component_type",
                "connectivity_completeness",
                "formal_charge",
                "fractional_bond_order",
                "inner_bond_index",
                "inner_bonded_atom_pairs",
                "inner_bonded_atoms",
                "kinetic_energy",
                "n_bonds",
                "n_chemical_states",
                "n_components",
                "n_explicit_hydrogens",
                "n_implicit_hydrogens",
                "n_inner_bonds",
                "n_unpaired_electrons",
                "occupancy",
                "potential_energy",
                "reference_chemical_state_index",
                "structure_chemical_state_index",
                "temperature",
                "velocities",
            }
        )
    ),
    "derived_without_loss": (
        _TOPOLOGY_TO_TOPOLOGY_DICT_PROFILE["derived_without_loss"]
        | frozenset(
            {
                "structure_index",
                "box_shape",
                "box_angles",
                "box_lengths",
                "box_volume",
                "n_structures",
            }
        )
    ),
    "covered_by_dependencies": {
        **_TOPOLOGY_TO_TOPOLOGY_DICT_PROFILE["covered_by_dependencies"],
        "n_bioassemblies": "bioassembly",
        "total_energy": ("potential_energy", "kinetic_energy"),
        "n_particles": "particle_parameters",
    },
    "loss_candidates": (
        "n_parameter_sets",
        "particle_parameters",
        "partial_charge",
        "atom_ff_type",
        "forcefield",
        "non_bonded_method",
        "cutoff_distance",
        "switch_distance",
        "dispersion_correction",
        "ewald_error_tolerance",
        "hydrogen_mass",
        "constraints",
        "flexible_constraints",
        "water_model",
        "rigid_water",
        "implicit_solvent",
        "solute_dielectric",
        "solvent_dielectric",
        "salt_concentration",
        "kappa",
    ),
}

_DECLARED_CAPABILITY_PROJECTION_PROFILE = {
    "mode": "declared_capability_projection",
}

_MOLSYS_TO_BUILDER_PROFILE = {
    "mode": "molsys_to_builder",
}

_BUILDER_TO_MOLSYS_DICT_PROFILE = {
    "mode": "builder_to_molsysdict",
}

_PDB_WRITE_PROFILE = {
    "mode": "pdb_write",
}

_PDB_READ_PROFILE = {
    "mode": "pdb_read",
}

_COORDINATE_TRAJECTORY_PROFILE = {
    "mode": "coordinate_trajectory",
}

_XTC_WRITE_PROFILE = {
    "mode": "xtc_write",
}

_H5MSM_TO_STRUCTURES_PROFILE = {
    "mode": "h5msm_to_structures",
}

_CONVERSION_AUDIT_PROFILES = {
    ("file:mdcrd", "molsysmt.MDCRDFileHandler"): {"mode": "mdcrd_binding"},
    ("molsysmt.MDCRDFileHandler", "molsysmt.MDCRDFileHandler"): {
        "mode": "mdcrd_binding"
    },
    ("file:mdcrd", "molsysmt.Structures"): {"mode": "mdcrd_values"},
    ("molsysmt.MDCRDFileHandler", "molsysmt.Structures"): {"mode": "mdcrd_values"},
    ("openmm.CharmmCrdFile", "molsysmt.MolSys"): {"mode": "charmm_crd_reader"},
    (
        "molsysmt.MolSys",
        "molsysmt.StructuresDict",
    ): _DECLARED_CAPABILITY_PROJECTION_PROFILE,
    # Each writer uses the same selected payload as its dictionary adapter.
    (
        "molsysmt.Structures",
        "file:structures_yaml",
    ): _STRUCTURES_TO_STRUCTURES_DICT_PROFILE,
    ("molsysmt.Topology", "file:topology_yaml"): _TOPOLOGY_TO_TOPOLOGY_DICT_PROFILE,
    ("molsysmt.MolSys", "file:molsys_yaml"): _MOLSYS_TO_MOLSYS_DICT_PROFILE,
    ("molsysmt.MolSys", "file:xtc"): _XTC_WRITE_PROFILE,
    ("molsysmt.Structures", "file:xtc"): _XTC_WRITE_PROFILE,
    (
        "molsysmt.Structures",
        "molsysmt.StructuresDict",
    ): _STRUCTURES_TO_STRUCTURES_DICT_PROFILE,
    (
        "molsysmt.Topology",
        "molsysmt.TopologyDict",
    ): _TOPOLOGY_TO_TOPOLOGY_DICT_PROFILE,
    (
        "molsysmt.MolSys",
        "molsysmt.MolSysDict",
    ): _MOLSYS_TO_MOLSYS_DICT_PROFILE,
    (
        "molsysmt.MolSys",
        "molsysmt.TopologyDict",
    ): _DECLARED_CAPABILITY_PROJECTION_PROFILE,
    (
        "molsysmt.MolSysBuilder",
        "molsysmt.TopologyDict",
    ): _DECLARED_CAPABILITY_PROJECTION_PROFILE,
    (
        "molsysmt.MolSys",
        "molsysmt.Topology",
    ): _DECLARED_CAPABILITY_PROJECTION_PROFILE,
    (
        "molsysmt.MolSys",
        "molsysmt.Structures",
    ): _DECLARED_CAPABILITY_PROJECTION_PROFILE,
    (
        "molsysmt.Topology",
        "molsysmt.MolSys",
    ): _DECLARED_CAPABILITY_PROJECTION_PROFILE,
    (
        "molsysmt.Structures",
        "molsysmt.MolSys",
    ): _DECLARED_CAPABILITY_PROJECTION_PROFILE,
    (
        "molsysmt.StructuresDict",
        "molsysmt.MolSys",
    ): _DECLARED_CAPABILITY_PROJECTION_PROFILE,
    (
        "molsysmt.StructuresDict",
        "molsysmt.Topology",
    ): _DECLARED_CAPABILITY_PROJECTION_PROFILE,
    (
        "molsysmt.MolSys",
        "molsysmt.MolSysBuilder",
    ): _MOLSYS_TO_BUILDER_PROFILE,
    (
        "molsysmt.MolSysBuilder",
        "molsysmt.MolSys",
    ): _DECLARED_CAPABILITY_PROJECTION_PROFILE,
    (
        "molsysmt.MolSysBuilder",
        "molsysmt.MolSysDict",
    ): _BUILDER_TO_MOLSYS_DICT_PROFILE,
    (
        "molsysmt.MolSysDict",
        "molsysmt.MolSysBuilder",
    ): _DECLARED_CAPABILITY_PROJECTION_PROFILE,
    ("molsysmt.MolSys", "string:pdb_text"): _PDB_WRITE_PROFILE,
    ("molsysmt.MolSys", "file:pdb"): _PDB_WRITE_PROFILE,
    ("file:h5msm", "molsysmt.Structures"): _H5MSM_TO_STRUCTURES_PROFILE,
    (
        "molsysmt.H5MSMFileHandler",
        "molsysmt.Structures",
    ): _H5MSM_TO_STRUCTURES_PROFILE,
}

for _pdb_source_form in (
    "file:pdb",
    "string:pdb_text",
    "molsysmt.PDBFileHandler",
):
    for _pdb_target_form in (
        "molsysmt.MolSys",
        "molsysmt.Topology",
        "molsysmt.Structures",
    ):
        _CONVERSION_AUDIT_PROFILES[(_pdb_source_form, _pdb_target_form)] = (
            _PDB_READ_PROFILE
        )

del _pdb_source_form, _pdb_target_form

for _coordinate_pair in (
    ("XYZ", "XYZ"),
    ("XYZ", "molsysmt.MolecularMechanics"),
    ("file:xyznpy", "file:xyznpy"),
    ("file:xyz", "file:xyz"),
    ("file:xyznpy", "molsysmt.Structures"),
    ("file:xyznpy", "molsysmt.MolSys"),
    ("file:xyz", "molsysmt.Structures"),
    ("file:xyz", "molsysmt.MolSys"),
    ("XYZ", "molsysmt.Structures"),
    ("XYZ", "molsysmt.MolSys"),
    ("XYZ", "molsysmt.Topology"),
    ("XYZ", "file:xyznpy"),
    ("file:xyznpy", "XYZ"),
    ("file:xyz", "XYZ"),
    ("file:dcd", "molsysmt.Structures"),
    ("file:dcd", "molsysmt.MolSys"),
    ("file:dcd", "file:h5msm"),
    ("mdtraj.DCDTrajectoryFile", "molsysmt.Structures"),
    ("mdtraj.DCDTrajectoryFile", "molsysmt.MolSys"),
    ("file:xtc", "molsysmt.Structures"),
    ("file:xtc", "mdtraj.Trajectory"),
    ("file:xtc", "file:h5msm"),
    ("mdtraj.XTCTrajectoryFile", "molsysmt.Structures"),
):
    _CONVERSION_AUDIT_PROFILES[_coordinate_pair] = _COORDINATE_TRAJECTORY_PROFILE

del _coordinate_pair

_EXHAUSTIVE_AUDIT_PAIRS = frozenset(_CONVERSION_AUDIT_PROFILES) | TEXT_PROJECTIONS


def get_conversion_audit_scopes(source_form, target_form):
    """Returning the statically supported preflight scopes for a form pair."""
    from .conversion_route import (
        is_mdtraj_gro_pair,
        mdtraj_native_inventory,
        mdtraj_reader_projection,
    )

    pair = (source_form, target_form)
    if pair in _EXHAUSTIVE_AUDIT_PAIRS:
        return ("all",)
    if mdtraj_native_inventory(source_form, target_form) or is_mdtraj_gro_pair(
        source_form, target_form
    ):
        scopes = ("chemical_state", "topology", "source_metadata")
        return scopes if source_form == "mdtraj.Topology" else (*scopes, "structures")
    if mdtraj_reader_projection(source_form, target_form):
        return ("chemical_state", "topology", "structures", "source_metadata")
    if source_form == target_form:
        return ("representation",)
    return ("chemical_state",)


def is_conversion_audit_exhaustive(source_form, target_form):
    """Returning whether static preflight coverage is exhaustive for a pair."""

    return (source_form, target_form) in _EXHAUSTIVE_AUDIT_PAIRS


def _audit_parmed_export(item, source_form, selection, structure_indices, syntax):
    """Inspect the bounded native/OpenMM provider limitations before creation."""
    from molsysmt._private.variables import is_all
    from molsysmt.form.parmed_Structure._from_native import export_limitations

    if is_all(selection):
        atom_indices = "all"
    else:
        from molsysmt.basic import select

        atom_indices = select(
            item, selection=selection, syntax=syntax, skip_digestion=True
        )
    if source_form == "openmm.Topology":
        from molsysmt.form.openmm_Topology.extract import extract
        from molsysmt.form.parmed_Structure._from_native import (
            openmm_export_limitations,
        )

        selected = extract(
            item, atom_indices=atom_indices, copy_if_all=False, skip_digestion=True
        )
        limitations = openmm_export_limitations(selected)
    else:
        selected = item.extract(
            atom_indices=atom_indices,
            **(
                {"structure_indices": structure_indices}
                if source_form == "molsysmt.MolSys"
                else {}
            ),
            copy_if_all=False,
            skip_digestion=True,
        )
        is_molsys = source_form == "molsysmt.MolSys"
        limitations = export_limitations(
            selected.topology if is_molsys else selected,
            selected.chemical_states if is_molsys else None,
            selected.structures if is_molsys else None,
            selected.molecular_mechanics if is_molsys else None,
        )
        if is_molsys:
            from molsysmt.form.parmed_Structure._from_native import (
                state_association_limitations,
            )

            limitations.extend(state_association_limitations(selected))
            structures = selected.structures
            if structures is not None:
                for attribute in (
                    "structure_id",
                    "time",
                    "velocities",
                    "b_factor",
                    "occupancy",
                    "alternate_location",
                    "bioassembly",
                    "temperature",
                    "potential_energy",
                    "kinetic_energy",
                ):
                    if getattr(structures, attribute, None) is not None:
                        limitations.append(
                            (
                                attribute,
                                f"This ParmEd export does not preserve native {attribute} data.",
                                "structures",
                            )
                        )
    return [
        ConversionIssue(
            attribute=attribute, reason=reason, kind="adapter_limitation", scope=scope
        )
        for attribute, reason, scope in limitations
    ]


def _single_source(molecular_system, from_form):
    if isinstance(from_form, (list, tuple)):
        return None, tuple(from_form)
    return molecular_system, from_form


def _audit_native_structures_to_dict(item, target_form="molsysmt.StructuresDict"):
    """Return current Structures payloads omitted by StructuresDict."""

    profile = _STRUCTURES_TO_STRUCTURES_DICT_PROFILE
    issues = []
    for attribute in profile["loss_candidates"]:
        if getattr(item, attribute) is not None:
            issues.append(
                ConversionIssue(
                    attribute=attribute,
                    reason=(
                        f"{target_form} cannot represent the supplied "
                        f"{attribute} semantics."
                    ),
                    kind="schema_limitation",
                    scope="structures",
                )
            )
    return issues


def _schema_limitation(attribute, target_form, scope="chemical_state"):
    return ConversionIssue(
        attribute=attribute,
        reason=(f"{target_form} cannot represent the supplied {attribute} semantics."),
        kind="schema_limitation",
        scope=scope,
    )


def _states_have_atom_column(states, column):
    return any(
        column in state.atom_attributes and state.atom_attributes[column].notna().any()
        for state in states
    )


def _states_have_bond_column(states, column, predicate=None):
    for state in states:
        if column not in state.bonds or not state.bonds[column].notna().any():
            continue
        if predicate is None or predicate(state.bonds):
            return True
    return False


def _aromatic_flag_is_not_preserved(bonds):
    aromatic = bonds["is_aromatic"]
    explicit_false = ((aromatic == False) & aromatic.notna()).any()  # noqa: E712
    if "bond_order" not in bonds:
        return explicit_false
    formal_order_takes_precedence = (
        (aromatic == True) & bonds["bond_order"].notna()  # noqa: E712
    ).any()
    return explicit_false or formal_order_takes_precedence


def _audit_native_topology_to_dict(item, target_form="molsysmt.TopologyDict"):
    """Schemas 0.2/0.3 retain inventory, memberships and optional naming context."""
    return []


def _audit_native_molsys_to_dict(item, target_form="molsysmt.MolSysDict"):
    """Report mechanical data outside the independent schema 0.2 domains."""
    from molsysmt.native._mechanical_parameter_sets import inventory_fields
    from molsysmt.native._mechanics_presence import has_stored_mechanics

    mechanics = item.molecular_mechanics
    if not has_stored_mechanics(mechanics):
        return []
    fields = inventory_fields(mechanics)
    for name in _MOLSYS_TO_MOLSYS_DICT_PROFILE["loss_candidates"]:
        # Check inventory presence without copying the complete particle table.
        if (
            name not in {"n_parameter_sets", "particle_parameters"}
            and getattr(mechanics, name, None) is not None
        ):
            fields.append(name)
    for name in ("partial_charge_assignment", "atom_type_assignment"):
        if getattr(mechanics, name, None) is not None:
            fields.append(name)
    # The writer also refuses empty stored tables, legacy columns and extensions.
    return [
        _schema_limitation(name, target_form, scope="molecular_mechanics")
        for name in fields or ["molecular_mechanics"]
    ]


def _audit_native_builder_to_dict(item):
    """Schema 0.2 retains the builder's admitted independent stored domains."""
    return []


def _attribute_scope(attribute):
    from molsysmt.attribute import (
        is_chemical_state_attribute,
        is_mechanical_attribute,
        is_structural_attribute,
    )

    if is_chemical_state_attribute(attribute, skip_digestion=True):
        return "chemical_state"
    if is_mechanical_attribute(attribute, skip_digestion=True):
        return "molecular_mechanics"
    if is_structural_attribute(attribute, skip_digestion=True):
        return "structures"
    return "topology"


def _audit_declared_capability_projection(item, source_form, target_form):
    """Return present declared source attributes unsupported by the target."""

    from molsysmt.form import _dict_modules

    source_module = _dict_modules[source_form]
    target_attributes = _dict_modules[
        "molsysmt.Topology" if target_form == "molsysmt.TopologyDict" else target_form
    ].attributes
    issues = []

    for attribute, declared in source_module.attributes.items():
        if not declared or target_attributes.get(attribute, False):
            continue
        if not _instance_has(source_module, item, attribute, source_form):
            continue
        if attribute == "n_parameter_sets":
            # A queryable zero is informative but carries no stored sets to lose.
            if not source_module.get_n_parameter_sets_from_system(
                item, skip_digestion=True
            ):
                continue
            attribute = "parameter_sets"
        issues.append(
            ConversionIssue(
                attribute=attribute,
                reason=(
                    f"{target_form} cannot represent the supplied "
                    f"{attribute} semantics."
                ),
                kind="unsupported",
                scope="molecular_mechanics"
                if attribute == "parameter_sets"
                else _attribute_scope(attribute),
            )
        )

    return issues


def _native_observations(
    item, source_form, selection, structure_indices, syntax, *, xyz=False
):
    """List selected atom labels and stored sampling metadata before projection."""
    from molsysmt._private.variables import is_all
    from molsysmt.basic import select

    fields = []
    inventory = item.topology if source_form == "molsysmt.MolSys" else None
    selected_atoms = None
    if not is_all(selection):
        selected_atoms = select(
            item,
            selection=selection,
            structure_indices=structure_indices,
            syntax=syntax,
        )
    if inventory is not None:
        atoms = inventory.atoms
        if selected_atoms is not None:
            atoms = atoms.iloc[selected_atoms]
        fields.extend(
            (name, "topology")
            for name in ("atom_id", "atom_name", "atom_type")
            if atoms[name].notna().any()
        )
    structures = item.structures if source_form == "molsysmt.MolSys" else item
    if (
        structures is not None
        and structures.n_structures
        and (
            is_all(structure_indices)
            or (structure_indices is not None and len(structure_indices))
        )
    ):
        stored = structures._frame_payload()
        fields.extend(
            (name, "structures")
            for name in (
                "structure_id",
                "time",
                "box",
                "temperature",
                "potential_energy",
                "kinetic_energy",
            )
            if stored[name] is not None
        )
        if selected_atoms is None or len(selected_atoms):
            fields.extend(
                (name, "structures")
                for name in ("velocities", "occupancy", "b_factor")
                if stored[name] is not None
            )
            if xyz and stored["alternate_location"] is not None:
                alternates = stored["alternate_location"]
                rows = (
                    range(len(alternates))
                    if is_all(structure_indices)
                    else structure_indices
                )
                atoms = None if selected_atoms is None else set(selected_atoms)
                if any(
                    alternates[row]
                    and (atoms is None or not atoms.isdisjoint(alternates[row]))
                    for row in rows
                ):
                    fields.append(("alternate_location", "structures"))
        if structures.column_names:
            fields.append(("structure_columns", "structures"))
    return fields


def _audit_native_xyz(item, source_form, selection, structure_indices, syntax):
    fields = _native_observations(
        item, source_form, selection, structure_indices, syntax, xyz=True
    )
    return [
        ConversionIssue(
            attribute=name,
            reason=f"XYZ coordinates do not encode {name}.",
            scope=scope,
            kind="unsupported",
        )
        for name, scope in fields
    ]


def _audit_native_graphics(item, source, selection, rows, syntax):
    """Identify stored native data omitted by the ViewerJSON projection."""
    from molsysmt._private.variables import is_all
    from molsysmt.basic import select

    target = "molsysmt.ViewerJSON"
    issues = []
    if source != "molsysmt.Topology":
        structures = item.structures if source == "molsysmt.MolSys" else item
        coordinates = (
            structures is not None
            and structures._frame_payload()["coordinates"] is not None
        )
        fields = _native_observations(item, source, selection, rows, syntax, xyz=True)
        issues.extend(
            _schema_limitation(name, target, scope)
            for name, scope in fields
            if scope == "structures" and not (coordinates and name in {"time", "box"})
        )
    if source == "molsysmt.MolSys":
        issues.extend(
            issue
            for issue in _audit_native_molsys_to_dict(item, target)
            if issue.attribute != "partial_charge"
        )
        inventory = item.topology
    else:
        inventory = item if source == "molsysmt.Topology" else None
    if inventory is not None:
        if not is_all(selection):
            indices = select(
                item, selection=selection, structure_indices=rows, syntax=syntax
            )
            inventory = inventory.extract(atom_indices=indices, skip_digestion=True)
        for table, columns in (
            (inventory.groups, ("group_type", "molecule_index")),
            (inventory.molecules, ("molecule_id", "molecule_name", "molecule_type")),
            (inventory.entities, ("entity_name", "entity_type")),
            (inventory.chains, ("chain_name", "chain_type")),
        ):
            issues.extend(
                _schema_limitation(name, target, "topology")
                for name in columns
                if table[name].notna().any()
            )
    return issues


def _audit_openmm_construction(item, source, target, selection, rows, syntax, options):
    """Distinguish a force model, a live pose and a Simulation with labels."""
    from molsysmt._private.variables import is_all
    from molsysmt.basic import select

    single_pose = target in {"openmm.Simulation", "pdbfixer.PDBFixer"}
    issues = []
    structures = None
    if source == "molsysmt.MolSys":
        fields = _native_observations(item, source, selection, rows, syntax)
        structures = item.structures
        if (
            structures is not None
            and structures.coordinates is not None
            and (is_all(rows) or (rows is not None and len(rows)))
        ):
            if target == "openmm.System":
                fields.append(("coordinates", "structures"))
            count = structures.n_structures if is_all(rows) else len(rows)
            multiple_poses = single_pose and count > 1
            if (
                target == "pdbfixer.PDBFixer"
                and structures.alternate_location is not None
            ):
                fields.append(("alternate_location", "structures"))
        else:
            multiple_poses = False
    else:
        fields = []
        if not single_pose:
            selected = (
                None
                if is_all(selection)
                else set(select(item, selection=selection, syntax=syntax))
            )
            present = set()
            for atom in item.atoms():
                if selected is not None and atom.index not in selected:
                    continue
                if atom.name is not None:
                    present.add("atom_name")
                if atom.id is not None:
                    present.add("atom_id")
                if atom.element is not None:
                    present.add("atom_type")
                if len(present) == 3:
                    break
            fields = [(name, "topology") for name in sorted(present)]
        companion = options.get("coordinates")
        multiple_poses = (
            single_pose and getattr(companion, "ndim", None) == 3 and len(companion) > 1
        )
    for name, scope in fields:
        if name == "box" or (single_pose and scope == "topology"):
            continue
        issues.append(
            ConversionIssue(
                attribute=name,
                reason=f"Constructing {target} does not transfer the source {name} values.",
                scope=scope,
            )
        )
    if multiple_poses:
        for name in ("coordinates", "box"):
            if name == "box" and (
                structures is None or structures.box is None or len(structures.box) < 2
            ):
                continue
            issues.append(
                ConversionIssue(
                    attribute=name,
                    kind="adapter_limitation",
                    scope="structures",
                    reason=f"Only the first selected structure supplies {name} to {target}.",
                )
            )
    return issues


def _audit_openmm_snapshot(item, target, atom_selection, structure_indices, syntax):
    from molsysmt._private.variables import is_all
    from molsysmt.basic import select
    from molsysmt.form.openmm_State._snapshot import omitted_snapshot_fields

    atoms = atom_selection
    if not is_all(atom_selection) and atom_selection is not None:
        atoms = select(
            item,
            selection=atom_selection,
            structure_indices=structure_indices,
            syntax=syntax,
            skip_digestion=True,
        )
    issues = [
        _schema_limitation(name, target, scope="structures")
        for name in omitted_snapshot_fields(item, target, atoms, structure_indices)
    ]
    if target == "XYZ" and not item.getDataTypes() & item.Positions:
        issues.append(
            ConversionIssue(
                attribute="coordinates",
                reason="The OpenMM State was captured without positions required for XYZ.",
                kind="missing_input",
                scope="structures",
            )
        )
    return issues


def _audit_openmm_native_inventory(item, source_form, target, selection, syntax):
    from molsysmt.form.openmm_Topology._selection import count_insertion_codes

    topology = item if source_form == "openmm.Topology" else item.topology
    count = count_insertion_codes(topology, _retained_atoms(item, selection, syntax))
    if count:
        return [
            ConversionIssue(
                attribute="insertion_code",
                scope="source_metadata",
                kind="adapter_limitation",
                reason=(
                    f"The projection to {target} omits insertion codes in {count} "
                    "selected OpenMM groups."
                ),
            )
        ]
    return []


def _mdanalysis_inventory_issues(topology, atoms, target):
    """Check source labels on the retained parent axis, including partial groups."""
    import numpy as np

    from molsysmt.form.MDAnalysis_Topology._read_native import _chain_inventory

    indices = (
        np.arange(topology.n_atoms)
        if atoms is None
        else np.asarray(sorted(atoms), dtype=int)
    )
    groups = topology.tt.atoms2residues(indices)
    issues = []
    if hasattr(topology, "icodes") and any(
        str(code or "").strip() for code in topology.icodes.values[groups]
    ):
        issues.append(
            _schema_limitation("insertion_code", target, scope="source_metadata")
        )
    if hasattr(topology, "resnums") and (
        not hasattr(topology, "resids")
        or np.any(topology.resnums.values[groups] != topology.resids.values[groups])
    ):
        issues.append(_schema_limitation("resnum", target, scope="source_metadata"))
    if (
        hasattr(topology, "types")
        and hasattr(topology, "elements")
        and any(
            str(symbol).strip() and str(label).strip() and str(symbol) != str(label)
            for symbol, label in zip(
                topology.elements.values[indices],
                topology.types.values[indices],
                strict=True,
            )
        )
    ):
        issues.append(
            _schema_limitation("atom_source_type", target, scope="source_metadata")
        )
    if target == "mdtraj.Trajectory" and hasattr(topology, "chainIDs"):
        chains, _, _ = _chain_inventory(topology)
        parents = {}
        for group, chain in zip(groups, chains[indices], strict=True):
            if parents.setdefault(group, chain) != chain:
                issues.append(
                    ConversionIssue(
                        attribute="chain_index",
                        kind="unsupported_input",
                        reason="MDTraj cannot represent a retained group spanning multiple chains.",
                        scope="topology",
                    )
                )
                break
    return issues


def _audit_mdanalysis(
    item, source_form, target, selection, structure_indices, syntax, *, subset
):
    """Check selected trajectory coverage and retained source bond labels."""
    from molsysmt.form.MDAnalysis_Topology._chemical_state import (
        count_opaque_bond_types,
    )
    from molsysmt.form.MDAnalysis_Universe.get_structural_attributes import (
        _selected_field_coverage,
    )

    inventory = target in {
        "molsysmt.MolSys",
        "molsysmt.Topology",
        "mdtraj.Trajectory",
        "file:h5msm",
    }
    structural = subset or target in {
        "molsysmt.MolSys",
        "molsysmt.Structures",
        "mdtraj.Trajectory",
        "file:h5msm",
    }
    from_group = source_form == "MDAnalysis.AtomGroup"
    universe = item.universe if from_group else item
    atoms = _retained_atoms(
        item, selection, syntax, structure_indices=structure_indices
    )
    if from_group:
        atoms = (
            set(item.indices)
            if atoms is None
            else {item.indices[index] for index in atoms}
        )
    issues = []
    if inventory:
        topology = item if source_form == "MDAnalysis.Topology" else universe._topology
        issues.extend(_mdanalysis_inventory_issues(topology, atoms, target))
        if count := count_opaque_bond_types(topology, atoms):
            issues.append(
                ConversionIssue(
                    attribute="bond_source_type",
                    reason=f"MDAnalysis supplies {count} retained bonds with opaque labels that have no documented canonical chemical mapping.",
                    kind="adapter_limitation",
                )
            )
    if not structural or source_form == "MDAnalysis.Topology":
        return issues

    frames, n_distinct, coverage = _selected_field_coverage(universe, structure_indices)
    if not n_distinct:
        return issues
    if atoms is not None and not atoms:
        coverage["velocities"] = coverage["forces"] = 0
    for field, count in coverage.items():
        if (
            field == "time"
            and count < n_distinct
            and (subset or target == "mdtraj.Trajectory")
        ):
            issues.append(
                ConversionIssue(
                    attribute="time",
                    reason=(
                        f"Time metadata are present for {count} of {n_distinct} selected source "
                        f"structures. {target} assigns positional times when the series is unavailable."
                    ),
                    kind="target_projection",
                    scope="structures",
                )
            )
        elif count and (
            (field == "forces" and not subset)
            or (field == "velocities" and target == "mdtraj.Trajectory")
        ):
            issues.append(_schema_limitation(field, target, scope="structures"))
        elif 0 < count < n_distinct:
            issues.append(
                ConversionIssue(
                    attribute=field,
                    reason=(
                        f"{field} is present for {count} of {n_distinct} selected source "
                        f"structures. {target} omits the incomplete series."
                    ),
                    kind="target_projection",
                    scope="structures",
                )
            )
    if (subset or target == "mdtraj.Trajectory") and frames != list(range(len(frames))):
        issues.append(
            ConversionIssue(
                attribute="structure_id",
                reason=f"{target} numbers the selected structures from zero and omits their original MDAnalysis positions.",
                kind="target_projection",
                scope="structures",
            )
        )
    return issues


def _audit_native_molsys_to_builder(item):
    """Return MolSys semantics that an editable builder cannot preserve."""

    issues = _audit_declared_capability_projection(
        item,
        "molsysmt.MolSys",
        "molsysmt.MolSysBuilder",
    )
    issues = [
        issue for issue in issues if issue.attribute != "structure_chemical_state_index"
    ]

    # Builder retains the independent collection and explicit state/structure map.
    return issues


def _selected_native_pdb_payload(
    item,
    selection="all",
    structure_indices="all",
    syntax="MolSysMT",
):
    """Return the exact native payload requested for PDB serialization."""

    import numpy as np

    from molsysmt._private.variables import is_all

    if is_all(selection):
        atom_indices = "all"
    else:
        from molsysmt.basic import select

        atom_indices = select(
            item, selection=selection, syntax=syntax, skip_digestion=True
        )
    if is_all(structure_indices):
        selected_structures = "all"
    else:
        selected_structures = np.atleast_1d(structure_indices).astype(int)
    return item.extract(
        atom_indices=atom_indices,
        structure_indices=selected_structures,
        copy_if_all=True,
        skip_digestion=True,
    )


def _audit_native_pdb_write(
    item,
    target_form,
    selection="all",
    structure_indices="all",
    syntax="MolSysMT",
):
    """Return exhaustive, payload-aware limitations of native PDB writing."""

    import numpy as np

    from molsysmt import pyunitwizard as puw

    payload = _selected_native_pdb_payload(
        item,
        selection=selection,
        structure_indices=structure_indices,
        syntax=syntax,
    )
    issues = _audit_declared_capability_projection(
        payload, "molsysmt.MolSys", target_form
    )

    if payload.topology is not None:
        expected_atom_ids = [
            str(index) for index in range(1, payload.topology.n_atoms + 1)
        ]
        actual_atom_ids = payload.topology.atoms["atom_id"].astype(str).tolist()
        if actual_atom_ids != expected_atom_ids:
            issues.append(
                ConversionIssue(
                    attribute="atom_id",
                    reason=(
                        "PDB writing uses canonical serials because native atom IDs are "
                        "not one unique contiguous decimal sequence."
                    ),
                    kind="canonicalization",
                    scope="topology",
                )
            )

    if payload.structures is not None:
        structure_ids = payload.structures.structure_id
        if structure_ids is not None and payload.structures.n_structures > 1:
            values = [str(value) for value in structure_ids]
            if len(set(values)) != len(values) or any(
                not value.isdigit() or not 1 <= int(value) <= 9999 for value in values
            ):
                issues.append(
                    ConversionIssue(
                        attribute="structure_id",
                        reason=(
                            "PDB MODEL identifiers must be unique decimal values between "
                            "1 and 9999 and will therefore be canonicalized."
                        ),
                        kind="canonicalization",
                        scope="structures",
                    )
                )

        if payload.structures.box is not None and payload.structures.n_structures > 1:
            boxes = puw.get_value(payload.structures.box, to_unit="nm")
            if not np.allclose(boxes, boxes[0], equal_nan=True):
                issues.append(
                    ConversionIssue(
                        attribute="box",
                        reason=(
                            "PDB CRYST1 stores one unit cell for the complete model set."
                        ),
                        kind="schema_limitation",
                        scope="structures",
                    )
                )

        if payload.structures.coordinates is not None:
            coordinates = puw.get_value(
                payload.structures.coordinates, to_unit="angstrom"
            )
            if (
                not np.isfinite(coordinates).all()
                or np.any(coordinates < -999.999)
                or np.any(coordinates > 9999.999)
            ):
                issues.append(
                    ConversionIssue(
                        attribute="coordinates",
                        reason="PDB coordinates exceed their fixed-width 8.3 fields.",
                        kind="numeric_capacity",
                        scope="structures",
                    )
                )

    if (
        payload.chemical_states is not None
        and payload.chemical_states.n_chemical_states
    ):
        formal_charge = payload.chemical_states._get_chemical_state_atom_attribute(
            "formal_charge"
        )
        if (
            formal_charge is not None
            and formal_charge.notna().any()
            and np.any(np.abs(formal_charge.dropna().to_numpy(dtype=int)) > 9)
        ):
            issues.append(
                ConversionIssue(
                    attribute="formal_charge",
                    reason="PDB formal-charge magnitudes occupy one decimal digit.",
                    kind="numeric_capacity",
                    scope="chemical_state",
                )
            )
        if formal_charge is not None and formal_charge.eq(0).any():
            issues.append(
                ConversionIssue(
                    attribute="formal_charge",
                    reason="The PDB writer encodes an explicit formal charge of zero as blank.",
                    kind="canonicalization",
                    scope="chemical_state",
                )
            )

        bonds = payload.chemical_states._resolve_chemical_state().bonds
        if "bond_type" in bonds and bonds["bond_type"].notna().any():
            issues.append(
                ConversionIssue(
                    attribute="bond_type",
                    reason=(
                        "PDB connectivity does not encode the source bond-type field; "
                        "a covalent interpretation is reconstructed on reading."
                    ),
                    kind="schema_limitation",
                    scope="chemical_state",
                )
            )

    deduplicated = {}
    for issue in issues:
        deduplicated[(issue.attribute, issue.kind, issue.scope)] = issue
    return list(deduplicated.values())


def _pdb_handler(item, source_form):
    """Return a PDB handler and whether this audit owns it."""

    if source_form == "molsysmt.PDBFileHandler":
        return item, False
    if source_form == "file:pdb":
        from molsysmt.form.file_pdb.to_molsysmt_PDBFileHandler import (
            to_molsysmt_PDBFileHandler,
        )
    else:
        from molsysmt.form.string_pdb_text.to_molsysmt_PDBFileHandler import (
            to_molsysmt_PDBFileHandler,
        )
    return to_molsysmt_PDBFileHandler(item, skip_digestion=True), True


def _selected_pdb_site_indices(handler, selection, syntax):
    """Return canonical PDB site indices inspected by one conversion."""

    from molsysmt._private.variables import is_all
    from molsysmt.form.molsysmt_PDBFileHandler.to_molsysmt_MolSys import (
        _build_topology_from_content,
        _canonical_atoms,
    )

    canonical_atoms, _ = _canonical_atoms(handler.content)
    if is_all(selection):
        return list(range(len(canonical_atoms))), canonical_atoms
    from molsysmt.basic import select

    topology = _build_topology_from_content(handler, get_missing_bonds=False)
    indices = select(topology, selection=selection, syntax=syntax, skip_digestion=True)
    return [int(index) for index in indices], canonical_atoms


def _audit_pdb_pose(item, source, target, selection, rows, syntax):
    """Inspect deposited records before the OpenMM reader discards them."""
    from molsysmt._private.variables import is_all
    from molsysmt.basic._index_validation import validate_structure_indices

    handler, opened_here = _pdb_handler(item, source)
    try:
        indices, sites = _selected_pdb_site_indices(handler, selection, syntax)
        keys = {sites[index].site_key for index in indices}
        models = handler.content.models
        rows = validate_structure_indices(
            item, rows, _audit_pdb_pose, count_getter=lambda _: len(models)
        )
        if is_all(rows):
            rows = range(len(models))
        if rows is None or not len(rows):
            return []
        dropped = set()
        if handler.content.explicit_models:
            dropped.add("structure_id")
        for index in set(rows):
            for atom in models[index].atoms:
                if atom.site_key not in keys:
                    continue
                if atom.occupancy is not None:
                    dropped.add("occupancy")
                if atom.b_factor is not None:
                    dropped.add("b_factor")
                if atom.alternate_location:
                    dropped.add("alternate_location")
        issues = [
            _schema_limitation(field, target, scope="structures")
            for field in sorted(dropped)
        ]
        fixer = target == "pdbfixer.PDBFixer"
        if fixer and len(rows) > 1:
            issues.append(
                ConversionIssue(
                    attribute="coordinates",
                    kind="adapter_limitation",
                    scope="structures",
                    reason="PDBFixer reads the first model by default and accepts one explicit model.",
                )
            )
        if not fixer or len(keys) < len(sites):
            headers = handler.entry.primary_structure
            for field in ("SEQRES", "MODRES"):
                if getattr(headers, field.lower(), None):
                    issues.append(
                        ConversionIssue(
                            attribute=field,
                            kind="target_projection",
                            scope="source_metadata",
                            reason=f"This {target} projection omits the deposited {field} records.",
                        )
                    )
        return issues
    finally:
        if opened_here:
            handler.close()


def _audit_pdb_read(
    item,
    source_form,
    target_form,
    selection="all",
    syntax="MolSysMT",
):
    """Return exhaustive, content-aware limitations of native PDB reading."""

    from molsysmt._private.pdb_declarations import resolve
    from molsysmt.form.molsysmt_PDBFileHandler.to_molsysmt_MolSys import (
        _canonical_atoms,
    )

    handler, opened_here = _pdb_handler(item, source_form)
    try:
        selected_indices, canonical_atoms = _selected_pdb_site_indices(
            handler, selection, syntax
        )
        selected_keys = {canonical_atoms[index].site_key for index in selected_indices}
        issues = []
        for content_issue in handler.content.issues:
            if content_issue.atom_site_keys and not selected_keys.intersection(
                content_issue.atom_site_keys
            ):
                continue
            issues.append(
                ConversionIssue(
                    attribute=content_issue.attribute,
                    reason=content_issue.reason,
                    kind="adapter_limitation",
                    scope=_attribute_scope(content_issue.attribute),
                )
            )

        if any(canonical_atoms[index].insertion_code for index in selected_indices):
            issues.append(
                ConversionIssue(
                    attribute="group_id",
                    reason=(
                        "Native group IDs do not encode the separate PDB insertion code."
                    ),
                    kind="adapter_limitation",
                    scope="topology",
                )
            )

        _, variants = _canonical_atoms(handler.content)
        _, declarations = resolve(handler.content, canonical_atoms, variants)
        if declarations["unresolved"]:
            issues.append(
                ConversionIssue(
                    attribute="bonded_atoms",
                    reason=(
                        "At least one PDB connectivity declaration is unresolved, "
                        "malformed, or requires unsupported alternate/symmetry scope. "
                        "The chemical-state preparation history locates each record."
                    ),
                    kind="adapter_limitation",
                    scope="chemical_state",
                )
            )
        if declarations["repeated_beyond_reciprocity"]:
            issues.append(
                ConversionIssue(
                    attribute="bond_order",
                    reason=(
                        "Redundant PDB connectivity declarations retain one bond and "
                        "are not interpreted silently as a bond order."
                    ),
                    kind="adapter_limitation",
                    scope="chemical_state",
                )
            )

        if declarations["conflicting_disulfide_partners"]:
            issues.append(
                ConversionIssue(
                    attribute="bonded_atoms",
                    reason=(
                        "A CYS sulfur has multiple declared sulfur partners. "
                        "All literal edges are retained with conflict evidence; "
                        "no chemically valid disulfide state is selected."
                    ),
                    kind="adapter_limitation",
                    scope="chemical_state",
                )
            )

        if declarations["conditional_pairs"]:
            issues.append(
                ConversionIssue(
                    attribute="bonded_atoms",
                    reason=(
                        "Alternate-location connectivity is mapped to canonical "
                        "sites with its source scope retained in preparation history. "
                        "A complete alternate-specific chemical state is unassessed."
                    ),
                    kind="adapter_limitation",
                    scope="chemical_state",
                )
            )

        if target_form == "molsysmt.Topology":
            issues.append(
                ConversionIssue(
                    attribute="coordinates",
                    reason="A topology-only target intentionally omits PDB structures.",
                    kind="target_projection",
                    scope="structures",
                )
            )
        elif target_form == "molsysmt.Structures":
            issues.append(
                ConversionIssue(
                    attribute="atom_name",
                    reason="A structures-only target intentionally omits PDB topology.",
                    kind="target_projection",
                    scope="topology",
                )
            )
        return issues
    finally:
        if opened_here:
            handler.close()


def _audit_coordinate_trajectory(source_form, target_form):
    """Return exhaustive losses for one narrow coordinate-format projection."""

    if target_form in {"molsysmt.Topology", "molsysmt.MolecularMechanics"}:
        return [
            ConversionIssue(
                attribute="coordinates",
                reason=f"{target_form} omits trajectory coordinates.",
                kind="target_projection",
                scope="structures",
            )
        ]
    if (
        source_form in {"file:xtc", "mdtraj.XTCTrajectoryFile"}
        and target_form == "mdtraj.Trajectory"
    ):
        return [
            ConversionIssue(
                attribute="structure_id",
                reason=(
                    "MDTraj Trajectory has no independent carrier for XTC step IDs."
                ),
                kind="schema_limitation",
                scope="structures",
            )
        ]
    return []


def _audit_trajectory_box(item, source_form, structure_indices):
    """Detect a partly populated box series before native projection."""

    from contextlib import nullcontext

    from molsysmt.form._mdtraj_trajectory import selected_box_coverage

    format_name = (
        "xtc" if source_form in {"file:xtc", "mdtraj.XTCTrajectoryFile"} else "dcd"
    )
    if source_form == "file:xtc":
        from molsysmt.native.xtc_file_handler import XtcFileHandler

        reader_context = XtcFileHandler(item)
    elif source_form == "file:dcd":
        from molsysmt.form.file_dcd.to_mdtraj_DCDTrajectoryFile import (
            to_mdtraj_DCDTrajectoryFile,
        )

        reader_context = to_mdtraj_DCDTrajectoryFile(item, skip_digestion=True)
    else:
        reader_context = nullcontext(item)

    with reader_context as reader:
        present, missing = selected_box_coverage(
            reader, structure_indices, format_name=format_name
        )
    if present and missing:
        return [
            ConversionIssue(
                attribute="box",
                reason=(
                    f"Of the distinct selected source positions, {present} have a cell "
                    f"and {missing} are missing one. The target omits the box series."
                ),
                kind="target_projection",
                scope="structures",
            )
        ]
    return []


def _mdtraj_parmed_issues(topology, retained):
    """Audit the selected inventory before OpenMM assigns missing labels."""
    from molsysmt.form.parmed_Structure._from_native import provider_bond_limitations

    atoms = [a for a in topology.atoms if retained is None or a.index in retained]
    issues = []
    for field, missing in (
        ("atom_id", any(a.serial is None for a in atoms)),
        ("chain_id", any(a.residue.chain.chain_id is None for a in atoms)),
    ):
        if missing:
            issues.append(
                ConversionIssue(
                    attribute=field,
                    scope="topology",
                    kind="adapter_limitation",
                    reason=f"OpenMM generates a {field} for a missing MDTraj label.",
                )
            )
    bonds = (
        bond
        for bond in topology.bonds
        if retained is None
        or (bond.atom1.index in retained and bond.atom2.index in retained)
    )
    issues.extend(
        ConversionIssue(
            attribute=field, scope=scope, reason=reason, kind="unsupported_input"
        )
        for field, reason, scope in provider_bond_limitations(bonds)
    )
    return issues


def _mdtraj_inventory_losses(topology, retained, target):
    """Check provider labels independently of integer order and connectivity."""
    if target == "parmed.Structure":
        return _mdtraj_parmed_issues(topology, retained)
    issues = []
    if any(
        residue.segment_id
        and residue.segment_id.strip()
        and (retained is None or any(atom.index in retained for atom in residue.atoms))
        for residue in topology.residues
    ):
        issues.append(_schema_limitation("segment_id", target, scope="source_metadata"))
    if target in {"openmm.Topology", "openmm.Modeller"}:
        return issues
    if target == "molsysmt.Topology" and any(
        getattr(atom, "formal_charge", None) is not None
        and (retained is None or atom.index in retained)
        for atom in topology.atoms
    ):
        issues.append(_schema_limitation("formal_charge", target))
    expected_orders = {"single": 1, "double": 2, "triple": 3, "amide": None}
    omitted = set()
    for bond in topology.bonds:
        if retained is not None and (
            bond.atom1.index not in retained or bond.atom2.index not in retained
        ):
            continue
        if target == "molsysmt.Topology":
            omitted.add("bonded_atom_pairs")
            if bond.order is not None:
                omitted.add("bond_order")
            if bond.type is not None:
                omitted.update(("bond_type", "bond_is_aromatic"))
            continue
        if bond.type is None:
            continue
        label = str(bond.type).lower()
        if label == "aromatic" or (
            label in expected_orders and bond.order == expected_orders[label]
        ):
            continue
        issues.append(
            ConversionIssue(
                attribute="bond_type",
                reason="The MDTraj bond label cannot be recovered from the native "
                "order, aromaticity and amide fields without changing the supplied order.",
                kind="adapter_limitation",
                scope="chemical_state",
            )
        )
        break
    issues.extend(_schema_limitation(field, target) for field in sorted(omitted))
    return issues


def _audit_mdtraj_reader_projection(
    item, source, target, atoms, rows, syntax, *, companion=None, coordinates=None
):
    """Check the provider domains omitted by inventory or structural projections."""
    from molsysmt._private.variables import is_all
    from molsysmt.form._mdtraj_hdf5_query import _reader

    issues = []
    drops_series = source != "mdtraj.Topology" and target not in {
        "molsysmt.Structures",
        "molsysmt.MolSys",
    }
    if source in {"file:h5", "mdtraj.HDF5TrajectoryFile"}:
        with _reader(item) as reader:
            topology = reader.topology if "topology" in reader.root else None
            if drops_series:
                from molsysmt.form._mdtraj_hdf5_query import _present
                from molsysmt.form.mdtraj_HDF5TrajectoryFile._selection import _FIELDS

                fields = _present(reader, {*_FIELDS, "box"})
    else:
        topology = item if source == "mdtraj.Topology" else item.topology
        if companion is not None:
            topology = companion
        if drops_series:
            from molsysmt.form import _dict_modules

            adapter = _dict_modules[source]
            fields = {
                name
                for name in ("coordinates", "box", "time")
                if adapter.has_attribute(item, name, skip_digestion=True)
            }
    has_atoms = is_all(atoms) or len(atoms) > 0
    if topology is not None and target != "mdtraj.Topology":
        from molsysmt._private.conversion_route import select_for_conversion

        selected = atoms
        if not is_all(atoms):
            selected = select_for_conversion(
                item, source, "atom", atoms, rows, syntax, {}
            )
        has_atoms = topology.n_atoms > 0 if is_all(selected) else len(selected) > 0
        if has_atoms:
            retained = None if is_all(selected) else set(selected)
            if target != "molsysmt.Structures":
                issues.extend(_mdtraj_inventory_losses(topology, retained, target))
            else:
                issues.append(_schema_limitation("topology", target, scope="topology"))
            if target == "molsysmt.Structures" and topology.n_bonds:
                if retained is None or any(
                    bond.atom1.index in retained and bond.atom2.index in retained
                    for bond in topology.bonds
                ):
                    issues.append(_schema_limitation("bonded_atom_pairs", target))
    if drops_series and not has_atoms:
        fields.discard("coordinates")
    if target == "parmed.Structure":
        if source == "mdtraj.Trajectory" and (
            item.n_frames if is_all(rows) else len(rows)
        ):
            if not has_atoms:
                issues.append(
                    ConversionIssue(
                        attribute="coordinates",
                        scope="structures",
                        kind="unsupported_input",
                        reason="ParmEd cannot store a coordinate series with zero atoms.",
                    )
                )
            if item.time is not None:
                issues.append(_schema_limitation("time", target, scope="structures"))
    elif target == "openmm.Modeller":
        if source == "mdtraj.Topology":
            count = len(coordinates) if getattr(coordinates, "ndim", None) == 3 else 1
            fields = {"coordinates"} if has_atoms else set()
        else:
            count = item.n_frames if is_all(rows) else len(rows)
            if item.time is not None and count:
                issues.append(_schema_limitation("time", target, scope="structures"))
        if count > 1:
            issues.extend(
                ConversionIssue(
                    attribute=name,
                    kind="adapter_limitation",
                    scope="structures",
                    reason=f"Only the first selected structure supplies {name} to {target}.",
                )
                for name in sorted(fields & {"coordinates", "box"})
            )
    elif drops_series and (is_all(rows) or len(rows)):
        if source == "mdtraj.Trajectory" and item.time is None:
            fields.discard("time")
        issues.extend(
            _schema_limitation(field, target, scope="structures")
            for field in sorted(fields)
        )
    return issues


def _audit_mdtraj_hdf5_trajectory(item, structure_indices):
    """Inspect stored series without fetching trajectory payloads."""
    from molsysmt.form._mdtraj_file import structure_runs
    from molsysmt.form._mdtraj_hdf5_query import _reader
    from molsysmt.form.mdtraj_HDF5TrajectoryFile._selection import (
        trajectory_field_projection,
    )

    with _reader(item) as reader:
        runs, _, _ = structure_runs(
            reader, structure_indices, _audit_mdtraj_hdf5_trajectory
        )
        omitted, time_source = trajectory_field_projection(reader, bool(runs))
    issues = [
        _schema_limitation(name, "mdtraj.Trajectory", scope="structures")
        for name in omitted
    ]
    if time_source == "source_structure_index":
        issues.append(
            ConversionIssue(
                attribute="time",
                reason="The HDF5 input has no time series. MDTraj uses the source structure positions as time.",
                kind="target_inference",
                scope="structures",
            )
        )
    return issues


def _audit_xtc_write(item, source_form):
    """Report stored domains outside XTC and its coordinate/time precision."""
    structures = item.structures if source_form == "molsysmt.MolSys" else item
    issues = _audit_declared_capability_projection(item, source_form, "file:xtc")
    if structures is None:
        return issues
    if any(name != "xtc_precision" for name in structures.column_names):
        issues.append(
            ConversionIssue(
                attribute="structure_columns",
                reason="XTC only encodes the quantization scale from native custom columns.",
                kind="schema_limitation",
                scope="structures",
            )
        )
    for field, reason in {
        "coordinates": "XTC uses single precision and quantizes compressed coordinates.",
        "time": "XTC stores times in single precision.",
        "box": "XTC stores box vectors in single precision.",
    }.items():
        if getattr(structures, field) is not None:
            issues.append(
                ConversionIssue(
                    attribute=field,
                    reason=reason,
                    kind="schema_limitation",
                    scope="structures",
                )
            )
    return issues


def _audit_trr_selection(item, selection, structure_indices, syntax, converter_options):
    """Report full-system TRR tensors removed from the selected records."""
    from molsysmt._private.variables import is_all
    from molsysmt.native.trr_file_handler import TrrFileHandler

    options = converter_options or {}
    if "atom_indices" in options:
        atoms = options["atom_indices"]
    elif is_all(selection):
        return []
    else:
        from molsysmt.basic import select

        atoms = select(item, element="atom", selection=selection, syntax=syntax)
    if is_all(atoms):
        return []
    with TrrFileHandler(item) as reader:
        report = reader.selection_info(structure_indices, atoms)
    return [
        ConversionIssue(
            attribute=name,
            reason=f"The TRR atom selection omits {name} tensors from {count} selected records because they describe the full source atom set.",
            kind="target_projection",
            scope="structures",
        )
        for name, count in report["omitted_field_coverage"].items()
        if count
    ]


def _audit_h5msm_to_structures(item, source_form):
    """Return losses from an H5MSM compound form to native structures."""

    opened_here = False
    if source_form == "file:h5msm":
        from molsysmt.form.file_h5msm.to_molsysmt_H5MSMFileHandler import (
            to_molsysmt_H5MSMFileHandler,
        )

        handler = to_molsysmt_H5MSMFileHandler(item, skip_digestion=True)
        opened_here = True
    else:
        handler = item

    try:
        issues = []
        topology = handler.file["topology"]
        if int(topology.attrs.get("n_atoms", 0)) > 0:
            issues.append(
                ConversionIssue(
                    attribute="atom_id",
                    reason="A structures-only target intentionally omits H5MSM topology.",
                    kind="target_projection",
                    scope="topology",
                )
            )

        structures = handler.file["structures"]
        state_indices = structures.get("chemical_state_index")
        if state_indices is not None and state_indices.shape[0] > 0:
            issues.append(
                ConversionIssue(
                    attribute="structure_chemical_state_index",
                    reason=(
                        "Native Structures does not carry H5MSM "
                        "structure-to-chemical-state associations."
                    ),
                    kind="target_projection",
                    scope="chemical_state",
                )
            )
        return issues
    finally:
        if opened_here:
            handler.close()


def _audit_registered_profile(
    item,
    source_form,
    target_form,
    selection="all",
    structure_indices="all",
    syntax="MolSysMT",
):
    """Return issues from one evidence-backed exhaustive audit profile."""

    pair = (source_form, target_form)
    profile = _CONVERSION_AUDIT_PROFILES.get(pair)
    if profile is not None and profile.get("mode") == "mdcrd_binding":
        return []
    if profile is not None and profile.get("mode") == "mdcrd_values":
        from molsysmt.native.mdcrd_file_handler import _read_title

        if source_form == "file:mdcrd":
            with open(item, "rb") as stream:
                title = _read_title(stream)
        else:
            title = item.title
        if title.strip():
            return [
                ConversionIssue(
                    attribute="title",
                    scope="source_metadata",
                    reason="Structures omits the MDCRD title. Keep the reader or original file.",
                )
            ]
        return []
    if profile is not None and profile.get("mode") == "charmm_crd_reader":
        from molsysmt.form.openmm_CharmmCrdFile._projection import omitted_fields

        return [
            ConversionIssue(attribute=field, scope="metadata", reason=reason)
            for field, reason in omitted_fields(item)
        ]
    if profile is _STRUCTURES_TO_STRUCTURES_DICT_PROFILE:
        return _audit_native_structures_to_dict(item, target_form)
    if profile is _TOPOLOGY_TO_TOPOLOGY_DICT_PROFILE:
        return _audit_native_topology_to_dict(item, target_form)
    if profile is _MOLSYS_TO_MOLSYS_DICT_PROFILE:
        return _audit_native_molsys_to_dict(item, target_form)
    if profile is not None and profile.get("mode") == "declared_capability_projection":
        return _audit_declared_capability_projection(
            item,
            source_form,
            target_form,
        )
    if profile is not None and profile.get("mode") == "molsys_to_builder":
        return _audit_native_molsys_to_builder(item)
    if profile is not None and profile.get("mode") == "builder_to_molsysdict":
        return _audit_native_builder_to_dict(item)
    if profile is not None and profile.get("mode") == "pdb_write":
        return _audit_native_pdb_write(
            item,
            target_form,
            selection=selection,
            structure_indices=structure_indices,
            syntax=syntax,
        )
    if profile is not None and profile.get("mode") == "pdb_read":
        return _audit_pdb_read(
            item,
            source_form,
            target_form,
            selection=selection,
            syntax=syntax,
        )
    if profile is not None and profile.get("mode") == "coordinate_trajectory":
        return _audit_coordinate_trajectory(source_form, target_form)
    if profile is not None and profile.get("mode") == "xtc_write":
        return _audit_xtc_write(item, source_form)
    if profile is not None and profile.get("mode") == "h5msm_to_structures":
        return _audit_h5msm_to_structures(item, source_form)
    return []


def _native_multistate_has(item, source_form, attribute, state_index=None):
    states = (
        item.chemical_states
        if source_form in {"molsysmt.MolSys", "molsysmt.MolSysBuilder"}
        else None
    )
    if states is None:
        return None
    inventory = (
        states._states
        if state_index is None
        else (states._resolve_chemical_state(state_index),)
    )
    atom_columns = {
        "formal_charge": "formal_charge",
        "atom_is_aromatic": "is_aromatic",
        "n_unpaired_electrons": "n_unpaired_electrons",
        "n_implicit_hydrogens": "n_implicit_hydrogens",
        "n_explicit_hydrogens": "n_explicit_hydrogens",
        "allows_implicit_hydrogens": "allows_implicit_hydrogens",
        "atom_stereochemistry": "stereochemistry",
    }
    bond_columns = {
        "bond_id": "bond_id",
        "bond_order": "bond_order",
        "fractional_bond_order": "fractional_bond_order",
        "bond_type": "bond_type",
        "bond_is_aromatic": "is_aromatic",
        "bond_is_conjugated": "is_conjugated",
        "bond_stereochemistry": "stereochemistry",
        "bond_donor_atom_index": "donor_atom_index",
        "bond_acceptor_atom_index": "acceptor_atom_index",
        "bond_joins_components": "joins_components",
        "bond_evidence": "evidence",
    }
    if attribute in atom_columns:
        column = atom_columns[attribute]
        return any(
            column in state.atom_attributes
            and state.atom_attributes[column].notna().any()
            for state in inventory
        )
    if attribute == "bond_stereo_atom_indices":
        return any(
            column in state.bonds and state.bonds[column].notna().any()
            for state in inventory
            for column in ("stereo_atom1_index", "stereo_atom2_index")
        )
    if attribute in bond_columns:
        column = bond_columns[attribute]
        return any(
            column in state.bonds and state.bonds[column].notna().any()
            for state in inventory
        )
    if attribute in {
        "connectivity_completeness",
        "component_completeness",
        "component_evidence",
        "n_bonds",
        "n_inner_bonds",
        "n_components",
    }:
        return states.n_chemical_states > 0
    if attribute in {
        "bond_index",
        "bonded_atoms",
        "bonded_atom_pairs",
        "inner_bond_index",
        "inner_bonded_atoms",
        "inner_bonded_atom_pairs",
    }:
        return any(len(state.bonds) for state in inventory)
    if attribute == "component_index":
        return any(
            len(state.components) or state.component_indices.notna().any()
            for state in inventory
        )
    if attribute in {"component_id", "component_name", "component_type"}:
        return any(state.components[attribute].notna().any() for state in inventory)
    return None


def _instance_has(module, item, attribute, source_form, state_index=None):
    if not module.attributes.get(attribute, False):
        return False
    if source_form in {"molsysmt.MolSys", "molsysmt.MolSysBuilder"}:
        states = item.chemical_states
        if states is not None and (
            state_index is not None
            or (
                states.n_chemical_states != 1
                and states.reference_chemical_state_index is None
            )
        ):
            output = _native_multistate_has(item, source_form, attribute, state_index)
            if output is not None:
                return output
    return bool(
        module.has_attribute(item, attribute, include_none=False, skip_digestion=True)
    )


def _supplied_cif_chemistry(item, source, target, structure_indices, state_index):
    """Inspect deposited fields once, without invoking optional bond inference."""
    candidates = [
        key
        for key in _CHEMICAL_ATTRIBUTES
        if source.get(key, False) and not target.get(key, False)
    ]
    if not candidates or not item.exists("atom_site"):
        return set()

    from molsysmt.form import _dict_modules
    from molsysmt.form.mmcif_PdbxContainers_DataContainer.to_molsysmt_MolSys import (
        _project_molsys,
    )

    native = _project_molsys(
        item, "all", structure_indices, get_missing_bonds=False, inspection=True
    )
    models = native if isinstance(native, list) else (native,)
    form = "molsysmt.MolSys"
    return {
        key
        for key in candidates
        if any(
            _instance_has(_dict_modules[form], model, key, form, state_index)
            for model in models
        )
    }


def _retained_atoms(item, selection, syntax, *, structure_indices="all"):
    from molsysmt._private.variables import is_all
    from molsysmt.basic import select

    if is_all(selection):
        return None
    return set(
        select(
            item,
            selection=selection,
            syntax=syntax,
            structure_indices=structure_indices,
            skip_digestion=True,
        )
    )


def _engine_topology_issues(item, selection, syntax, state_index):
    """Report native assignments and relationships omitted from engine topologies."""
    from molsysmt.form._engine_bonds import _dative_mask

    retained = _retained_atoms(item, selection, syntax)
    if item.chemical_states is not None and state_index is not None:
        bonds = item.chemical_states._get_chemical_state_bonds(state_index)
        mask = _dative_mask(bonds)
        if mask is not None and retained is not None:
            mask &= bonds["atom1_index"].isin(retained) & bonds["atom2_index"].isin(
                retained
            )
        if mask is not None and mask.any():
            yield ConversionIssue(
                attribute="bond_type",
                kind="adapter_limitation",
                reason="The destination covalent graph omits dative bonds.",
            )
    mechanics = item.molecular_mechanics
    if mechanics is not None:
        import pandas as pd

        for field in ("partial_charge", "atom_ff_type"):
            values = getattr(mechanics, field)
            if values is not None and any(
                pd.notna(value) and (retained is None or i in retained)
                for i, value in enumerate(values)
            ):
                yield ConversionIssue(
                    attribute=field,
                    scope="molecular_mechanics",
                    reason=f"The destination topology omits the selected {field} assignments.",
                )


_WITHOUT_PARTIAL_CHARGES = {
    "molsysmt.Structures",
    "molsysmt.Topology",
    "molsysmt.TopologyDict",
    "molsysmt.ChemicalStates",
    "molsysmt.ChemicalStatesDict",
    "molsysmt.MolSysBuilder",
    "molsysmt.MolSysDict",
    "openmm.Topology",
    "openmm.Modeller",
    "mdtraj.Topology",
    "mdtraj.Trajectory",
    "XYZ",
    "file:sdf",
    "file:pdb",
    "string:pdb_text",
}


def _audit_parmed_projection(item, first, target, selection, structure_indices, syntax):
    """Check selected ParmEd evidence before a structural import or engine export."""
    from molsysmt._private.mechanical_model import CONSTRUCTION_TARGETS
    from molsysmt.form.parmed_Structure._projection import (
        FILE_TARGETS,
        file_issues,
        projection_facts,
    )

    facts = projection_facts(
        item, _retained_atoms(item, selection, syntax), first, structure_indices
    )
    if facts is None:
        return (), ()
    issues = []
    scopes = ("source_metadata", "molecular_mechanics")
    if first in FILE_TARGETS:
        scopes += ("topology", "structures")
        issues.extend(file_issues(facts, first))
    if facts["n_segment_labels"] and not facts["segment_labels_transferred"]:
        issues.append(_schema_limitation("segment_id", first, scope="source_metadata"))
    if facts["n_insertion_codes"] and not facts["insertion_codes_transferred"]:
        issues.append(
            ConversionIssue(
                attribute="insertion_code",
                scope="source_metadata",
                reason=f"The projection to {first} omits selected ParmEd insertion codes.",
            )
        )
    if facts["omitted_relationships"]:
        labels = ", ".join(sorted(facts["omitted_relationships"]))
        issues.append(
            ConversionIssue(
                attribute="bond_type",
                kind="adapter_limitation",
                reason=f"The destination graph omits ParmEd relationships {labels}.",
            )
        )
    omitted = facts["omitted_parameters"].copy()
    drops_assignments = (
        target in _WITHOUT_PARTIAL_CHARGES or target in CONSTRUCTION_TARGETS
    )
    if drops_assignments and facts["n_assigned_charges"]:
        omitted["partial_charge"] = facts["n_assigned_charges"]
    if (drops_assignments or target == "rdkit.Mol") and facts["n_atom_ff_types"]:
        omitted["atom_ff_type"] = facts["n_atom_ff_types"]
    for field, count in omitted.items():
        issues.append(
            ConversionIssue(
                attribute=field,
                kind="adapter_limitation",
                scope="molecular_mechanics",
                reason=f"The conversion to {target} omits selected ParmEd {field} data (count {count}).",
            )
        )
    return issues, scopes


def _audit_imported_atoms(
    item, source, first, target, selection, structure_indices, syntax
):
    """Check atom labels during import and charge assignments on export."""
    native_inventory = first in {"molsysmt.MolSys", "molsysmt.Topology"}
    writes_smiles = source in {"openff.Molecule", "rdkit.Mol"} and target in {
        "string:smiles",
        "file:smi",
    }
    drops_charges = target in _WITHOUT_PARTIAL_CHARGES or writes_smiles
    if not (native_inventory or drops_charges):
        return (), ()

    retained = _retained_atoms(
        item, selection, syntax, structure_indices=structure_indices
    )
    scopes = ["source_metadata"]
    if source == "rdkit.Mol":
        fields = set()
        if native_inventory and any(
            atom.GetAtomMapNum() and (retained is None or atom.GetIdx() in retained)
            for atom in item.GetAtoms()
        ):
            fields.add("atom_map")
        if drops_charges:
            import numpy as np

            from molsysmt.form.rdkit_Mol.get_mechanical_attributes import (
                _get_partial_charges,
            )

            charges = _get_partial_charges(item)
            if (
                charges is not None
                and np.isfinite(
                    charges if retained is None else charges[list(retained)]
                ).any()
            ):
                fields.add("partial_charge")
            scopes.append("molecular_mechanics")
        if writes_smiles:
            if any(
                atom.HasProp("_Name")
                or atom.HasProp("_MolSysMTAtomName")
                or atom.GetPDBResidueInfo() is not None
                for atom in item.GetAtoms()
                if retained is None or atom.GetIdx() in retained
            ):
                fields.add("atom_name")
            if any(
                bond.HasProp("fractional_bond_order")
                and (
                    retained is None
                    or {bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()} <= retained
                )
                for bond in item.GetBonds()
            ):
                fields.add("fractional_bond_order")
    else:
        from molsysmt.form.openff_Molecule._atom_data import selected_assignments

        fields = selected_assignments(item, retained)
        scopes.append("molecular_mechanics")
        if writes_smiles:
            if any(
                atom.name
                for i, atom in enumerate(item.atoms)
                if retained is None or i in retained
            ):
                fields.add("atom_name")
            if any(
                bond.fractional_bond_order is not None
                and (
                    retained is None or {bond.atom1_index, bond.atom2_index} <= retained
                )
                for bond in item.bonds
            ):
                fields.add("fractional_bond_order")

    issues = []
    if first == "molsysmt.MolSys" and target == "rdkit.Mol":
        for field in ("group", "chain_id"):
            if field in fields:
                issues.append(
                    ConversionIssue(
                        attribute=field,
                        scope="source_metadata",
                        reason="The RDKit export through MolSys omits declared OpenFF group and chain labels.",
                    )
                )
    if native_inventory:
        for field in ("residue_name", "residue_number", "insertion_code"):
            if field in fields:
                issues.append(
                    ConversionIssue(
                        attribute=field,
                        scope="source_metadata",
                        reason=(
                            "A native group preserves the insertion boundary but has no insertion code field."
                            if field == "insertion_code"
                            else "A native OpenFF import needs both a residue name and number to declare a group."
                        ),
                    )
                )
    if "atom_map" in fields:
        issues.append(
            ConversionIssue(
                attribute="atom_map",
                scope="source_metadata",
                reason=f"{first} omits the selected {source} atom map labels.",
            )
        )
    if "partial_charge" in fields and drops_charges:
        issues.append(
            ConversionIssue(
                attribute="partial_charge",
                scope="molecular_mechanics",
                reason=f"The export to {target} omits the selected {source} partial charges.",
            )
        )
    if writes_smiles:
        for field in (
            "atom_name",
            "group",
            "chain_id",
            "residue_name",
            "residue_number",
            "insertion_code",
        ):
            if field in fields:
                issues.append(
                    _schema_limitation(field, target, scope="source_metadata")
                )
        if "fractional_bond_order" in fields:
            issues.append(_schema_limitation("fractional_bond_order", target))
    return issues, tuple(scopes)


def _audit_imported_geometry(item, source, first, target, structure_indices, options):
    """Inspect pose counts and box presence without requesting coordinates."""
    from molsysmt._private.variables import is_all

    static = target in {
        "molsysmt.Topology",
        "molsysmt.TopologyDict",
        "molsysmt.ChemicalStates",
        "molsysmt.ChemicalStatesDict",
        "molsysmt.MolecularMechanics",
        "molsysmt.MolecularMechanicsDict",
        "mdtraj.Topology",
        "openmm.Topology",
    }
    reads_positions = source == "openff.Topology" and first in {
        "molsysmt.MolSys",
        "molsysmt.Structures",
        "molsysmt.Topology",
        "openmm.Topology",
    }
    writes_smiles = target in {"string:smiles", "file:smi"}
    if not (static or reads_positions or writes_smiles):
        return None
    if structure_indices is None or (
        not is_all(structure_indices) and not len(structure_indices)
    ):
        return []

    issues = []
    reason = None
    if source == "openff.Topology":
        from molsysmt.form.openff_Topology._geometry import describe_geometry

        geometry = describe_geometry(item, options.get("use_first_conformers", False))
        has_positions = geometry.has_positions or geometry.n_omitted_conformers
        drops_box = (static and target != "openmm.Topology") or target in {
            "rdkit.Mol",
            "XYZ",
            "file:sdf",
        }
        if geometry.has_box and drops_box:
            issues.append(
                ConversionIssue(
                    attribute="box",
                    scope="structures",
                    reason=f"{target} has no periodic box field.",
                )
            )
        if geometry.position_source == "incomplete":
            reason = "At least one molecule has no conformer for the complete OpenFF position set."
        elif geometry.position_source == "independent_molecules":
            reason = "Only if the molecules share a pose, convert to MolSys with use_first_conformers=True first."
        elif geometry.n_omitted_conformers:
            reason = "OpenFF Topology provides only the first conformer. Convert each OpenFF Molecule to retain its ensemble."
    elif source == "rdkit.Mol":
        has_positions = item.GetNumConformers()
    else:
        has_positions = item.n_conformers
    if (static or writes_smiles) and has_positions:
        reason = f"{target} has no coordinate field."
    if reason:
        issues.append(
            ConversionIssue(
                attribute="coordinates",
                scope="structures",
                kind="adapter_limitation",
                reason=reason,
            )
        )
    return issues


def _audit_rdkit_to_openff(item, selection, structure_indices, syntax, source):
    """Audit the selected isotope, hydrogen and conformer axes of the direct bridge."""
    from molsysmt._private.variables import is_all
    from molsysmt.form.rdkit_Mol._annotations import selected_isotopes

    if source == "string:smiles":
        from importlib.util import find_spec

        from molsysmt.form._smiles import has_isotope, parse

        if is_all(selection) and has_isotope(item):
            return [
                ConversionIssue(
                    attribute="isotope",
                    kind="unsupported",
                    scope="chemical_state",
                    reason="OpenFF cannot preserve the selected SMILES isotope labels.",
                )
            ], True
        # A full SMILES read can use a different OpenFF toolkit backend.
        if find_spec("rdkit") is None:
            return None, False
        item = parse(item, item.removeprefix("smiles:"))

    retained = _retained_atoms(
        item, selection, syntax, structure_indices=structure_indices
    )
    if isotopes := selected_isotopes(item, "all" if retained is None else retained):
        return [
            ConversionIssue(
                attribute="isotope",
                kind="unsupported",
                scope="chemical_state",
                reason=f"OpenFF cannot represent explicit isotopes at {len(isotopes)} selected atom positions.",
            )
        ], True

    from molsysmt.form.rdkit_Mol.extract import extract
    from molsysmt.form.rdkit_Mol.get_mechanical_attributes import _openff_charges

    # Cutting a bond can change H counts. Inspect the same sanitized graph
    # used in delivery without creating an OpenFF object.
    positions = "all" if retained is None else sorted(retained)
    graph = (
        item
        if retained is None
        else extract(
            item, atom_indices=positions, structure_indices=[], skip_digestion=True
        )
    )
    _, _, problem = _openff_charges(item, graph, positions)
    if problem:
        return [
            ConversionIssue(
                attribute="partial_charge",
                kind="unsupported",
                scope="molecular_mechanics",
                reason=problem,
            )
        ], True
    atoms = list(graph.GetAtoms())
    issues = []
    n_hydrogens = sum(
        atom.GetNumExplicitHs() + atom.GetNumImplicitHs() for atom in atoms
    )
    if n_hydrogens:
        issues.append(
            ConversionIssue(
                attribute="n_atoms",
                kind="target_inference",
                scope="topology",
                reason=f"The selected RDKit atoms encode {n_hydrogens} hydrogens as counts. OpenFF expands those counts into atoms.",
            )
        )
    if any(atom.GetNumRadicalElectrons() for atom in atoms):
        issues.append(_schema_limitation("n_unpaired_electrons", "openff.Molecule"))
    ids = [conformer.GetId() for conformer in item.GetConformers()]
    if not is_all(structure_indices):
        ids = [] if structure_indices is None else [ids[i] for i in structure_indices]
    if ids != list(range(len(ids))):
        issues.append(
            ConversionIssue(
                attribute="structure_id",
                kind="schema_limitation",
                scope="structures",
                reason="OpenFF retains the selected conformer order and has no independent conformer ID field.",
            )
        )
    return issues, False


def _audit_openff_molecule_subset(item, selection, structure_indices, syntax, target):
    """Check metadata lost when the graph passes through RDKit."""
    from molsysmt._private.variables import is_all
    from molsysmt.basic import select
    from molsysmt.form.openff_Molecule._projection import has_full_atom_axis

    if is_all(selection):
        atoms = range(item.n_atoms)
    else:
        atoms = select(
            item,
            selection=selection,
            structure_indices=structure_indices,
            syntax=syntax,
            skip_digestion=True,
        )
    if target == "openff.Molecule" and has_full_atom_axis(atoms, item.n_atoms):
        return None
    issues = []
    if any(
        name != "atom_map" and type(value) not in (str, int, float, bool)
        for name, value in item.properties.items()
    ):
        issues.append(
            ConversionIssue(
                attribute="molecule_properties",
                scope="source_metadata",
                reason="The OpenFF graph projection through RDKit serializes structured molecule properties as text.",
                kind="adapter_limitation",
            )
        )
    parent_fields = {"residue_name", "residue_number", "insertion_code", "chain_id"}
    if any(set(item.atom(index).metadata) - parent_fields for index in atoms):
        issues.append(
            ConversionIssue(
                attribute="atom_metadata",
                scope="source_metadata",
                reason="The OpenFF graph projection through RDKit omits additional atom metadata on the selected atoms.",
                kind="adapter_limitation",
            )
        )
    return issues


def _audit_mechanics_transfer(source, target_form, selection, syntax, options):
    from molsysmt._private.variables import is_all
    from molsysmt.native import MolecularMechanicsDict, MolSys
    from molsysmt.native._mechanical_parameter_sets import inventory_fields

    mechanics = source.molecular_mechanics if isinstance(source, MolSys) else source
    flat = (
        target_form == "molsysmt.MolecularMechanicsDict"
        and (options or {}).get("format_version") is None
        and not isinstance(source, MolecularMechanicsDict)
    )
    if isinstance(mechanics, MolecularMechanicsDict):
        from molsysmt.native.molecular_mechanics_dict import _header

        count = _header(mechanics)
        fields = []
        if mechanics.data["parameter_sets"]:
            fields.append("parameter_sets")
        if "particle_parameters" in mechanics.data:
            fields.append("particle_parameters")
    else:
        fields = inventory_fields(mechanics)
        count = mechanics._atom_count() if fields else None
    if fields and not flat and not is_all(selection):
        from molsysmt.basic import select

        selected = list(
            select(source, selection=selection, syntax=syntax, skip_digestion=True)
        )
        if isinstance(source, MolSys) and source.topology is not None:
            selected.sort()
        subset = selected != list(range(count))
    else:
        subset = False
    if flat or subset:
        for field in fields:
            yield ConversionIssue(
                attribute=field,
                scope="molecular_mechanics",
                reason="The flat dictionary carries only working atom columns and settings."
                if flat
                else "This parameter inventory requires the complete ordered atom domain.",
            )
    if flat:
        for field in ("partial_charge_assignment", "atom_type_assignment"):
            if getattr(mechanics, field, None) is not None:
                yield ConversionIssue(
                    attribute=field,
                    scope="molecular_mechanics",
                    reason="The parameter dictionary omits the named assignment report.",
                )


def build_conversion_report(
    molecular_system,
    from_form,
    to_form,
    selection="all",
    structure_indices="all",
    syntax="MolSysMT",
    converter_options=None,
    from_naming_scheme=None,
):
    """Build a conservative preflight report without mutating either system."""

    from molsysmt._private.conversion_pdbqt import PDBQT_FORMS
    from molsysmt._private.conversion_route import (
        canonical_target_form,
        conversion_targets,
        is_mdtraj_gro_pair,
        mdtraj_native_inventory,
        mdtraj_reader_projection,
        missing_conversion_inputs,
        missing_psf_assignments,
        selection_structures,
    )
    from molsysmt._private.variables import is_all
    from molsysmt.form import _dict_modules

    target_form = canonical_target_form(to_form)
    source_item, source_form = _single_source(molecular_system, from_form)

    from molsysmt.form._structure_entry import unsupported_entry_axis

    if (
        problem := unsupported_axis(
            source_form, selection, structure_indices, converter_options or {}
        )
        or unsupported_smiles_axis(
            source_form,
            target_form,
            selection,
            structure_indices,
            converter_options or {},
        )
        or unsupported_entry_axis(
            source_form,
            target_form,
            selection,
            structure_indices,
            converter_options or {},
        )
    ):
        field, scope, reason = problem
        return ConversionReport(
            from_form=source_form,
            to_form=target_form,
            outcome="rejected",
            audited_scopes=(scope,),
            issues=(
                ConversionIssue(
                    attribute=field,
                    scope=scope,
                    kind="unsupported_selection",
                    reason=reason,
                ),
            ),
        )
    atom_selection = (converter_options or {}).get("atom_indices", selection)
    if source_form in {"openmm.GromacsTopFile", "parmed.GromacsTopologyFile"}:
        from molsysmt.form._gromacs_inventory import unsupported_projection

        problem = unsupported_projection(
            source_item,
            source_form,
            target_form,
            atom_selection,
            structure_indices,
            syntax,
        )
        if problem:
            field, scope, reason = problem
            return ConversionReport(
                from_form=source_form,
                to_form=target_form,
                outcome="rejected",
                audited_scopes=(scope,),
                issues=(
                    ConversionIssue(
                        attribute=field,
                        scope=scope,
                        kind="unsupported_selection",
                        reason=reason,
                    ),
                ),
            )
    if (
        target_form == "molsysmt.MDCRDFileHandler"
        and source_form
        in {
            "file:mdcrd",
            "molsysmt.MDCRDFileHandler",
        }
        and not (is_all(atom_selection) and is_all(structure_indices))
    ):
        return ConversionReport(
            from_form=source_form,
            to_form=target_form,
            outcome="rejected",
            audited_scopes=("structures",),
            issues=tuple(
                ConversionIssue(
                    attribute=field,
                    scope="structures",
                    kind="unsupported_selection",
                    reason="Bind the complete MDCRD. Select atoms or structures when reading it.",
                )
                for field, positions in (
                    ("atom_indices", atom_selection),
                    ("structure_indices", structure_indices),
                )
                if not is_all(positions)
            ),
        )
    if (
        source_form == "mdtraj.Trajectory"
        and target_form == "openmm.Modeller"
        and (
            source_item.n_frames == 0
            if is_all(structure_indices)
            else len(structure_indices) == 0
        )
    ):
        return ConversionReport(
            from_form=source_form,
            to_form=target_form,
            outcome="rejected",
            audited_scopes=("structures",),
            issues=(
                ConversionIssue(
                    attribute="coordinates",
                    scope="structures",
                    kind="missing_input",
                    reason="Select at least one structure to construct openmm.Modeller.",
                ),
            ),
        )
    if required := missing_conversion_inputs(
        source_form, target_form, converter_options or {}
    ):
        scope, fields, reason = required
        return ConversionReport(
            from_form=source_form,
            to_form=target_form,
            outcome="rejected",
            audited_scopes=(scope,),
            issues=tuple(
                ConversionIssue(
                    attribute=field, scope=scope, kind="missing_input", reason=reason
                )
                for field in fields
            ),
        )
    if missing := missing_psf_assignments(source_form, target_form):
        return ConversionReport(
            from_form=source_form,
            to_form=target_form,
            outcome="rejected",
            audited_scopes=("molecular_mechanics",),
            issues=tuple(
                ConversionIssue(
                    attribute=field,
                    scope="molecular_mechanics",
                    kind="missing_input",
                    reason=f"{source_form} cannot supply {field}. Write PSF from a MolSys or ParmEd Structure with assigned charges and types.",
                )
                for field in missing
            ),
        )
    chemical_state_index = None
    if (
        source_item is not None
        and source_form == "molsysmt.MolSys"
        and target_form
        in {
            "openmm.Topology",
            "openmm.System",
            "openmm.Context",
            "openmm.Simulation",
            "openmm.Modeller",
            "mdtraj.Topology",
            "mdtraj.Trajectory",
        }
    ):
        from molsysmt.form.molsysmt_MolSys._engine_state import resolve_export_state

        chemical_state_index = resolve_export_state(
            source_item,
            (converter_options or {}).get("chemical_state", "reference"),
            structure_indices,
        )
    from molsysmt._private.naming_fidelity import audit as audit_naming
    from molsysmt._private.naming_fidelity import audit_analysis_projection

    naming_issues, naming_audited = audit_naming(
        molecular_system,
        from_form,
        target_form,
        selection,
        structure_indices,
        syntax,
        converter_options or {},
        from_naming_scheme,
    )
    analysis_issues = audit_analysis_projection(molecular_system, target_form)
    issues = [*naming_issues, *analysis_issues]
    if is_mdtraj_gro_pair(source_form, target_form):
        reader_form = "mdtraj.GroTrajectoryFile"
        issues.extend(
            _audit_mdtraj_reader_projection(
                molecular_system[source_form.index(reader_form)],
                reader_form,
                target_form,
                atom_selection,
                structure_indices,
                syntax,
                companion=molecular_system[source_form.index("mdtraj.Topology")],
            )
        )
    elif source_item is not None and mdtraj_reader_projection(source_form, target_form):
        # The H5MSM writer receives a native MolSys from these providers.
        inventory_target = (
            "molsysmt.MolSys" if target_form == "file:h5msm" else target_form
        )
        issues.extend(
            _audit_mdtraj_reader_projection(
                source_item,
                source_form,
                inventory_target,
                atom_selection,
                structure_indices,
                syntax,
                coordinates=(converter_options or {}).get("coordinates"),
            )
        )
    graph_scopes = ()
    if source_item is not None and source_form in SMILES:
        route = conversion_targets(source_form, target_form)
        if route:
            graph_issues, graph_scopes = audit_smiles(
                source_item,
                source_form,
                route[0],
                atom_selection,
                syntax,
                converter_options or {},
            )
            issues.extend(graph_issues)
    rdkit_openff = (
        source_item is not None
        and source_form in {"rdkit.Mol", "string:smiles"}
        and target_form == "openff.Molecule"
        and conversion_targets(source_form, target_form) == (target_form,)
    )
    if rdkit_openff:
        bridge_issues, rejected = _audit_rdkit_to_openff(
            source_item, atom_selection, structure_indices, syntax, source_form
        )
        if bridge_issues is not None:
            issues.extend(bridge_issues)
            graph_scopes = (
                ("topology",)
                if source_form == "string:smiles"
                else ("topology", "structures", "molecular_mechanics")
            )
        if rejected:
            return ConversionReport(
                from_form=source_form,
                to_form=target_form,
                outcome="rejected",
                audited_scopes=tuple(dict.fromkeys(i.scope for i in issues)),
                issues=tuple(issues),
            )
    stored_molecule_to_smiles = source_item is not None and (
        (source_form == "rdkit.Mol" and target_form in {"string:smiles", "file:smi"})
        or (source_form == "openff.Molecule" and target_form == "string:smiles")
    )
    openff_subset = None
    if (
        source_item is not None
        and source_form == "openff.Molecule"
        and (
            target_form == "openff.Molecule"
            or (
                target_form == "rdkit.Mol"
                and conversion_targets(source_form, target_form) == (target_form,)
            )
        )
    ):
        openff_subset = _audit_openff_molecule_subset(
            source_item, atom_selection, structure_indices, syntax, target_form
        )
        if openff_subset is not None:
            issues.extend(openff_subset)
    hdf5_trajectory = (
        source_item is not None
        and source_form in {"file:h5", "mdtraj.HDF5TrajectoryFile"}
        and target_form == "mdtraj.Trajectory"
    )
    if hdf5_trajectory:
        issues.extend(_audit_mdtraj_hdf5_trajectory(source_item, structure_indices))
    box_projection = source_item is not None and (
        source_form
        in {
            "file:xtc",
            "file:dcd",
            "mdtraj.XTCTrajectoryFile",
            "mdtraj.DCDTrajectoryFile",
        }
        and (
            target_form in {"molsysmt.Structures", "molsysmt.MolSys", "file:h5msm"}
            or (source_form == "file:xtc" and target_form == "mdtraj.Trajectory")
        )
    )
    if box_projection:
        issues.extend(
            _audit_trajectory_box(source_item, source_form, structure_indices)
        )
    if source_item is not None and source_form == target_form == "file:trr":
        issues.extend(
            _audit_trr_selection(
                source_item, selection, structure_indices, syntax, converter_options
            )
        )
    native_graphics = (
        source_item is not None
        and target_form == "molsysmt.ViewerJSON"
        and source_form
        in {"molsysmt.MolSys", "molsysmt.Topology", "molsysmt.Structures"}
    )
    if native_graphics:
        issues.extend(
            _audit_native_graphics(
                source_item, source_form, atom_selection, structure_indices, syntax
            )
        )
    native_xyz = (
        source_item is not None
        and target_form == "XYZ"
        and source_form in {"molsysmt.MolSys", "molsysmt.Structures"}
    )
    if native_xyz:
        from molsysmt.form.molsysmt_Structures.to_XYZ import _missing_coordinates

        structures = (
            source_item.structures if source_form == "molsysmt.MolSys" else source_item
        )
        if _missing_coordinates(structures, atom_selection, structure_indices):
            return ConversionReport(
                from_form=source_form,
                to_form=target_form,
                outcome="rejected",
                audited_scopes=("structures",),
                issues=(
                    ConversionIssue(
                        attribute="coordinates",
                        scope="structures",
                        kind="missing_input",
                        reason="XYZ requires stored coordinates and both atom and structure axes.",
                    ),
                ),
            )
        issues.extend(
            _audit_native_xyz(
                source_item, source_form, atom_selection, structure_indices, syntax
            )
        )
    pdb_pose = (
        source_item is not None
        and source_form in {"file:pdb", "string:pdb_text"}
        and target_form in {"openmm.PDBFile", "pdbfixer.PDBFixer"}
    )
    if pdb_pose:
        issues.extend(
            _audit_pdb_pose(
                source_item,
                source_form,
                target_form,
                atom_selection,
                structure_indices,
                syntax,
            )
        )
    openmm_construction = (
        source_item is not None
        and source_form in {"molsysmt.MolSys", "openmm.Topology"}
        and (
            target_form in {"openmm.System", "openmm.Context", "openmm.Simulation"}
            or (source_form == "molsysmt.MolSys" and target_form == "pdbfixer.PDBFixer")
        )
    )
    if openmm_construction:
        issues.extend(
            _audit_openmm_construction(
                source_item,
                source_form,
                target_form,
                atom_selection,
                structure_indices,
                syntax,
                converter_options or {},
            )
        )
    openmm_snapshot = (
        source_item is not None
        and source_form == "openmm.State"
        and target_form in {"XYZ", "molsysmt.Structures"}
    )
    if openmm_snapshot:
        issues.extend(
            _audit_openmm_snapshot(
                source_item, target_form, atom_selection, structure_indices, syntax
            )
        )
    openmm_inventory = (
        source_item is not None
        and source_form
        in {
            "openmm.Topology",
            "openmm.Modeller",
            "openmm.Simulation",
            "openmm.GromacsTopFile",
        }
        and target_form in {"molsysmt.MolSys", "molsysmt.Topology"}
    )
    if openmm_inventory:
        issues.extend(
            _audit_openmm_native_inventory(
                source_item, source_form, target_form, atom_selection, syntax
            )
        )
    mdanalysis_subset = (
        source_form in {"MDAnalysis.Universe", "MDAnalysis.AtomGroup"}
        and target_form in {"MDAnalysis.Universe", "MDAnalysis.AtomGroup"}
        and (
            not is_all(atom_selection)
            or not is_all(structure_indices)
            or (
                source_form == "MDAnalysis.AtomGroup"
                and (
                    source_form != target_form
                    or (converter_options or {}).get("copy_if_all", True)
                )
            )
        )
    )
    mdanalysis_projection = source_item is not None and (
        mdanalysis_subset
        or (
            source_form
            in {"MDAnalysis.Universe", "MDAnalysis.AtomGroup", "MDAnalysis.Topology"}
            and target_form
            in {
                "molsysmt.MolSys",
                "molsysmt.Topology",
                "molsysmt.Structures",
                "mdtraj.Trajectory",
                "file:h5msm",
            }
        )
    )
    if mdanalysis_projection:
        issues.extend(
            _audit_mdanalysis(
                source_item,
                source_form,
                target_form,
                atom_selection,
                structure_indices,
                syntax,
                subset=mdanalysis_subset,
            )
        )
    mol2_export = source_form == "file:mol2" and target_form in {
        "mdtraj.Topology",
        "mdtraj.Trajectory",
        "openmm.Topology",
        "openmm.Modeller",
        "file:pdb",
    }
    pdbqt_identity = False

    if source_item is not None and source_form == target_form == "file:sdf":
        if (
            is_all(selection)
            and is_all(structure_indices)
            and from_naming_scheme is None
        ):
            from molsysmt._private.ctfile import validate_sdf_envelope

            # The converter preserves bytes, including unknown chemistry. An
            # exhaustive byte-preservation report needs no native attribute audit.
            validate_sdf_envelope(source_item)
            return ConversionReport(
                from_form=source_form,
                to_form=target_form,
                outcome="exact",
                audited_scopes=("all",),
                is_exhaustive=True,
                issues=(),
            )

    cif_block = None
    if source_item is not None:
        from molsysmt._private.conversion_pdbqt import PDBQT_FORMS, audit_pdbqt

        if source_form in PDBQT_FORMS or target_form in PDBQT_FORMS:
            issues.extend(
                audit_pdbqt(
                    source_item,
                    source_form,
                    target_form,
                    selection,
                    structure_indices,
                    syntax,
                )
            )
            if source_form in PDBQT_FORMS and target_form in PDBQT_FORMS:
                from molsysmt._private.pdbqt_adapter import identity_selection

                pdbqt_identity = from_naming_scheme is None and identity_selection(
                    source_item, source_form, selection, structure_indices, syntax
                )

        if source_form == "file:sdf" and (
            target_form != "file:sdf"
            or not is_all(selection)
            or not is_all(structure_indices)
        ):
            from molsysmt._private.ctfile import read_sdf

            record = read_sdf(source_item, allow_stereo=True)
            properties = record.properties
            if properties:
                issues.append(
                    ConversionIssue(
                        attribute="sdf_properties",
                        reason="Native domains cannot retain SD property blocks: "
                        + ", ".join(name for name, _ in properties),
                        scope="source_metadata",
                    )
                )
            if any(bond.display is not None for bond in record.bonds):
                issues.append(
                    ConversionIssue(
                        attribute="sdf_bond_display",
                        reason="Native domains retain coordination roles but not the CTAB DISP drawing style.",
                        scope="source_metadata",
                    )
                )
        if target_form == "file:sdf" and source_form in {"molsysmt.MolSys", "file:sdf"}:
            from molsysmt._private.conversion_sdf import audit_sdf_write

            if source_form == "molsysmt.MolSys":
                issues.extend(
                    audit_sdf_write(source_item, selection, structure_indices, syntax)
                )
            elif not is_all(selection) or not is_all(structure_indices):
                from molsysmt.form.file_sdf._native import to_native

                native = to_native(
                    read_sdf(source_item, allow_stereo=True), discard_properties=True
                )
                issues.extend(
                    audit_sdf_write(native, selection, structure_indices, syntax)
                )
        registered_profile = (
            source_form,
            target_form,
        ) in _CONVERSION_AUDIT_PROFILES
        issues.extend(
            _audit_registered_profile(
                source_item,
                source_form,
                target_form,
                selection=selection,
                structure_indices=structure_indices,
                syntax=syntax,
            )
        )
        source_module = _dict_modules[source_form]
        if source_form == "mmcif.PdbxContainers.DataContainer":
            cif_block = source_item
        elif source_form in {"file:cif", "file:cif.gz", "file:bcif", "file:bcif.gz"}:
            # Use a single deposited block for all aspects of this report.
            # Per-field instance queries can infer bonds and emit projection warnings.
            if source_form != target_form:
                cif_block = source_module._native_for_get(
                    source_item, (), get_missing_bonds=False
                )
        if target_form == "parmed.Structure" and source_form in {
            "molsysmt.MolSys",
            "molsysmt.Topology",
            "openmm.Topology",
        }:
            issues.extend(
                _audit_parmed_export(
                    source_item, source_form, selection, structure_indices, syntax
                )
            )
        inspection_item = source_item
        inspection_form = source_form
        inspection_module = source_module
        if source_form in PDBQT_FORMS:
            from molsysmt._private.pdbqt import read, to_native

            inspection_item = to_native(
                read(source_item, text=source_form == "string:pdbqt_text"),
                discard_torsion_tree=True,
            )
            inspection_form = "molsysmt.MolSys"
            inspection_module = _dict_modules[inspection_form]
        if not registered_profile and source_form in {
            "file:h5msm",
            "molsysmt.H5MSMFileHandler",
        }:
            from molsysmt._private.h5msm import modular_h5msm_axes

            if (
                source_form == "file:h5msm"
                and modular_h5msm_axes(source_item) is not None
            ):
                from molsysmt._private.h5msm_storage.modular import read_modular_file
                from molsysmt.native import MolSys

                payload = read_modular_file(
                    source_item, layers={"topology", "chemical_states"}
                )
                # Presence inspection does not project values across either axis.
                inspection_item = MolSys._from_partial_domains(
                    topology=payload["topology"],
                    chemical_states=payload["chemical_states"],
                )
            else:
                from molsysmt.form.molsysmt_H5MSMFileHandler._read_native import (
                    read_native,
                )

                inspection_item = read_native(source_item, skip_digestion=True)
            inspection_form = "molsysmt.MolSys"
            inspection_module = _dict_modules[inspection_form]
        if source_form == "molsysmt.MolSys" and target_form in {
            "file:cif",
            "file:cif.gz",
            "file:bcif",
            "file:bcif.gz",
        }:
            from molsysmt.form.molsysmt_MolSys._cif_export import (
                audit_export as audit_cif,
            )

            issues.extend(
                audit_cif(
                    source_item, target_form, selection, structure_indices, syntax
                )
            )
        elif mol2_export:
            from molsysmt.form.file_mol2._projection import audit_export

            issues.extend(audit_export(source_item, target_form, selection, syntax))
        elif not registered_profile and not (
            rdkit_openff
            or stored_molecule_to_smiles
            or mdtraj_native_inventory(source_form, target_form)
        ):
            # A native single-topology export places its chemical fields on
            # the embedded topology, independently of the container getters.
            chemical_target = target_form
            if source_form in {"molsysmt.MolSys", "parmed.Structure"}:
                chemical_target = {
                    "openmm.Modeller": "openmm.Topology",
                    "mdtraj.Trajectory": "mdtraj.Topology",
                }.get(target_form, target_form)
            target_attributes = _dict_modules[chemical_target].attributes
            supplied_cif = None
            if cif_block is not None:
                supplied_cif = _supplied_cif_chemistry(
                    cif_block,
                    source_module.attributes,
                    target_attributes,
                    structure_indices,
                    chemical_state_index,
                )
            for attribute in _CHEMICAL_ATTRIBUTES:
                if pdbqt_identity or target_attributes.get(attribute, False):
                    continue
                if (
                    target_form == "file:sdf"
                    and attribute
                    in {
                        "atom_stereochemistry",
                        "bond_stereochemistry",
                        "bond_stereo_atom_indices",
                    }
                    and (converter_options or {}).get("stereo_engine") == "rdkit"
                ):
                    # The explicit writer verifies this bounded stereo route
                    # before opening the destination. Ordinary capability
                    # reports still describe the dependency-free default.
                    continue
                present = (
                    attribute in supplied_cif
                    if supplied_cif is not None
                    else _instance_has(
                        inspection_module,
                        inspection_item,
                        attribute,
                        inspection_form,
                        chemical_state_index,
                    )
                )
                if present:
                    issues.append(
                        ConversionIssue(
                            attribute=attribute,
                            reason=(
                                f"{target_form} cannot represent the supplied "
                                f"{attribute} semantics."
                            ),
                        )
                    )

        if source_form == "molsysmt.MolSys" and source_item.chemical_states is not None:
            states = source_item.chemical_states
            if (
                not registered_profile
                and states.n_chemical_states > 1
                and target_form
                not in {
                    "molsysmt.Topology",
                    "molsysmt.MolSys",
                    "molsysviewer.View",
                    "file:h5msm",
                    "molsysmt.H5MSMFileHandler",
                }
            ):
                issues.append(
                    ConversionIssue(
                        attribute="chemical_state_index",
                        reason=(
                            f"{target_form} cannot preserve the ordered multi-state inventory."
                        ),
                        kind="state_collapse",
                    )
                )

            if target_form == "pdbfixer.PDBFixer" and (
                states.n_chemical_states == 1
                or states.reference_chemical_state_index is not None
            ):
                source_bonds = states._get_chemical_state_bonds()
                if not is_all(selection):
                    from molsysmt.basic import select

                    retained = select(
                        source_item,
                        selection=selection,
                        syntax=syntax,
                        skip_digestion=True,
                    )
                    source_bonds = source_bonds.loc[
                        source_bonds["atom1_index"].isin(retained)
                        & source_bonds["atom2_index"].isin(retained)
                    ]
                # A getter on the final OpenMM topology cannot certify the
                # PDB round trip. Verified poses recover supported annotations
                # by endpoints, independently of the parser's bond order.
                for field, reason in (
                    (
                        "bond_order",
                        "PDBFixer can rebuild or reorder bonds. Recovery of individual orders requires verified atom correspondence and does not certify the original bond axis.",
                    ),
                    (
                        "bond_type",
                        "OpenMM bond labels do not preserve the native bond relationship field through PDBFixer.",
                    ),
                ):
                    if field in source_bonds and source_bonds[field].notna().any():
                        issues.append(
                            ConversionIssue(
                                attribute=field,
                                kind="adapter_limitation",
                                reason=reason,
                            )
                        )
                if source_bonds.empty:
                    issues.append(
                        ConversionIssue(
                            attribute="bonded_atoms",
                            reason=(
                                "PDBFixer may reconstruct standard-residue bonds when the "
                                "source declares a known-empty covalent graph."
                            ),
                            kind="target_inference",
                        )
                    )

        if cif_block is not None and target_form in {
            "molsysmt.Topology",
            "molsysmt.MolSys",
        }:
            from molsysmt.form.mmcif_PdbxContainers_DataContainer._bond_state import (
                has_unknown_chem_comp_bond_orders,
            )

            if has_unknown_chem_comp_bond_orders(cif_block):
                issues.append(
                    ConversionIssue(
                        attribute="bond_order",
                        reason=(
                            "mmCIF supplies a chem_comp_bond.value_order code that has "
                            "no documented canonical chemical mapping."
                        ),
                        kind="adapter_limitation",
                    )
                )
    same_form = source_form == target_form
    audited_scopes = get_conversion_audit_scopes(source_form, target_form)
    if native_graphics:
        scopes = {
            "molsysmt.Topology": ("topology",),
            "molsysmt.Structures": ("structures",),
            "molsysmt.MolSys": ("topology", "structures", "molecular_mechanics"),
        }
        audited_scopes = (*audited_scopes, *scopes[source_form])
    if source_form in TEXT and (
        (source_form, target_form) in TEXT_PROJECTIONS
        or target_form in {"biopython.Seq", "biopython.SeqRecord"}
    ):
        from .smonitor import ArgumentError

        try:
            issues.extend(
                audit_text(
                    source_item,
                    source_form,
                    target_form,
                    selection,
                    syntax,
                    converter_options or {},
                    from_naming_scheme,
                )
            )
        except ArgumentError as error:
            if error.extra.get("argument") not in {"item", "name", "naming_scheme"}:
                raise
            return ConversionReport(
                from_form=source_form,
                to_form=target_form,
                outcome="rejected",
                audited_scopes=("topology",),
                issues=(
                    ConversionIssue(
                        attribute="group_name",
                        scope="topology",
                        kind="invalid_input",
                        reason="The selected conversion requires complete, interpretable sequence codes.",
                    ),
                ),
            )
        if audited_scopes != ("all",):
            audited_scopes = (*audited_scopes, "topology")
    if (
        source_item is not None
        and source_form in SEQUENCE_FILES
        and target_form
        in {"molsysmt.Topology", "molsysmt.MolSys", "string:amino_acids_1"}
    ):
        from .sequence_conversion import audit_protein_input

        rejection = audit_protein_input(source_item, source_form, target_form)
        if rejection is not None:
            return rejection
        if target_form != "string:amino_acids_1":
            audited_scopes = (*audited_scopes, "topology")
    if (
        source_item is not None
        and source_form in {"biopython.Seq", "biopython.SeqRecord"}
        and target_form in SEQUENCE_FILES
    ):
        from .sequence_conversion import audit_sequence_export

        rejection = audit_sequence_export(
            source_item,
            source_form,
            target_form,
            selection,
            syntax,
            converter_options or {},
        )
        if rejection is not None:
            return rejection
    record_issues = audit_record(source_item, source_form, target_form)
    if record_issues is not None:
        issues.extend(record_issues)
        audited_scopes = (*audited_scopes, "source_metadata")
    audited_scopes = (*audited_scopes, *graph_scopes)
    if openff_subset is not None:
        audited_scopes = (*audited_scopes, "source_metadata")
    if (
        hdf5_trajectory
        or box_projection
        or openmm_snapshot
        or native_xyz
        or (
            mdanalysis_projection
            and source_form != "MDAnalysis.Topology"
            and target_form != "molsysmt.Topology"
        )
    ) and audited_scopes != ("all",):
        audited_scopes = (*audited_scopes, "structures")
    if (
        mdanalysis_projection
        and not mdanalysis_subset
        and target_form != "molsysmt.Structures"
    ):
        audited_scopes = tuple(
            dict.fromkeys((*audited_scopes, "topology", "source_metadata"))
        )
    if openmm_inventory:
        audited_scopes = (*audited_scopes, "source_metadata")
    if pdb_pose:
        audited_scopes = tuple(
            dict.fromkeys((*audited_scopes, "structures", "source_metadata"))
        )
    if openmm_construction:
        audited_scopes = tuple(
            dict.fromkeys((*audited_scopes, "topology", "structures"))
        )
    if source_item is not None and {source_form, target_form} == {
        "openff.Molecule",
        "openff.Topology",
    }:
        from molsysmt.basic import select
        from molsysmt.form.openff_Molecule._projection import (
            COMPLETE_ATOM_INVENTORY,
            SINGLE_MOLECULE,
            has_full_atom_axis,
            single_molecule,
        )

        atom_indices = (converter_options or {}).get("atom_indices", selection)
        if not is_all(atom_indices) and atom_indices is not None:
            atom_indices = select(
                source_item, selection=atom_indices, syntax=syntax, skip_digestion=True
            )
        topology_source = source_form == "openff.Topology"
        invalid_molecule = topology_source and single_molecule(source_item) is None
        if invalid_molecule or not has_full_atom_axis(
            atom_indices, source_item.n_atoms
        ):
            issue = ConversionIssue(
                attribute="molecules" if invalid_molecule else "atom_indices",
                scope="topology",
                kind="adapter_limitation",
                reason=SINGLE_MOLECULE if invalid_molecule else COMPLETE_ATOM_INVENTORY,
            )
            return ConversionReport(
                from_form=source_form,
                to_form=target_form,
                outcome="rejected",
                audited_scopes=("topology",),
                issues=(*issues, issue),
            )
        audited_scopes = tuple(dict.fromkeys((*audited_scopes, "structures")))
        if topology_source and source_item.box_vectors is not None:
            issues.append(
                ConversionIssue(
                    attribute="box",
                    scope="structures",
                    reason="An OpenFF Molecule has no periodic box field.",
                )
            )
    if (
        (
            source_form in {"file:psf", "openmm.CharmmPsfFile"}
            or is_psf_crd_pair(source_form)
        )
        and not same_form
        and target_form
        in {
            "molsysmt.Topology",
            "openmm.Topology",
            "molsysmt.MolSys",
            "file:h5msm",
            "file:psf",
        }
    ):
        from molsysmt.form.openmm_CharmmPsfFile._projection import read_issues

        issues.extend(read_issues(target_form))
        audited_scopes = (*audited_scopes, "molecular_mechanics")
    if source_form == "molsysmt.MolSys" and target_form == "file:psf":
        from molsysmt.form.file_psf._projection import audit_export

        issues.extend(
            audit_export(
                source_item,
                (converter_options or {}).get("atom_indices", selection),
                syntax,
            )
        )
        audited_scopes = tuple(
            dict.fromkeys(
                (*audited_scopes, "topology", "structures", "molecular_mechanics")
            )
        )
    if source_form == "molsysmt.MolSys" and target_form in {
        "openmm.Topology",
        "openmm.Modeller",
        "mdtraj.Topology",
        "mdtraj.Trajectory",
    }:
        for issue in _engine_topology_issues(
            source_item,
            (converter_options or {}).get("atom_indices", selection),
            syntax,
            chemical_state_index,
        ):
            issues.append(issue)
            if issue.scope not in audited_scopes:
                audited_scopes += (issue.scope,)
    if target_form in {
        "molsysmt.MolecularMechanicsDict",
        "molsysmt.MolecularMechanics",
        "molsysmt.MolSys",
        "file:h5msm",
    } and source_form in {
        "molsysmt.MolSys",
        "molsysmt.MolecularMechanics",
        "molsysmt.MolecularMechanicsDict",
    }:
        issues.extend(
            _audit_mechanics_transfer(
                source_item, target_form, selection, syntax, converter_options
            )
        )
        audited_scopes = tuple(dict.fromkeys((*audited_scopes, "molecular_mechanics")))
    if (
        source_item is not None
        and source_form == "molsysmt.MDCRDFileHandler"
        and target_form
        in {
            "molsysmt.MolSys",
            "file:h5msm",
        }
    ):
        issues.extend(
            _audit_registered_profile(
                source_item,
                source_form,
                "molsysmt.Structures",
                selection=selection,
                structure_indices=structure_indices,
                syntax=syntax,
            )
        )
        audited_scopes = tuple(dict.fromkeys((*audited_scopes, "source_metadata")))
    if (
        source_form == "parmed.GromacsTopologyFile"
        and target_form == "parmed.Structure"
        and getattr(source_item, "molecules", None)
    ):
        issues.append(
            ConversionIssue(
                attribute="molecule_templates",
                scope="source_metadata",
                reason="A plain ParmEd Structure keeps the expanded graph but omits GROMACS templates. Reimporting it can change inferred molecule membership.",
            )
        )
        audited_scopes = tuple(dict.fromkeys((*audited_scopes, "source_metadata")))
    if (
        source_form == "openmm.GromacsTopFile"
        and target_form != source_form
        and conversion_targets(source_form, target_form)
    ):
        issues.append(
            ConversionIssue(
                attribute="force_field_parameters",
                scope="molecular_mechanics",
                reason="This projection reads the OpenMM topology. Keep the GromacsTopFile to construct a parameterized System.",
            )
        )
        audited_scopes = tuple(dict.fromkeys((*audited_scopes, "molecular_mechanics")))
        if target_form == "molsysmt.Topology" and source_item is not None:
            retained = _retained_atoms(source_item, atom_selection, syntax)
            if any(
                retained is None or (a.index in retained and b.index in retained)
                for a, b in source_item.topology.bonds()
            ):
                issues.append(
                    ConversionIssue(
                        attribute="bonded_atom_pairs",
                        scope="chemical_state",
                        reason="A stable inventory cannot carry the OpenMM graph. Convert to molsysmt.MolSys for connectivity.",
                    )
                )
    if source_form == "file:top" and target_form in {
        "molsysmt.MolSys",
        "molsysmt.Topology",
    }:
        issues.append(
            ConversionIssue(
                attribute="force_field_parameters",
                scope="molecular_mechanics",
                reason="Native TOP import reads the occurrence inventory without resolving the force field. Keep the TOP and its includes to reproduce the parameters.",
            )
        )
        audited_scopes = tuple(dict.fromkeys((*audited_scopes, "molecular_mechanics")))
        if target_form == "molsysmt.Topology" and source_item is not None:
            from molsysmt.form.file_top._inventory import read_inventory

            bonds = read_inventory(source_item)["bonds"]
            if not is_all(atom_selection):
                import numpy as np

                from molsysmt.basic import select

                atoms = select(source_item, selection=atom_selection, syntax=syntax)
                bonds = bonds[np.isin(bonds, atoms).all(axis=1)]
            if len(bonds):
                issues.append(
                    ConversionIssue(
                        attribute="bonded_atom_pairs",
                        scope="chemical_state",
                        reason="A stable inventory cannot carry the explicit TOP graph. Convert to molsysmt.MolSys for connectivity and assignments.",
                    )
                )
    if (
        source_form
        in {
            "rdkit.Mol",
            "openff.Molecule",
            "openff.Topology",
            "parmed.Structure",
            "parmed.GromacsTopologyFile",
        }
        and source_item is not None
    ):
        route = conversion_targets(source_form, target_form)
        if route:
            options = converter_options or {}
            atom_selection = options.get("atom_indices", selection)
            if source_form in {"parmed.Structure", "parmed.GromacsTopologyFile"}:
                projected, scopes = _audit_parmed_projection(
                    source_item,
                    route[0],
                    target_form,
                    atom_selection,
                    structure_indices,
                    syntax,
                )
                issues.extend(projected)
            else:
                atom_issues, scopes = _audit_imported_atoms(
                    source_item,
                    source_form,
                    route[0],
                    target_form,
                    atom_selection,
                    selection_structures(source_form, structure_indices, options),
                    syntax,
                )
                issues.extend(atom_issues)
                geometry_issues = _audit_imported_geometry(
                    source_item,
                    source_form,
                    route[0],
                    target_form,
                    structure_indices,
                    options,
                )
                if geometry_issues is not None:
                    issues.extend(geometry_issues)
                    scopes = (*scopes, "structures")
            audited_scopes = tuple(dict.fromkeys((*audited_scopes, *scopes)))
    if target_form == "parmed.Structure" and source_form in {
        "molsysmt.MolSys",
        "molsysmt.Topology",
        "openmm.Topology",
    }:
        # This bounded instance audit is not an exhaustive route profile.
        audited_scopes = tuple(
            dict.fromkeys(
                (*audited_scopes, "topology", "structures", "molecular_mechanics")
            )
        )
    if (
        source_form == "file:sdf"
        or target_form == "file:sdf"
        or source_form in PDBQT_FORMS
        or target_form in PDBQT_FORMS
    ):
        audited_scopes = tuple(
            dict.fromkeys((*audited_scopes, *(issue.scope for issue in issues)))
        )
    if (
        mol2_export
        or (
            source_form == "molsysmt.MolSys"
            and target_form in {"file:cif", "file:cif.gz", "file:bcif", "file:bcif.gz"}
        )
    ) and source_item is not None:
        audited_scopes = (
            "chemical_state",
            "topology",
            "structures",
            "molecular_mechanics",
        )
    if (naming_audited or analysis_issues) and audited_scopes != ("all",):
        extra_scopes = (("topology",) if naming_audited else ()) + tuple(
            issue.scope for issue in (*naming_issues, *analysis_issues)
        )
        audited_scopes = tuple(dict.fromkeys((*audited_scopes, *extra_scopes)))
    if cif_block is not None and target_form in {
        "molsysmt.MolSys",
        "molsysmt.Structures",
        "file:h5msm",
    }:
        from molsysmt.form.mmcif_PdbxContainers_DataContainer._quality import (
            local_plddt,
        )

        quality = local_plddt(cif_block)
        if quality:
            reason = "The native projection omits local pLDDT from ma_qa_metric_local."
            if quality["b_iso_or_equiv"] == "semantics_unverified":
                reason += " Check the source before interpreting B_iso_or_equiv as physical displacement."
            issues.append(
                ConversionIssue(
                    attribute="ma_qa_metric_local",
                    scope="source_metadata",
                    kind="unsupported",
                    reason=reason,
                )
            )
            audited_scopes = tuple(dict.fromkeys((*audited_scopes, "source_metadata")))
    is_exhaustive = is_conversion_audit_exhaustive(source_form, target_form)
    if pdbqt_identity:
        audited_scopes = ("all",)
        is_exhaustive = True

    # Static graph audits cannot assume that every third-party identity
    # converter preserves its complete representation. At runtime, an actual
    # single-form identity instance supplies stronger evidence: the conversion
    # stays within the same representation and can be classified exhaustively.
    selected_view = source_form == "molsysviewer.View" and (
        not is_all(atom_selection) or not is_all(structure_indices)
    )
    selected_graph = source_form in {"rdkit.Mol", "string:smiles"} and not is_all(
        atom_selection
    )
    if (
        source_item is not None
        and same_form
        and not selected_graph
        and not selected_view
        and not mdanalysis_subset
        and openff_subset is None
    ):
        audited_scopes = ("all",)
        is_exhaustive = True
        if source_form == "file:sdf" and (
            not is_all(selection) or not is_all(structure_indices)
        ):
            audited_scopes = tuple(
                dict.fromkeys(
                    (
                        "chemical_state",
                        "source_metadata",
                        *(issue.scope for issue in issues),
                    )
                )
            )
            is_exhaustive = False
        if source_form in PDBQT_FORMS and not pdbqt_identity:
            audited_scopes = tuple(
                dict.fromkeys(("source_metadata", *(issue.scope for issue in issues)))
            )
            is_exhaustive = False

    interpreted_identity = (
        from_naming_scheme is not None
        and same_form
        and source_form
        not in {
            "molsysmt.MolSys",
            "molsysmt.Topology",
            "molsysmt.MolSysBuilder",
            "molsysmt.TopologyDict",
            "molsysmt.MolSysDict",
        }
    )
    if interpreted_identity:
        is_exhaustive = False
        audited_scopes = tuple(
            dict.fromkeys(
                ("chemical_state", "topology", *(issue.scope for issue in issues))
            )
        )
    if any(issue.kind == "unsupported_input" for issue in issues):
        return ConversionReport(
            from_form=source_form,
            to_form=target_form,
            outcome="rejected",
            audited_scopes=audited_scopes,
            issues=tuple(issues),
        )
    outcome = (
        "lossy"
        if issues
        else (
            "exact"
            if same_form
            and not selected_graph
            and not selected_view
            and not interpreted_identity
            and not mdanalysis_subset
            and openff_subset is None
            else "equivalent"
        )
    )
    return ConversionReport(
        from_form=source_form,
        to_form=target_form,
        outcome=outcome,
        audited_scopes=audited_scopes,
        is_exhaustive=is_exhaustive,
        issues=tuple(issues),
        chemical_state_index=chemical_state_index,
    )
