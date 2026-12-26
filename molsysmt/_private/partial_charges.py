"""Implementing bounded named charge models and native assignment bookkeeping."""

import hashlib
from copy import deepcopy

import numpy as np
import pandas as pd
from depdigest import dep_digest

from molsysmt._private.scientific_citations import ARTICLES
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError

_CALLER = "molsysmt.physchem.get_partial_charges"
_TOLERANCE = 1e-6
_ELEMENTS = {"H", "C", "N", "O", "F", "P", "S", "Cl", "Br", "I"}
_REFERENCE = dict(
    id="doi:" + ARTICLES["gasteiger_marsili"]["doi"],
    type="article",
    **ARTICLES["gasteiger_marsili"],
)


def _fail(reason):
    raise StructuralInconsistencyError(reason=reason, caller=_CALLER)


def _charge_value(value, *, caller=_CALLER):
    """Normalize a declared scalar charge, never an unlabelled floating value."""
    from molsysmt import pyunitwizard as puw
    from molsysmt._private.argdigest.argument._quantity_parsing import charge_magnitude

    if value is None:
        return None
    try:
        if isinstance(value, (int, np.integer)) and not isinstance(
            value, (bool, np.bool_)
        ):
            return float(value)
        if not puw.is_quantity(value):
            raise ValueError("A charge quantity or an integer is required.")
        number = np.asarray(charge_magnitude(value))
        if (
            number.shape != ()
            or number.dtype.kind not in "iuf"
            or not np.isfinite(float(number))
        ):
            raise ValueError("A finite scalar charge is required.")
        return float(number)
    except (TypeError, ValueError, OverflowError) as error:
        raise ArgumentError(
            "expected_total_charge",
            value=value,
            caller=caller,
            message="Supply a finite scalar charge quantity or an integer in elementary-charge units.",
        ) from error


def formal_charge_inventory(state, n_atoms):
    """Return a total only when every atom of the chosen state is assigned."""
    formal = state.atom_attributes.get("formal_charge")
    present = 0 if formal is None else int(formal.count())
    if formal is None or len(formal) != n_atoms or present != n_atoms:
        return None, present
    return float(formal.sum()), present


def _total(state, n_atoms, expected):
    formal_total, _ = formal_charge_inventory(state, n_atoms)
    known = formal_total is not None
    declared = _charge_value(expected)
    if declared is not None and known and abs(declared - formal_total) > _TOLERANCE:
        _fail(
            "Declared total charge conflicts with the complete formal-charge inventory."
        )
    if declared is None and not known:
        _fail(
            "Total charge is unknown: provide expected_total_charge or complete formal charges."
        )
    return (
        formal_total if declared is None else declared,
        "formal_charge_inventory" if declared is None else "caller_declaration",
    )


def _state_view(source, states, state_index):
    from molsysmt.chemical_states._chemical_graph import detached_chemical_graph_view

    return detached_chemical_graph_view(source, states, state_index, _CALLER)


