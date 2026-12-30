"""Native build diagnostics and detached preparation without scene adoption."""

from argdigest import arg_digest
from smonitor import signal

from molsysmt.topology._sequence import DEFAULT_ALIGNMENT_CELL_BUDGET

from ._basic import _native_documentation
from ._chemical_edits import _run_add_missing_bonds, _run_reconcile_protonation
from ._geometry import _run_alternate_locations


def _alternate_edit_documentation(function):
    function = _native_documentation(
        "solve_atoms_with_alternate_location", module="build"
    )(function)
    function.__doc__ += (
        "\nView integration\n----------------\n"
        "update_view : bool, keyword-only, default=True\n"
        "    Reconcile the completed native in-place edit. False defers only "
        "scene projection; sync_view() retries projection without science.\n"
        "Requires an open loaded native owner with coordinates. Returns native "
        "None; no in_place switch or independent output is invented. Atom and "
        "structure indices, chemistry and source identity remain. The native "
        "tool writes selected coordinates, occupancy, B factors and consistent atom-ID "
        "labels; IDs are not correspondence indices. Alternate-site records "
        "remain available. Native order, location policy, units and analysis "
        "invalidation remain unchanged; there is no visible-frame substitution, "
        "conformer search or molecular preparation. Calls that publish no "
        "selected site preserve managed revision/history; repeating a native write "
        "can invalidate coverage even with equal coordinate values. Clean "
        "rejections retain prior pending work, while partial native writes "
        "enter uncertain state and require explicit replacement. A scene "
        "failure after successful science exposes science_completed and "
        "scientific_result=None; retry synchronization only. Native preflight "
        "rejects invalid selected sites before publication. Native digestion "
        "flags are forwarded; scientific site validation remains active.\n"
    )
    return function


def _bond_edit_documentation(function):
    function = _native_documentation("add_missing_bonds", module="build")(function)
    function.__doc__ += (
        "\nView integration\n----------------\n"
        "update_view : bool, keyword-only, default=True\n"
        "    Reconcile an admitted in-place bond addition. False defers the "
        "scene only; sync_view() completes pending projection without repeating "
        "the scientific calculation. Independent outputs are never adopted.\n"
        "Requires an open loaded owner. Native in_place=True returns None, "
        "while False returns a separate molecular system. Atom, structure and "
        "chemical-state identities are retained; the native reference state "
        "and structure_index=0 apply, not the visible frame. Native template, "
        "distance, selection, chain and periodic rules remain unchanged. No "
        "bond order, type, complete chemistry, hydrogen preparation or engine "
        "fallback is inferred by the addon. The native writer rebuilds "
        "components and invalidates all named analyses on graph changes, "
        "including evaluated-empty coverage, without running detectors. Empty "
        "candidates preserve coverage, history and managed revision; they can "
        "still synchronize earlier pending edits when update_view=True. A "
        "scene failure exposes science_completed=True and scientific_result; "
        "retry synchronization only. Atomic native rejections preserve prior "
        "pending work; uncertain writes require explicit recovery.\n"
    )
    return function


def _protonation_edit_documentation(function):
    function = _native_documentation("reconcile_protonation", module="build")(function)
    function.__doc__ += (
        "\nView integration\n----------------\n"
        "update_view : bool, keyword-only, default=True\n"
        "    Reconcile an admitted in-place atom removal. False defers scene "
        "projection only; sync_view() retries without repeating science.\n"
        "The native in_place=False default returns an independent system through "
        "the serialized current-primary reader, including pending edits; this "
        "flag never adopts that output. In-place execution prepares one public "
        "native ProtonationAssessment under the host edit lock, validates its "
        "bidirectional positional atom maps and unchanged structure axis, and "
        "applies that same decision once. The addon neither repeats pH inference "
        "nor guesses identity from names, IDs or coordinates. Native source "
        "state, fixed-pKa approximation, unassessed/naming limits, chemistry, "
        "all-structure projection and None in-place return remain unchanged. "
        "No H addition, charge assignment, chemical-state selection or readiness "
        "certificate is introduced. Native no-ops preserve domains and managed "
        "revision; an update may still synchronize earlier pending edits. "
        "Named analyses follow native subset remapping without recalculation; "
        "scene history is not molecular Undo. Native prepublication failures "
        "preserve prior pending work. A projection failure exposes "
        "science_completed=True and scientific_result=None; retry synchronization, "
        "not protonation calculation. Unexpected postpublication errors remain "
        "uncertain and require explicit recovery. Scientific output can be "
        "resident; no out-of-core or universal memory bound is promised.\n"
    )
    return function


