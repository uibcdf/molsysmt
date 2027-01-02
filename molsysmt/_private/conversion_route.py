"""Resolve single-source conversion targets without loading converters."""

_MOLSYS = "molsysmt.MolSys"


def is_mdtraj_gro_pair(source, target):
    """Recognize an explicit MDTraj topology paired with a GRO reader."""
    return (
        target == _MOLSYS
        and isinstance(source, (list, tuple))
        and sorted(source) == ["mdtraj.GroTrajectoryFile", "mdtraj.Topology"]
    )


def mdtraj_native_inventory(source, target):
    """Identify MDTraj inventories projected onto native group and bond fields."""
    return target in {_MOLSYS, "molsysmt.Topology", "file:h5msm"} and source in (
        "mdtraj.Topology",
        "mdtraj.Trajectory",
        "mdtraj.GroTrajectoryFile",
        "mdtraj.PDBTrajectoryFile",
        "mdtraj.HDF5TrajectoryFile",
        "file:h5",
    )


def mdtraj_reader_projection(source, target):
    """Identify projections with an inventory or structural loss check."""
    if isinstance(source, (list, tuple)):
        return is_mdtraj_gro_pair(source, target)
    if mdtraj_native_inventory(source, target):
        return True
    if source in ("mdtraj.Topology", "mdtraj.Trajectory") and target in (
        "openmm.Topology",
        "openmm.Modeller",
        "parmed.Structure",
    ):
        return True
    return source in {
        "mdtraj.GroTrajectoryFile",
        "mdtraj.PDBTrajectoryFile",
        "file:h5",
        "mdtraj.HDF5TrajectoryFile",
    } and target in {
        "mdtraj.Topology",
        "openmm.Topology",
        "molsysmt.Structures",
    }


def canonical_target_form(to_form):
    """Identify the destination independently of the source and its adapters."""
    from molsysmt._private.h5msm import has_h5msm_path
    from molsysmt.form import _dict_modules

    if to_form in _dict_modules:
        return to_form
    # Match the writer without opening a pre-existing destination as an input.
    if has_h5msm_path(to_form):
        return "file:h5msm"
    from molsysmt.basic import get_form

    return get_form(to_form)


def h5msm_input_form(source):
    """Choose the native domain supplied to the modular writer."""
    from molsysmt.form import _dict_modules

    if not isinstance(source, str):
        return _MOLSYS
    if source in {"molsysmt.MolecularMechanics", "molsysmt.MolecularMechanicsDict"}:
        return "molsysmt.MolecularMechanics"
    routes = _dict_modules[source]._convert_to
    for domain in ("molsysmt.Structures", "molsysmt.ChemicalStates"):
        if source == domain or (_MOLSYS not in routes and domain in routes):
            return domain
    return _MOLSYS


def missing_psf_assignments(source, target):
    """An inventory alone cannot supply the working columns of a typed PSF."""
    if target == "file:psf" and source in {"molsysmt.Topology", "openmm.Topology"}:
        return ("partial_charge", "atom_ff_type")
    return ()


def missing_conversion_inputs(source, target, options):
    """Identify unmet requirements shared by preflight and single-source execution."""
    if source == "file:mdcrd" and target in {
        "molsysmt.MDCRDFileHandler",
        "molsysmt.Structures",
    }:
        missing = tuple(
            name for name in ("n_atoms", "box_shape") if options.get(name) is None
        )
        if missing:
            return (
                "structures",
                missing,
                "An AMBER MDCRD does not declare its layout. Supply n_atoms and "
                "box_shape='none' or 'orthorhombic' from the simulation input.",
            )
    if source == "mdtraj.Topology" and target in {
        "file:top",
        "parmed.GromacsTopologyFile",
    }:
        return (
            "molecular_mechanics",
            ("atom_ff_type", "partial_charge", "force_field_parameters"),
            "MDTraj Topology has no force-field parameters. Supply a parameterized "
            "ParmEd Structure or GROMACS topology.",
        )
    if (
        source == "mdtraj.Topology"
        and target == "openmm.Modeller"
        and options.get("coordinates") is None
    ):
        return (
            "structures",
            ("coordinates",),
            "Supply coordinates alongside the MDTraj topology to construct openmm.Modeller.",
        )
    if (
        source == "openmm.Topology"
        and target
        in {
            "openmm.PDBFile",
            "file:pdb",
            "string:pdb_text",
            "openmm.Modeller",
            "openmm.Simulation",
        }
        and options.get("coordinates") is None
    ):
        return (
            "structures",
            ("coordinates",),
            f"Supply coordinates alongside the OpenMM topology to construct {target}.",
        )
    return None