@dep_digest("rdkit")
def _gasteiger(view):
    from rdkit import rdBase
    from rdkit.Chem import rdPartialCharges

    from molsysmt.basic import convert
    from molsysmt.physchem import get_chemical_readiness

    # The detached graph contains the selected source state at local index zero.
    readiness = get_chemical_readiness(view, chemical_state=0)
    for name in (
        "atom_type",
        "formal_charge",
        "n_unpaired_electrons",
    ):
        if readiness["fields"][name]["status"] != "present":
            _fail(
                f"Gasteiger-Marsili requires explicit supported {name} on every atom."
            )
    if not view.topology.atoms["atom_type"].isin(_ELEMENTS).all():
        _fail(
            "Gasteiger-Marsili supports closed-shell organic elements H/C/N/O/F/P/S/Cl/Br/I; no metals or element substitutions."
        )
    state = view.chemical_states._states[0]
    if state.atom_attributes["n_unpaired_electrons"].ne(0).any():
        _fail(
            "Gasteiger-Marsili does not support radical states in this bounded route."
        )
    if len(state.bonds) and (
        not state.bonds["bond_type"].eq("covalent").all()
        or not (
            state.bonds["bond_order"].isin([1, 2, 3])
            | state.bonds.get(
                "is_aromatic", pd.Series(False, index=state.bonds.index)
            ).fillna(False)
        ).all()
    ):
        _fail("Gasteiger-Marsili requires supported explicit covalent bond orders.")
    for name in ("n_implicit_hydrogens", "n_explicit_hydrogens"):
        counts = state.atom_attributes.get(name)
        if counts is not None and counts.fillna(0).ne(0).any():
            _fail(
                "Gasteiger-Marsili requires all declared hydrogens as indexed atoms; add fixed-state hydrogens explicitly first."
            )
    try:
        molecule = convert(view, to_form="rdkit.Mol")
        if any(
            atom.GetNumImplicitHs() or atom.GetNumExplicitHs()
            for atom in molecule.GetAtoms()
        ):
            _fail(
                "Gasteiger-Marsili requires explicit indexed hydrogens; provider valence perception found virtual hydrogens."
            )
        if any(atom.GetNumRadicalElectrons() for atom in molecule.GetAtoms()):
            _fail(
                "Provider valence perception found radical chemistry outside this bounded route."
            )
        known_aromatic = state.atom_attributes.get("is_aromatic")
        if known_aromatic is not None and any(
            pd.notna(value) and bool(value) != atom.GetIsAromatic()
            for value, atom in zip(known_aromatic, molecule.GetAtoms())
        ):
            _fail(
                "Provider aromaticity perception conflicts with declared atom aromaticity."
            )
        rdPartialCharges.ComputeGasteigerCharges(
            molecule, nIter=12, throwOnParamFailure=True
        )
        values = []
        for atom in molecule.GetAtoms():
            if not atom.HasProp("_GasteigerCharge") or not atom.HasProp(
                "_GasteigerHCharge"
            ):
                _fail(
                    "Gasteiger-Marsili did not provide complete atom charge coverage."
                )
            if (
                not np.isfinite(atom.GetDoubleProp("_GasteigerHCharge"))
                or abs(atom.GetDoubleProp("_GasteigerHCharge")) > _TOLERANCE
            ):
                _fail(
                    "Unmapped virtual hydrogen charges cannot be silently assigned to heavy atoms."
                )
            values.append(atom.GetDoubleProp("_GasteigerCharge"))
    except StructuralInconsistencyError:
        raise
    except Exception as error:
        _fail(f"Gasteiger-Marsili charge assignment failed: {error}")
    return (
        np.asarray(values, dtype=float),
        {"rdkit": rdBase.rdkitVersion},
        dict(
            iterations=12,
            throw_on_parameter_failure=True,
            chemical_perception="rdkit_sanitization",
            hydrogen_policy="indexed_atoms_only",
        ),
        [deepcopy(_REFERENCE)],
    )


@dep_digest("openmm")
def openmm_base_charges(system, *, caller, indices=None):
    """Read exactly one base charge per requested particle, in elementary charge."""
    from openmm import NonbondedForce, unit

    forces = [
        force for force in system.getForces() if isinstance(force, NonbondedForce)
    ]
    count = system.getNumParticles()
    if len(forces) != 1 or forces[0].getNumParticles() != count:
        raise StructuralInconsistencyError(
            reason="Charge lookup requires one NonbondedForce with one entry per particle.",
            caller=caller,
        )
    force = forces[0]
    axis = range(count) if indices is None else indices
    values = np.fromiter(
        (
            force.getParticleParameters(int(i))[0].value_in_unit(unit.elementary_charge)
            for i in axis
        ),
        dtype=float,
        count=len(axis),
    )
    if not np.all(np.isfinite(values)):
        raise StructuralInconsistencyError(
            reason="NonbondedForce contains a nonfinite base charge on the requested axis.",
            caller=caller,
        )
    return values


@dep_digest("openmm")
def _forcefield(view, forcefield, water_model):
    import openmm
    from openmm import app

    from molsysmt.basic import convert
    from molsysmt.molecular_mechanics import get_engine_forcefield

    try:
        files = get_engine_forcefield(
            forcefield, water_model=water_model, engine="OpenMM"
        )
        topology = convert(view, to_form="openmm.Topology")
        if any(atom.element is None for atom in topology.atoms()):
            _fail(
                "Force-field assignment requires explicit elements on every source atom."
            )
        provider = app.ForceField(*files)
        templates = [
            template.name for template in provider.getMatchingTemplates(topology)
        ]
        system = provider.createSystem(
            topology, nonbondedMethod=app.NoCutoff, constraints=None
        )
        n_atoms = view.get_n_atoms()
        if system.getNumParticles() != n_atoms or any(
            system.isVirtualSite(i) for i in range(n_atoms)
        ):
            _fail(
                "Force-field charges require exactly the source particles. Extra particles or virtual sites are unsupported."
            )
        values = openmm_base_charges(system, caller=_CALLER)
    except StructuralInconsistencyError:
        raise
    except Exception as error:
        _fail(
            f"Force-field template charge assignment failed without repairing the source: {error}"
        )
    references = []
    if forcefield == "AMBER14" and any(
        (name[1:] if len(name) == 4 and name[0] in {"N", "C"} else name)
        in {
            "ALA",
            "ARG",
            "ASN",
            "ASP",
            "CYS",
            "CYX",
            "GLN",
            "GLU",
            "GLY",
            "HID",
            "HIE",
            "HIP",
            "ILE",
            "LEU",
            "LYS",
            "MET",
            "PHE",
            "PRO",
            "SER",
            "THR",
            "TRP",
            "TYR",
            "VAL",
        }
        for name in templates
    ):
        references.append(
            dict(
                id="doi:" + ARTICLES["ff14sb"]["doi"],
                type="article",
                **deepcopy(ARTICLES["ff14sb"]),
                roles=["parameter_set"],
            )
        )
    return (
        values,
        {"openmm": openmm.__version__},
        dict(
            forcefield=forcefield,
            water_model=water_model,
            forcefield_files=list(files),
            matched_residue_templates=templates,
        ),
        references,
    )