def _independent_build_documentation(name, *, local_skip=False):
    def decorate(function):
        function = _native_documentation(name, module="build")(function)
        if local_skip:
            function.__doc__ = function.__doc__.replace(
                "\nReturns\n-------",
                "\nskip_digestion : bool, default=False\n"
                "    Keyword-only addon validation control, not forwarded to "
                "the native function. Native validation always applies.\n\n"
                "Returns\n-------",
                1,
            )
        result_description = (
            "returns an independent native MolSysBuilder; "
            if name == "editable"
            else "returns a new system when molecules are removed, otherwise the current primary; "
            if name == "remove_overlapping_molecules"
            else "returns a dictionary containing a separate molecular system and its report; "
            if name == "add_terminal_atoms"
            else "returns candidate coordinates and their report; "
            if name == "get_missing_residue_coordinates_from_template"
            else "returns a set of candidate conformations and an attempt report; "
            if name == "model_missing_loop"
            else "returns a separate molecular system, optionally in its native system/report dictionary; "
            if name
            in {
                "add_missing_heavy_atoms",
                "add_missing_residues",
                "add_missing_terminal_cappings",
            }
            else "returns a separate molecular system; "
            if name
            in {
                "make_bioassembly",
                "mutate",
                "build_peptide",
                "solvate",
            }
            else "returns a separate molecular system, optionally with its report; "
        )
        function.__doc__ += (
            "\nView integration\n----------------\n"
            "Reads the current view.molsys through the serialized molecular "
            "reader, including completed pending edits. The native function "
            + result_description
            + "it does not replace view.molsys or publish scene/history changes. "
            "There is no update_view control or implicit adoption. Native "
            "chemical-state, structure, method, prerequisite, provenance, unit "
            "and validation contracts remain unchanged. No chemistry, model "
            "or optional engine is selected or prepared by the addon. An open "
            "loaded owner is required.\n"
        )
        if name == "add_missing_residues":
            function.__doc__ += (
                "The caller supplies the gap and coordinates. Native atom and group maps, "
                "attribute coverage and optional Recorda evidence accompany the result "
                "when requested.\n"
            )
        if name == "project_atom_names":
            function.__doc__ += (
                "Export naming projection\n------------------------\n"
                "target_form selects the native naming constraint, not a file "
                "write or output-format conversion. All source atoms and "
                "structures remain; report index maps are identity maps with "
                "original/projected labels, not a name-based atom match. "
                "No atom types, elements, chemistry or template-sensitive "
                "assignments are inferred or recertified. Native geometry "
                "blocks stay protected and shared until a later native edit; "
                "this projection does not require a trajectory-sized geometry "
                "copy. Existing assignments retain their provenance and may "
                "fail their native export validation after renaming.\n"
            )
        else:
            function.__doc__ += (
                "Full native copying may materialize coordinates and is not "
                "an out-of-core trajectory promise.\n"
            )
        if name == "solvate":
            function.__doc__ += (
                "Solvation explicitly creates a new solvent/ion system using the "
                "requested native engine and its stored/default force-field "
                "settings. Exactly one loaded structure and engine-ready chemistry "
                "are required; no hydrogen completion, protonation or visible-structure "
                "selection is performed. Native box shapes, clearance/ionic-strength "
                "units, model precedence, metadata losses and return forms remain "
                "unchanged. Results are never adopted automatically. Native "
                "identifier preservation and exact-ion-count repairs are received. "
                "random_seed and skip_digestion are forwarded to the native "
                "boundary; the facade does not renumber inputs, compensate "
                "counts or switch engines. "
                "A solvated box is a preparation output, not an equilibrated "
                "ensemble or a certificate of suitable simulation conditions.\n"
            )
        elif name == "add_ions":
            function.__doc__ += (
                "Replaces complete native water molecules with monovalent ions "
                "in an independent result. Exactly one structure/state, declared "
                "water membership and a valid periodic cell are required. Count, "
                "charge-source, seed, distance and placement-attempt policies are "
                "explicit native inputs. The native report preserves both atom "
                "maps and records distance units and seed. New formal charges "
                "are not assigned partial charges or force-field parameters. "
                "No automatic neutralization, scene replacement, equilibration, "
                "managed in-place mode or update_view argument is introduced.\n"
            )
        elif name == "make_bioassembly":
            function.__doc__ += (
                "The explicit operation dictionary or stored assembly name "
                "is interpreted by native MolSysMT. None selects its first "
                "stored assembly; chains must have declared source indices. "
                "Structure indices retain native order/repetitions and default "
                "to structure 0, not the visible structure. Common chain sets "
                "and proper rotations are supported; heterogeneous per-operation "
                "chain sets retain native rejection. Source chain IDs are "
                "preserved once; generated collisions use native unique IDs, "
                "while author names may repeat. No assembly inference, atom-map "
                "report, scene source block, periodic repair or physical-validity "
                "certificate is added. Native form/domain/composition limits "
                "remain unchanged.\n"
            )
        elif name == "merge_nonpolar_hydrogens":
            function.__doc__ += (
                "typing_scheme='autodock4' is explicit. Stored H labels merge "
                "into their retained single-bonded heavy parents; HD labels "
                "remain. Names do not choose the reduction. Complete single-state "
                "chemistry, known hydrogen inventory, finite stored charges and "
                "typing are prerequisites; the addon calculates none of them. "
                "The native atom_projection@1 report distinguishes direct "
                "correspondence, omitted atoms and merged H/parent pairs, with "
                "charge transfers/totals declared in elementary_charge. The "
                "result retains derived assignment provenance and clears reduced "
                "interaction analyses; the source is preserved. This does not "
                "derive a general united-atom force field or persist mechanics "
                "in H5MSM 0.5. Optional attribution and native validation remain "
                "with MolSysMT.\n"
            )
        elif name == "add_terminal_atoms":
            function.__doc__ += (
                "Each declared atom has one existing parent and supplied finite "
                "length coordinates covering every source structure. Native "
                "attachment appends atoms without moving or reordering old atoms, "
                "inherits parent membership and normalizes IDs to strings. No "
                "coordinates, chemistry, hydrogen inventory or force-field "
                "parameters are inferred. The terminal_attachment@1 report "
                "declares old/new identity, parent pairs, original source axes, "
                "canonical nm coordinate units and supplied-coordinate evidence. "
                "An independent record is retained in output preparation history. "
                "Nonempty expansion invalidates output analysis coverage and "
                "preserves the source; strict attribute policy rejects unsupported "
                "new values, while intersection reports discarded attributes. "
                "An empty addition preserves coverage and attributes. Native "
                "single-state, mapping and persistence limits remain explicit.\n"
            )
        elif name == "add_missing_heavy_atoms":
            function.__doc__ += (
                "Native bounded template placement estimates supported missing "
                "non-H atoms across all source structures. Standard and curated "
                "modified-residue support, observed-geometry checks and unassessed "
                "warnings remain native; no clash, stereochemistry, rotamer or "
                "energy-minimum guarantee is added. Native expansion can reorder "
                "atom indices while preserving old IDs and observed coordinates. "
                "Output analyses retain remapped provenance but lose occurrences "
                "and evaluated coverage. Existing chemistry/state metadata is "
                "retained; new chemical values remain unknown. Attribute policy "
                "controls native drops of unsupported structural/mechanical data. "
                "PDBFixer is an explicit optional engine with its own limits, not "
                "an automatic fallback. No hydrogen preparation or per-frame "
                "selection is invented.\n"
            )
        elif name == "add_missing_hydrogens":
            function.__doc__ += (
                "Legacy pH mode and fixed_chemical_state mode retain their "
                "different native contracts. Fixed-state geometry requires "
                "pH=None, explicit RDKit, one prepared component/state/structure "
                "and a complete declared hydrogen inventory. Old coordinates "
                "and indices remain; appended H carry parent maps and stored "
                "generation/attachment history, also preserved by H5MSM. No "
                "protonation choice, heavy conformer, minimization, periodic "
                "reconstruction or fallback engine is introduced. Legacy pH "
                "preparation uses approximate residue rules and does not remove "
                "already present hydrogens. Optional engines retain their own "
                "structure/form/metadata limits. No implicit visible-structure "
                "selection or additional synchronization is added.\n"
            )
        elif name == "add_missing_terminal_cappings":
            function.__doc__ += (
                "The native engine can complete terminal atoms or insert explicit "
                "ACE/NME groups and complete the opposite uncapped terminus, "
                "retaining bounded heavy-atom preflight and "
                "unassessed warnings. Native atom expansion preserves observed "
                "coordinates and IDs but can reorder indices; output analyses "
                "are remapped and invalidated while the source is preserved. "
                "New chemical assignments remain unknown and native attribute "
                "loss diagnostics remain visible. Geometry does not certify "
                "terminal chemistry or physical refinement. PDBFixer and keep_ids "
                "retain their native limitations; no report, attribute policy "
                "or hidden preparation control is invented.\n"
            )
        elif name == "editable":
            function.__doc__ += (
                "The builder copies native topology, chemical states, structures "
                "and state associations. Native builder conversion does not carry "
                "molecular mechanics or named interaction analyses. Its edits and "
                "build() outputs remain independent, also after owner replacement "
                "or closure; they are not managed edits of view.molsys. Native "
                "builder validation, coordinate-growth restrictions and domain "
                "limits remain unchanged. A loaded owner is required; use "
                "molsysmt.build.editable() directly to start an empty builder.\n"
            )
        elif name == "remove_overlapping_molecules":
            function.__doc__ += (
                "selection identifies candidate atoms whose entire declared "
                "molecules can be removed; selection_2 supplies reference atoms, "
                "or its default uses the atom complement, including unselected "
                "atoms of partially selected candidate molecules. There is no "
                "implicit exclusion of contacts within one molecule. Contacts are evaluated only "
                "at structure_index, default 0 rather than the visible structure. "
                "Removal applies to every retained structure with native remapping. "
                "Native pbc=True falls back to nonperiodic contacts without a box. "
                "There is no alignment, chemistry repair or repeated trajectory "
                "calculation. A no-contact result aliases view.molsys, so subsequent "
                "raw edits to that result are ordinary external system edits, not "
                "automatically observed scene changes.\n"
            )
        elif name == "mutate":
            function.__doc__ += (
                "Mutations use native group_index/group_id/group_name keys or "
                "source-ID mutation strings, with explicit selection and engine. "
                "The native route retains observed backbone coordinates and can "
                "leave unsupported side chains incomplete with unassessed "
                "warnings. Native hydrogen rebuilding when H are present, "
                "attribute loss, index remapping and analysis invalidation remain "
                "visible. PDBFixer is optional and explicit; no fallback, rotamer, "
                "clash, protonation or energy-minimum certificate is introduced. "
                "The addon selects no visible frame or implicit subsystem.\n"
            )
        elif name == "build_peptide":
            function.__doc__ += (
                "Builds a new peptide from the sequence converted from the "
                "current system. This is fresh native construction, not a "
                "coordinate repair or trajectory reconstruction. Output pose, "
                "atom identity, chemistry and mechanics follow native template "
                "construction; source geometry, named analyses and arbitrary "
                "metadata are not transferred. Native sequence, chain, naming "
                "and output-form limits remain. LEaP is an explicit optional "
                "engine; the addon adds no engine fallback, solvent, alignment "
                "or physical refinement. Use ordinary molsysmt.build.build_peptide "
                "with an explicit sequence to construct without a loaded view.\n"
            )
        return function

    return decorate