def conversion_targets(source, target):
    """Return the ordered destinations for a single source, without running a leg."""
    from molsysmt.form import _dict_modules

    if target == "file:h5msm":
        domain = h5msm_input_form(source)
        return (target,) if domain == source else (domain, target)
    routes = _dict_modules[source]._convert_to
    if target in routes:
        return (target,)
    if source == "mdtraj.Topology" and target == "openmm.Modeller":
        return ("openmm.Topology", target)
    if target in {_MOLSYS, "molsysmt.Structures"}:
        # Each reader consumes the source selection once. The resident second
        # leg receives both full axes, including repeated positions.
        if source in {"file:xyz", "file:xyznpy"}:
            return ("XYZ", target)
    if source == "molsysmt.MDCRDFileHandler" and target == _MOLSYS:
        return ("molsysmt.Structures", _MOLSYS)
    if source == _MOLSYS and target == "molsysmt.StructuresDict":
        return ("molsysmt.Structures", target)
    if missing_psf_assignments(source, target):
        return ()
    if _MOLSYS in routes and target in _dict_modules[_MOLSYS]._convert_to:
        return (_MOLSYS, target)
    return ()


def selection_structures(source, structure_indices, options):
    """Separate the source selection axis from an opted-in OpenFF position set."""
    if source == "openff.Topology" and options.get("use_first_conformers") is True:
        # A multi-molecule source has no default common conformer. Repetition
        # of the requested pose applies to the output, after atom selection.
        return "all"
    return structure_indices


OPENMM_INVENTORIES = frozenset(
    {"openmm.Topology", "openmm.Modeller", "openmm.Simulation", "pdbfixer.PDBFixer"}
)


def select_for_conversion(
    item, source, element, selection, structure_indices, syntax, options
):
    """Resolve the selection on the export inventory with its bond policy."""
    from molsysmt._private.variables import is_iterable_of_integers
    from molsysmt.basic import select

    entry = source in {"string:pdb_id", "string:alphafold_id"}
    positions = (
        entry
        and element == "atom"
        and syntax == "MolSysMT"
        and is_iterable_of_integers(selection)
    )
    container = "mmcif.PdbxContainers.DataContainer"
    declared_only = options.get("get_missing_bonds") is False and (
        entry
        or source in {container, "file:cif", "file:cif.gz", "file:bcif", "file:bcif.gz"}
    )
    rows = selection_structures(source, structure_indices, options)
    if (
        options.get("get_missing_bonds") is False
        and syntax == "MolSysMT"
        and isinstance(selection, str)
        and source in OPENMM_INVENTORIES
    ):
        from molsysmt._recorda import projected_conversion_facts
        from molsysmt.form.openmm_Topology._declared import declared_openmm_inventory

        # Keep the unfiltered selection probe out of the conversion receipt.
        with projected_conversion_facts():
            native = declared_openmm_inventory(item, source, selection)
        if native is not None:
            item = native
    if positions or declared_only:
        from molsysmt.form import _dict_modules, load_converter
        from molsysmt.form.mmcif_PdbxContainers_DataContainer._model_axis import (
            project_ensemble,
            unreduced_atom_count,
        )

        document = item
        if source != container:
            module = _dict_modules[source]
            reader = load_converter(module, module._convert_to[container])
            reader_options = {"copy_if_all": False} if entry else {}
            document = reader(item, skip_digestion=True, **reader_options)

        # A simple entry needs only a bounds check before the actual export.
        if positions and (count := unreduced_atom_count(document)) is not None:
            from molsysmt.basic._index_validation import validate_element_indices

            return validate_element_indices(
                item,
                selection,
                element,
                "selection",
                "molsysmt.select",
                count_getter=lambda _: count,
            )

        # A graph-dependent selection must not invoke the default reader.
        if declared_only:
            item = project_ensemble(
                document, structure_indices=structure_indices, get_missing_bonds=False
            )
            rows = "all"

    return select(
        item,
        element=element,
        selection=selection,
        structure_indices=rows,
        syntax=syntax,
        skip_digestion=True,
    )