def calculate(
    molecular_system,
    method,
    selection,
    structure_indices,
    chemical_state,
    forcefield,
    water_model,
    expected_total_charge,
    syntax,
):
    """Return validated canonical elementary-charge values and their report.

    Public consumers own quantity presentation or native storage. Scientific
    attribution retains the physchem operation as the shared calculation owner.
    """
    from molsysmt import __version__, _ackredit
    from molsysmt._private.scientific_citations import SOFTWARE
    from molsysmt.basic import get_form
    from molsysmt.chemical_states._chemical_graph import (
        chemical_graph_context,
        select_chemical_atoms,
    )

    if method not in {"gasteiger_marsili", "forcefield"}:
        raise ArgumentError("method", value=method, caller=_CALLER)
    if (method == "forcefield" and forcefield is None) or (
        method == "gasteiger_marsili"
        and (forcefield is not None or water_model is not None)
    ):
        raise ArgumentError(
            "forcefield",
            value=forcefield,
            caller=_CALLER,
            message="Specify a named force field only for method='forcefield'.",
        )
    if get_form(molecular_system) == "rdkit.Mol":
        from rdkit import Chem

        molecular_system = Chem.Mol(molecular_system)
    source, states, state, state_index, _, _, selection_structures = (
        chemical_graph_context(
            molecular_system,
            chemical_state,
            structure_indices,
            method == "forcefield",
            _CALLER,
            with_structures=False,
        )
    )
    from molsysmt._private.variables import is_all

    if not states.n_atoms:
        _fail("Charge assignment requires at least one source atom.")
    total, total_source = _total(state, states.n_atoms, expected_total_charge)
    view = _state_view(source, states, state_index)
    # Atom types are chemical element symbols in MolSysMT, not docking labels.
    from molsysmt._private.atom_types import CHEMICAL_ATOM_TYPES

    if not view.topology.atoms["atom_type"].isin(CHEMICAL_ATOM_TYPES).all():
        _fail(
            "Charge assignment requires explicit chemical element symbols, not guessed atom names or force-field types."
        )
    values, software, parameters, references = (
        _gasteiger(view)
        if method == "gasteiger_marsili"
        else _forcefield(view, forcefield, water_model)
    )
    if values.shape != (states.n_atoms,) or not np.isfinite(values).all():
        _fail("The charge model did not provide finite complete atom-aligned coverage.")
    observed = float(np.sum(values, dtype=np.float64))
    if abs(observed - total) > _TOLERANCE:
        _fail(
            f"Partial charges sum to {observed:.12g} e; expected {total:.12g} e (tolerance {_TOLERANCE:g} e). No renormalization was applied."
        )
    # Rich selections need the original structural domain. In particular the
    # H5MSM chemistry-only context deliberately did not load coordinates.
    rich_selection = isinstance(selection, str) and not is_all(selection)
    indices = select_chemical_atoms(
        molecular_system if rich_selection else source,
        states,
        state_index,
        selection,
        structure_indices if rich_selection else selection_structures,
        syntax,
        reference_request=chemical_state in (None, "reference"),
    )
    software = {"molsysmt": __version__, **software}
    items = [
        dict(reference, roles=reference.get("roles", ["scientific_criterion"]))
        for reference in references
    ]
    items.extend(
        dict(
            id=f"software:{name}:{version}",
            type="software",
            **deepcopy(SOFTWARE.get(name, dict(title=name))),
            version=version,
            roles=["executed_software"],
        )
        for name, version in software.items()
    )
    report = dict(
        schema="molsysmt.partial_charge_assignment@1",
        method=method,
        engine="RDKit" if method == "gasteiger_marsili" else "OpenMM",
        chemical_state_index=state_index,
        chemical_state_id=state.state_id,
        n_atoms=states.n_atoms,
        atom_indices=indices.copy(),
        coverage="complete",
        evaluated_atom_indices=np.arange(states.n_atoms, dtype=np.int64),
        evidence="calculated_from_declared_graph"
        if method == "gasteiger_marsili"
        else "matched_forcefield_templates",
        parameters=parameters,
        software=software,
        references=references,
        charge_unit="elementary_charge",
        expected_total_charge=total,
        total_charge_source=total_source,
        total_charge=observed,
        total_charge_tolerance=_TOLERANCE,
        attribution=dict(
            schema="molsysmt.scientific_attribution@1", target=_CALLER, items=items
        ),
    )
    with _ackredit.scope(_CALLER) as provider:
        _ackredit.credit(provider, items, _CALLER)
    return {"partial_charge": values[indices], "report": report}