class _BuildTools:
    _NAMES = (
        "infer_covalent_bonds",
        "assign_autodock_atom_types",
        "assign_partial_charges",
        "project_atom_names",
        "make_bioassembly",
        "merge_nonpolar_hydrogens",
        "add_terminal_atoms",
        "add_missing_heavy_atoms",
        "add_missing_residues",
        "get_missing_residue_coordinates_from_template",
        "model_missing_loop",
        "add_missing_bonds",
        "solve_atoms_with_alternate_location",
        "add_missing_hydrogens",
        "add_missing_terminal_cappings",
        "editable",
        "remove_overlapping_molecules",
        "mutate",
        "build_peptide",
        "solvate",
        "add_ions",
        "add_missing_virtual_sites",
        "make_water_box",
        "reconcile_protonation",
        "assess_protonation",
        "get_residue_chemical_coverage",
        "get_covalent_bond_candidates",
        "get_peptide_bond_candidates",
        "assess_peptide_junctions",
        "get_missing_heavy_atoms",
        "get_missing_bonds",
        "get_missing_residues",
        "get_missing_terminal_cappings",
        "get_non_standard_residues",
        "get_disulfide_bonds",
        "has_hydrogens",
        "is_solvated",
    )

    def __init__(self, owner):
        self._owner = owner

    def __dir__(self):
        return list(self._NAMES)

    def _call(self, name, parameters):
        from molsysmt import build

        return self._owner._read(getattr(build, name), parameters)

    @_native_documentation("make_water_box", module="build", bind_primary=False)
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def make_water_box(self, box, form="molsysmt.MolSys", skip_digestion=False):
        from molsysmt import build

        self._owner._view()
        return build.make_water_box(box=box, form=form, skip_digestion=skip_digestion)

    @_independent_build_documentation("add_missing_virtual_sites")
    @signal(tags=["addon", "build", "preparation"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def add_missing_virtual_sites(
        self,
        water_model,
        forcefield="AMBER14",
        structure_indices="all",
        attribute_policy="intersection",
        return_report=False,
        skip_digestion=False,
    ):
        return self._call(
            "add_missing_virtual_sites",
            {
                "water_model": water_model,
                "forcefield": forcefield,
                "structure_indices": structure_indices,
                "attribute_policy": attribute_policy,
                "return_report": return_report,
                "skip_digestion": skip_digestion,
            },
        )

    @_native_documentation("get_residue_chemical_coverage", module="build")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def get_residue_chemical_coverage(
        self,
        selection="all",
        structure_indices="all",
        chemical_state="reference",
        syntax="MolSysMT",
        skip_digestion=False,
    ):
        return self._call(
            "get_residue_chemical_coverage",
            {
                "selection": selection,
                "structure_indices": structure_indices,
                "chemical_state": chemical_state,
                "syntax": syntax,
                "skip_digestion": skip_digestion,
            },
        )

    @_native_documentation("get_covalent_bond_candidates", module="build")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def get_covalent_bond_candidates(
        self,
        selection="all",
        structure_indices="all",
        chemical_state="reference",
        syntax="MolSysMT",
        skip_digestion=False,
        *,
        method="exact_heavy_group_templates",
    ):
        return self._call(
            "get_covalent_bond_candidates",
            {
                "selection": selection,
                "structure_indices": structure_indices,
                "chemical_state": chemical_state,
                "syntax": syntax,
                "skip_digestion": skip_digestion,
                "method": method,
            },
        )

    @_native_documentation("get_peptide_bond_candidates", module="build")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def get_peptide_bond_candidates(
        self,
        selection="all",
        structure_indices="all",
        chemical_state="reference",
        max_bond_length="2 angstroms",
        pbc=False,
        syntax="MolSysMT",
        skip_digestion=False,
        *,
        method="adjacent_backbone_distance",
    ):
        return self._call(
            "get_peptide_bond_candidates",
            {
                "selection": selection,
                "structure_indices": structure_indices,
                "chemical_state": chemical_state,
                "max_bond_length": max_bond_length,
                "pbc": pbc,
                "syntax": syntax,
                "skip_digestion": skip_digestion,
                "method": method,
            },
        )

    @_native_documentation("assess_peptide_junctions", module="build")
    @signal(tags=["addon", "build", "diagnostics"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def assess_peptide_junctions(
        self,
        group_pairs,
        *,
        selection=None,
        structure_index=0,
        clash_distance="0.18 nm",
        pbc=False,
        syntax="MolSysMT",
        skip_digestion=False,
    ):
        return self._call(
            "assess_peptide_junctions",
            {
                "group_pairs": group_pairs,
                "selection": selection,
                "structure_index": structure_index,
                "clash_distance": clash_distance,
                "pbc": pbc,
                "syntax": syntax,
                "skip_digestion": skip_digestion,
            },
        )

    @_native_documentation("get_missing_heavy_atoms", module="build")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def get_missing_heavy_atoms(
        self,
        selection="all",
        syntax="MolSysMT",
        engine="MolSysMT",
        *,
        skip_digestion=False,
    ):
        return self._call(
            "get_missing_heavy_atoms",
            {
                "selection": selection,
                "syntax": syntax,
                "engine": engine,
            },
        )

    @_native_documentation("get_missing_bonds", module="build")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def get_missing_bonds(
        self,
        selection="all",
        structure_index=0,
        max_bond_length="2 angstroms",
        disulfide_bonds=False,
        disulfide_group_names=None,
        pbc=True,
        syntax="MolSysMT",
        engine="MolSysMT",
        sorted=True,
        skip_digestion=False,
        *,
        chemical_state="reference",
        with_templates=True,
        with_distances=True,
    ):
        return self._call(
            "get_missing_bonds",
            {
                "selection": selection,
                "structure_index": structure_index,
                "max_bond_length": max_bond_length,
                "disulfide_bonds": disulfide_bonds,
                "disulfide_group_names": disulfide_group_names,
                "pbc": pbc,
                "syntax": syntax,
                "engine": engine,
                "sorted": sorted,
                "skip_digestion": skip_digestion,
                "chemical_state": chemical_state,
                "with_templates": with_templates,
                "with_distances": with_distances,
            },
        )

    @_native_documentation("get_missing_residues", module="build")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def get_missing_residues(
        self,
        sequence=None,
        selection="all",
        syntax="MolSysMT",
        engine="MolSysMT",
        *,
        return_report=False,
        skip_digestion=False,
    ):
        return self._call(
            "get_missing_residues",
            {
                "sequence": sequence,
                "selection": selection,
                "syntax": syntax,
                "engine": engine,
                "return_report": return_report,
            },
        )

    @_native_documentation("get_missing_terminal_cappings", module="build")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def get_missing_terminal_cappings(
        self,
        selection="all",
        syntax="MolSysMT",
        engine="MolSysMT",
        *,
        skip_digestion=False,
    ):
        return self._call(
            "get_missing_terminal_cappings",
            {
                "selection": selection,
                "syntax": syntax,
                "engine": engine,
            },
        )

    @_native_documentation("get_non_standard_residues", module="build")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def get_non_standard_residues(
        self,
        selection="all",
        syntax="MolSysMT",
        engine="MolSysMT",
        *,
        skip_digestion=False,
    ):
        return self._call(
            "get_non_standard_residues",
            {
                "selection": selection,
                "syntax": syntax,
                "engine": engine,
            },
        )

    @_native_documentation("get_disulfide_bonds", module="build")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def get_disulfide_bonds(
        self,
        selection="all",
        structure_index=0,
        max_bond_length=None,
        group_names=None,
        pbc=True,
        syntax="MolSysMT",
        engine="MolSysMT",
        sorted=True,
        skip_digestion=False,
    ):
        return self._call(
            "get_disulfide_bonds",
            {
                "selection": selection,
                "structure_index": structure_index,
                "max_bond_length": max_bond_length,
                "group_names": group_names,
                "pbc": pbc,
                "syntax": syntax,
                "engine": engine,
                "sorted": sorted,
                "skip_digestion": skip_digestion,
            },
        )

    @_native_documentation("has_hydrogens", module="build")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def has_hydrogens(
        self,
        selection="all",
        syntax="MolSysMT",
        skip_digestion=False,
    ):
        return self._call(
            "has_hydrogens",
            {
                "selection": selection,
                "syntax": syntax,
                "skip_digestion": skip_digestion,
            },
        )

    @_native_documentation("is_solvated", module="build")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def is_solvated(
        self,
        skip_digestion=False,
        *,
        structure_indices="all",
    ):
        return self._call(
            "is_solvated",
            {
                "skip_digestion": skip_digestion,
                "structure_indices": structure_indices,
            },
        )

    @_independent_build_documentation("infer_covalent_bonds")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def infer_covalent_bonds(
        self,
        selection="all",
        structure_indices="all",
        chemical_state="reference",
        method="supported_group_templates",
        return_report=False,
        syntax="MolSysMT",
        skip_digestion=False,
    ):
        return self._call(
            "infer_covalent_bonds",
            {
                "selection": selection,
                "structure_indices": structure_indices,
                "chemical_state": chemical_state,
                "method": method,
                "return_report": return_report,
                "syntax": syntax,
                "skip_digestion": skip_digestion,
            },
        )

    @_independent_build_documentation("assign_autodock_atom_types")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def assign_autodock_atom_types(
        self,
        typing_scheme,
        structure_indices="all",
        chemical_state="reference",
        method="chemical_environment",
        return_report=False,
        skip_digestion=False,
    ):
        return self._call(
            "assign_autodock_atom_types",
            {
                "typing_scheme": typing_scheme,
                "structure_indices": structure_indices,
                "chemical_state": chemical_state,
                "method": method,
                "return_report": return_report,
                "skip_digestion": skip_digestion,
            },
        )

    @_independent_build_documentation("assign_partial_charges")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def assign_partial_charges(
        self,
        method,
        structure_indices="all",
        chemical_state="reference",
        forcefield=None,
        water_model=None,
        expected_total_charge=None,
        return_report=False,
        skip_digestion=False,
    ):
        return self._call(
            "assign_partial_charges",
            {
                "method": method,
                "structure_indices": structure_indices,
                "chemical_state": chemical_state,
                "forcefield": forcefield,
                "water_model": water_model,
                "expected_total_charge": expected_total_charge,
                "return_report": return_report,
                "skip_digestion": skip_digestion,
            },
        )

    @_independent_build_documentation("project_atom_names")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def project_atom_names(
        self,
        target_form,
        selection="all",
        return_report=False,
        syntax="MolSysMT",
        skip_digestion=False,
    ):
        return self._call(
            "project_atom_names",
            {
                "target_form": target_form,
                "selection": selection,
                "return_report": return_report,
                "syntax": syntax,
                "skip_digestion": skip_digestion,
            },
        )

    @_independent_build_documentation("make_bioassembly")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def make_bioassembly(
        self,
        bioassembly=None,
        structure_indices=0,
        to_form=None,
        skip_digestion=False,
        *,
        return_report=False,
        return_recorda=False,
    ):
        return self._call(
            "make_bioassembly",
            {
                "bioassembly": bioassembly,
                "structure_indices": structure_indices,
                "to_form": to_form,
                "skip_digestion": skip_digestion,
                "return_report": return_report,
                "return_recorda": return_recorda,
            },
        )

    @_independent_build_documentation("merge_nonpolar_hydrogens")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def merge_nonpolar_hydrogens(
        self,
        typing_scheme,
        selection="all",
        structure_indices="all",
        chemical_state="reference",
        return_report=False,
        syntax="MolSysMT",
        skip_digestion=False,
    ):
        return self._call(
            "merge_nonpolar_hydrogens",
            {
                "typing_scheme": typing_scheme,
                "selection": selection,
                "structure_indices": structure_indices,
                "chemical_state": chemical_state,
                "return_report": return_report,
                "syntax": syntax,
                "skip_digestion": skip_digestion,
            },
        )

    @_independent_build_documentation("add_terminal_atoms")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def add_terminal_atoms(
        self,
        new_atoms,
        coordinates,
        attribute_policy="intersection",
        skip_digestion=False,
    ):
        return self._call(
            "add_terminal_atoms",
            {
                "new_atoms": new_atoms,
                "coordinates": coordinates,
                "attribute_policy": attribute_policy,
                "skip_digestion": skip_digestion,
            },
        )

    @_independent_build_documentation("add_missing_residues")
    @signal(tags=["addon", "build", "preparation"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def add_missing_residues(
        self,
        missing_residues,
        residue_coordinates,
        *,
        detection_report=None,
        attribute_policy="intersection",
        return_report=False,
        skip_digestion=False,
        return_recorda=False,
    ):
        return self._call(
            "add_missing_residues",
            {
                "missing_residues": missing_residues,
                "residue_coordinates": residue_coordinates,
                "detection_report": detection_report,
                "attribute_policy": attribute_policy,
                "return_report": return_report,
                "skip_digestion": skip_digestion,
                "return_recorda": return_recorda,
            },
        )

    @_independent_build_documentation("get_missing_residue_coordinates_from_template")
    @signal(tags=["addon", "build", "preparation"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def get_missing_residue_coordinates_from_template(
        self,
        missing_residues,
        template,
        *,
        template_chain_index=0,
        flank_size=2,
        fit_atom_names=("N", "CA", "C"),
        alignment_index=None,
        detection_report=None,
        template_source=None,
        template_confidence=None,
        skip_digestion=False,
        max_alignments=None,
        max_alignment_cells=DEFAULT_ALIGNMENT_CELL_BUDGET,
    ):
        return self._call(
            "get_missing_residue_coordinates_from_template",
            {
                "missing_residues": missing_residues,
                "template": template,
                "template_chain_index": template_chain_index,
                "flank_size": flank_size,
                "fit_atom_names": fit_atom_names,
                "alignment_index": alignment_index,
                "detection_report": detection_report,
                "template_source": template_source,
                "template_confidence": template_confidence,
                "skip_digestion": skip_digestion,
                "max_alignments": max_alignments,
                "max_alignment_cells": max_alignment_cells,
            },
        )

    @_independent_build_documentation("model_missing_loop")
    @signal(tags=["addon", "build", "preparation"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def model_missing_loop(
        self,
        missing_residues,
        *,
        detection_report=None,
        engine="PDBFixer",
        max_attempts=3,
        max_seconds=60.0,
        random_seed=0,
        clash_distance="0.18 nm",
        refinement=None,
        skip_digestion=False,
    ):
        return self._call(
            "model_missing_loop",
            {
                "missing_residues": missing_residues,
                "detection_report": detection_report,
                "engine": engine,
                "max_attempts": max_attempts,
                "max_seconds": max_seconds,
                "random_seed": random_seed,
                "clash_distance": clash_distance,
                "refinement": refinement,
                "skip_digestion": skip_digestion,
            },
        )

    @_independent_build_documentation("add_missing_heavy_atoms")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def add_missing_heavy_atoms(
        self,
        selection="all",
        syntax="MolSysMT",
        engine="MolSysMT",
        skip_digestion=False,
        *,
        attribute_policy="intersection",
        return_report=False,
        side_chain_method=None,
        return_recorda=False,
    ):
        return self._call(
            "add_missing_heavy_atoms",
            {
                "selection": selection,
                "syntax": syntax,
                "engine": engine,
                "skip_digestion": skip_digestion,
                "attribute_policy": attribute_policy,
                "return_report": return_report,
                "side_chain_method": side_chain_method,
                "return_recorda": return_recorda,
            },
        )

    @_independent_build_documentation("add_missing_hydrogens")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def add_missing_hydrogens(
        self,
        pH=7.4,
        engine="OpenMM",
        skip_digestion=False,
        *,
        mode="pH",
        chemical_state="reference",
        structure_indices="all",
        return_report=False,
        attribute_policy="intersection",
        random_seed=None,
        return_recorda=False,
    ):
        return self._call(
            "add_missing_hydrogens",
            {
                "pH": pH,
                "engine": engine,
                "skip_digestion": skip_digestion,
                "mode": mode,
                "chemical_state": chemical_state,
                "structure_indices": structure_indices,
                "return_report": return_report,
                "attribute_policy": attribute_policy,
                "random_seed": random_seed,
                "return_recorda": return_recorda,
            },
        )

    @_independent_build_documentation("add_missing_terminal_cappings")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def add_missing_terminal_cappings(
        self,
        N_terminal=None,
        C_terminal=None,
        pH=7.4,
        keep_ids=False,
        selection="all",
        syntax="MolSysMT",
        engine="MolSysMT",
        skip_digestion=False,
        *,
        attribute_policy="intersection",
        return_report=False,
        return_recorda=False,
    ):
        return self._call(
            "add_missing_terminal_cappings",
            {
                "N_terminal": N_terminal,
                "C_terminal": C_terminal,
                "pH": pH,
                "keep_ids": keep_ids,
                "selection": selection,
                "syntax": syntax,
                "engine": engine,
                "skip_digestion": skip_digestion,
                "attribute_policy": attribute_policy,
                "return_report": return_report,
                "return_recorda": return_recorda,
            },
        )

    @_independent_build_documentation("editable")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def editable(self, skip_digestion=False):
        return self._call("editable", {"skip_digestion": skip_digestion})

    @_independent_build_documentation("remove_overlapping_molecules", local_skip=True)
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def remove_overlapping_molecules(
        self,
        selection,
        selection_2=None,
        structure_index=0,
        threshold="3 angstroms",
        pbc=True,
        syntax="MolSysMT",
        *,
        skip_digestion=False,
    ):
        return self._call(
            "remove_overlapping_molecules",
            {
                "selection": selection,
                "selection_2": selection_2,
                "structure_index": structure_index,
                "threshold": threshold,
                "pbc": pbc,
                "syntax": syntax,
            },
        )

    @_independent_build_documentation("mutate")
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def mutate(
        self,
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
        return self._call(
            "mutate",
            {
                "mutations": mutations,
                "attribute_policy": attribute_policy,
                "return_report": return_report,
                "return_recorda": return_recorda,
                "keys": keys,
                "selection": selection,
                "syntax": syntax,
                "engine": engine,
                "skip_digestion": skip_digestion,
            },
        )

    @_independent_build_documentation("build_peptide", local_skip=False)
    @signal(tags=["addon", "build"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def build_peptide(
        self,
        to_form="molsysmt.MolSys",
        engine="MolSysMT",
        skip_digestion=False,
        *,
        from_naming_scheme=None,
        return_recorda=False,
    ):
        return self._call(
            "build_peptide",
            {
                "to_form": to_form,
                "engine": engine,
                "skip_digestion": skip_digestion,
                "from_naming_scheme": from_naming_scheme,
                "return_recorda": return_recorda,
            },
        )

    @_independent_build_documentation("solvate")
    @signal(tags=["addon", "build", "preparation"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def solvate(
        self,
        box_shape="truncated octahedral",
        clearance="14.0 angstroms",
        anion="Cl-",
        n_anions="neutralize",
        cation="Na+",
        n_cations="neutralize",
        ionic_strength="0.0 molar",
        water_model="TIP3P",
        engine="OpenMM",
        to_form=None,
        verbose=False,
        random_seed=None,
        skip_digestion=False,
        *,
        return_recorda=False,
    ):
        return self._call(
            "solvate",
            {
                "box_shape": box_shape,
                "clearance": clearance,
                "anion": anion,
                "n_anions": n_anions,
                "cation": cation,
                "n_cations": n_cations,
                "ionic_strength": ionic_strength,
                "water_model": water_model,
                "engine": engine,
                "to_form": to_form,
                "verbose": verbose,
                "random_seed": random_seed,
                "skip_digestion": skip_digestion,
                "return_recorda": return_recorda,
            },
        )

    @_independent_build_documentation("add_ions")
    @signal(tags=["addon", "build", "preparation"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def add_ions(
        self,
        anion="Cl-",
        n_anions=0,
        cation="Na+",
        n_cations=0,
        ionic_strength="0 molar",
        expected_total_charge=None,
        charge_source="formal_charge",
        min_solute_distance="0.5 nm",
        min_ion_distance="0.5 nm",
        random_seed=None,
        max_attempts=10,
        to_form="molsysmt.MolSys",
        return_report=False,
        skip_digestion=False,
        *,
        return_recorda=False,
    ):
        return self._call(
            "add_ions",
            {
                "anion": anion,
                "n_anions": n_anions,
                "cation": cation,
                "n_cations": n_cations,
                "ionic_strength": ionic_strength,
                "expected_total_charge": expected_total_charge,
                "charge_source": charge_source,
                "min_solute_distance": min_solute_distance,
                "min_ion_distance": min_ion_distance,
                "random_seed": random_seed,
                "max_attempts": max_attempts,
                "to_form": to_form,
                "return_report": return_report,
                "skip_digestion": skip_digestion,
                "return_recorda": return_recorda,
            },
        )

    @_native_documentation("assess_protonation", module="build")
    @signal(tags=["addon", "build", "read"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def assess_protonation(self, pH=7.4, engine="MolSysMT", skip_digestion=False):
        return self._call(
            "assess_protonation",
            {"pH": pH, "engine": engine, "skip_digestion": skip_digestion},
        )

    @_protonation_edit_documentation
    @signal(tags=["addon", "build", "preparation"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def reconcile_protonation(
        self,
        pH=7.4,
        engine="MolSysMT",
        in_place=False,
        skip_digestion=False,
        *,
        update_view=True,
    ):
        return _run_reconcile_protonation(
            self._owner,
            {
                "pH": pH,
                "engine": engine,
                "in_place": in_place,
                "skip_digestion": skip_digestion,
            },
            update_view,
        )

    @_bond_edit_documentation
    @signal(tags=["addon", "build", "edit"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def add_missing_bonds(
        self,
        max_bond_length="2 angstroms",
        selection="all",
        structure_index=0,
        syntax="MolSysMT",
        engine="MolSysMT",
        in_place=False,
        skip_digestion=False,
        *,
        update_view=True,
    ):
        return _run_add_missing_bonds(
            self._owner,
            {
                "max_bond_length": max_bond_length,
                "selection": selection,
                "structure_index": structure_index,
                "syntax": syntax,
                "engine": engine,
                "in_place": in_place,
                "skip_digestion": skip_digestion,
            },
            update_view,
        )

    @_alternate_edit_documentation
    @signal(tags=["addon", "build", "edit"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def solve_atoms_with_alternate_location(
        self,
        selection="all",
        structure_indices="all",
        location_id="occupancy",
        syntax="MolSysMT",
        *,
        skip_digestion=False,
        update_view=True,
    ):
        return _run_alternate_locations(
            self._owner,
            {
                "selection": selection,
                "structure_indices": structure_indices,
                "location_id": location_id,
                "syntax": syntax,
                "skip_digestion": skip_digestion,
            },
            update_view,
        )