def _digest(source, state_index, method):
    from molsysmt.chemical_states._chemical_graph import chemical_graph_digest

    return chemical_graph_digest(
        source, state_index, include_template_names=method == "forcefield"
    )


def _values_digest(values):
    return hashlib.sha256(np.asarray(values, dtype="<f8").tobytes()).hexdigest()


def bind_assignment(source, report):
    result = deepcopy(report)
    result.update(
        status="assigned",
        atom_source_indices=np.arange(source.get_n_atoms(), dtype=np.int64),
        chemical_digest=_digest(
            source, report["chemical_state_index"], report["method"]
        ),
        values_digest=_values_digest(source.molecular_mechanics.partial_charge),
    )
    return result


def _require_assignment_report(source, report, *, projecting=False):
    """Refuse unrecognized evidence before interpreting or remapping fields."""
    required = {
        "chemical_state_index",
        "method",
        "status",
        "chemical_digest",
        "values_digest",
    }
    if (
        not isinstance(report, dict)
        or report.get("schema") != "molsysmt.partial_charge_assignment@1"
        or not required <= report.keys()
    ):
        _fail(
            "Stored partial-charge assignment report has an unsupported or incomplete schema; preserve it as evidence or explicitly recalculate the assignment."
        )
    if any(
        not isinstance(report[name], str) or not report[name]
        for name in required - {"chemical_state_index"}
    ):
        _fail("Stored partial-charge assignment report has invalid scalar fields.")
    index = report["chemical_state_index"]
    if (
        isinstance(index, (bool, np.bool_))
        or not isinstance(index, (int, np.integer))
        or index < 0
    ):
        _fail(
            "Stored partial-charge assignment report has an invalid chemical-state index."
        )
    if projecting:
        mapping = report.get("atom_source_indices")
        if (
            not isinstance(mapping, np.ndarray)
            or mapping.dtype.kind not in "iu"
            or mapping.shape != (source.get_n_atoms(),)
        ):
            _fail(
                "Stored partial-charge assignment report has no supported atom correspondence for projection."
            )


def validate_assignment(source):
    """Reject stale provenance while retaining legacy explicitly provided charges."""
    report = getattr(source.molecular_mechanics, "partial_charge_assignment", None)
    if report is None:
        return
    _require_assignment_report(source, report)
    index = report["chemical_state_index"]
    if (
        source.topology is None
        or source.chemical_states is None
        or index >= source.chemical_states.n_chemical_states
        or report.get("status") == "stale"
        or _digest(source, index, report["method"]) != report["chemical_digest"]
        or _values_digest(source.molecular_mechanics.partial_charge)
        != report["values_digest"]
    ):
        _fail(
            "Stored partial charges no longer match their bound chemistry or values; explicitly recalculate or replace the assignment."
        )
    if source.structures is not None and source.structures.n_structures:
        associated = source._get_structure_chemical_state_indices(resolved=True)
        if np.any(pd.isna(associated)) or np.any(
            np.asarray(associated, dtype=int) != index
        ):
            _fail(
                "Stored partial charges do not match the chemical state associated with the output structures."
            )


def project_assignment(source, output, indices):
    """Keep original provenance and atom correspondence through native extraction."""
    report = getattr(source.molecular_mechanics, "partial_charge_assignment", None)
    if report is None:
        return
    from molsysmt._private.variables import is_all

    if is_all(indices):
        return
    _require_assignment_report(source, report, projecting=True)
    projected = deepcopy(report)
    indices = np.asarray(indices, dtype=np.int64)
    try:
        validate_assignment(source)
    except StructuralInconsistencyError:
        projected["status"] = "stale"
    else:
        projected.update(
            status="projected",
            chemical_digest=_digest(
                output, projected["chemical_state_index"], projected["method"]
            ),
            values_digest=_values_digest(output.molecular_mechanics.partial_charge),
        )
    projected["atom_source_indices"] = report["atom_source_indices"][indices].copy()
    # Original full-system totals/coverage stay in the original report. These
    # fields explicitly describe the retained projection, without renormalization.
    projected["retained_total_charge"] = float(
        np.sum(np.asarray(output.molecular_mechanics.partial_charge, dtype=float))
    )
    output.molecular_mechanics.partial_charge_assignment = projected
