import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.scientific_citations import ARTICLES
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)

# Fallback radii in Angstroms
_PROTOR_FALLBACK_RADII = {
    "C": 1.88,
    "N": 1.64,
    "O": 1.42,
    "S": 1.77,
    # Neutral dummy / placeholder elements (atoms named DUM or X); no excluded volume.
    "Du": 0.0,
    "X": 0.0,
}

# Radii mapped by type in Angstroms
_PROTOR_RADII_BY_TYPE = {
    "C3H0": 1.61,
    "C3H1": 1.76,
    "C4H1": 1.88,
    "C4H2": 1.88,
    "C4H3": 1.88,
    "N3H0": 1.64,
    "N3H1": 1.64,
    "N3H2": 1.64,
    "N4H3": 1.64,
    "O1H0": 1.42,
    "O2H1": 1.46,
    "S2H0": 1.77,
    "S2H1": 1.77,
}

# Backbone atom types map
_PROTOR_PROTEIN_BACKBONE_TYPES = {
    "N": "N3H1",
    "CA": "C4H1",
    "C": "C3H0",
    "O": "O1H0",
    "OXT": "O2H1",
}

# Residue name aliases (for variant protonation states)
_PROTOR_RESIDUE_NAME_ALIASES = {
    "HSD": "HID",
    "HSE": "HIE",
    "HSP": "HIP",
}

# Standard and variant residue specific heavy atom ProtOr types
_PROTOR_PROTEIN_HEAVY_ATOM_TYPES = {
    "ALA": {"N": "N3H1", "CA": "C4H1", "C": "C3H0", "O": "O1H0", "CB": "C4H3"},
    "ARG": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H2",
        "CG": "C4H2",
        "CD": "C4H2",
        "NE": "N3H1",
        "CZ": "C3H0",
        "NH1": "N3H2",
        "NH2": "N3H2",
    },
    "ASN": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H2",
        "CG": "C3H0",
        "OD1": "O1H0",
        "ND2": "N3H2",
    },
    "ASP": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H2",
        "CG": "C3H0",
        "OD1": "O1H0",
        "OD2": "O1H0",
    },
    "ASH": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H2",
        "CG": "C3H0",
        "OD1": "O1H0",
        "OD2": "O2H1",
    },
    "CYS": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H2",
        "SG": "S2H1",
    },
    "CYX": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H2",
        "SG": "S2H0",
    },
    "GLN": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H2",
        "CG": "C4H2",
        "CD": "C3H0",
        "OE1": "O1H0",
        "NE2": "N3H2",
    },
    "GLU": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H2",
        "CG": "C4H2",
        "CD": "C3H0",
        "OE1": "O1H0",
        "OE2": "O1H0",
    },
    "GLH": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H2",
        "CG": "C4H2",
        "CD": "C3H0",
        "OE1": "O1H0",
        "OE2": "O2H1",
    },
    "GLY": {"N": "N3H1", "CA": "C4H2", "C": "C3H0", "O": "O1H0"},
    "HIS": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H2",
        "CG": "C3H0",
        "ND1": "N3H0",
        "CD2": "C3H1",
        "CE1": "C3H1",
        "NE2": "N3H0",
    },
    "HID": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H2",
        "CG": "C3H0",
        "ND1": "N3H1",
        "CD2": "C3H1",
        "CE1": "C3H1",
        "NE2": "N3H0",
    },
    "HIE": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H2",
        "CG": "C3H0",
        "ND1": "N3H0",
        "CD2": "C3H1",
        "CE1": "C3H1",
        "NE2": "N3H1",
    },
    "HIP": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H2",
        "CG": "C3H0",
        "ND1": "N3H1",
        "CD2": "C3H1",
        "CE1": "C3H1",
        "NE2": "N3H1",
    },
    "ILE": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H1",
        "CG1": "C4H2",
        "CG2": "C4H3",
        "CD1": "C4H3",
    },
    "LEU": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H2",
        "CG": "C4H1",
        "CD1": "C4H3",
        "CD2": "C4H3",
    },
    "LYS": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H2",
        "CG": "C4H2",
        "CD": "C4H2",
        "CE": "C4H2",
        "NZ": "N4H3",
    },
    "LYN": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H2",
        "CG": "C4H2",
        "CD": "C4H2",
        "CE": "C4H2",
        "NZ": "N3H2",
    },
    "MET": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H2",
        "CG": "C4H2",
        "SD": "S2H0",
        "CE": "C4H3",
    },
    "PHE": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H2",
        "CG": "C3H0",
        "CD1": "C3H1",
        "CD2": "C3H1",
        "CE1": "C3H1",
        "CE2": "C3H1",
        "CZ": "C3H1",
    },
    "PRO": {
        "N": "N3H0",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H2",
        "CG": "C4H2",
        "CD": "C4H2",
    },
    "SER": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H2",
        "OG": "O2H1",
    },
    "THR": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H1",
        "OG1": "O2H1",
        "CG2": "C4H3",
    },
    "TRP": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H2",
        "CG": "C3H0",
        "CD1": "C3H1",
        "CD2": "C3H0",
        "NE1": "N3H1",
        "CE2": "C3H0",
        "CE3": "C3H1",
        "CZ2": "C3H1",
        "CZ3": "C3H1",
        "CH2": "C3H1",
    },
    "TYR": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H2",
        "CG": "C3H0",
        "CD1": "C3H1",
        "CD2": "C3H1",
        "CE1": "C3H1",
        "CE2": "C3H1",
        "CZ": "C3H0",
        "OH": "O2H1",
    },
    "VAL": {
        "N": "N3H1",
        "CA": "C4H1",
        "C": "C3H0",
        "O": "O1H0",
        "CB": "C4H1",
        "CG1": "C4H3",
        "CG2": "C4H3",
    },
}


_CAP_TYPES = {
    "ACE": {"CH3": "C4H3", "C": "C3H0", "O": "O1H0"},
    "NME": {"N": "N3H1", "C": "C4H3", "CH3": "C4H3"},
}
_HYDROGEN = {"H", "D", "T"}
_CALLER = "molsysmt.physchem.get_protor_vdw_radius"
_DOI = ARTICLES["tsai_1999"]["doi"]


def _infer_protor_type_for_atom(group, name, element, n_bonds):
    """Match the group and element before interpreting a protein atom name."""
    if element in _HYDROGEN:
        return None, "ignored"
    group = _PROTOR_RESIDUE_NAME_ALIASES.get(group, group)
    template = _PROTOR_PROTEIN_HEAVY_ATOM_TYPES.get(group)
    if template is not None:
        kind = template.get(name)
        if name == "OXT":
            kind = _PROTOR_PROTEIN_BACKBONE_TYPES[name]
        if kind and kind[0] == element:
            return kind, (
                "protein_backbone"
                if name in _PROTOR_PROTEIN_BACKBONE_TYPES
                else "protein_heavy"
            )
    cap = _CAP_TYPES.get(group, {}).get(name)
    if cap and cap[0] == element:
        return cap, "terminal_cap"
    if element == "S" and n_bonds is not None:
        return ("S2H1" if n_bonds <= 1 else "S2H0"), "sulfur_connectivity"
    return None, "element_fallback"


def _assign(molecular_system, selection, syntax, chemical_state):
    """Resolve the selected rows once, including absent label columns."""
    from molsysmt.basic import get

    indices, groups, names, elements, neighbors = get(
        molecular_system,
        element="atom",
        selection=selection,
        syntax=syntax,
        chemical_state=chemical_state,
        atom_index=True,
        group_name=True,
        atom_name=True,
        atom_type=True,
        bonded_atoms=True,
    )
    size = len(indices)
    types = np.empty(size, dtype=object)
    rules = np.empty(size, dtype=object)
    all_elements = None
    symbols = []
    for pos in range(size):
        group = str(groups[pos]).strip().upper() if groups is not None else ""
        name = str(names[pos]).strip().upper() if names is not None else ""
        element = (
            str(elements[pos]).strip().capitalize() if elements is not None else ""
        )
        symbols.append(element)
        degree = None
        if element == "S" and neighbors is not None and neighbors[pos] is not None:
            if all_elements is None:
                all_elements = get(molecular_system, element="atom", atom_type=True)
            degree = sum(
                str(all_elements[i]).strip().upper() not in _HYDROGEN
                for i in neighbors[pos]
            )
        types[pos], rules[pos] = _infer_protor_type_for_atom(
            group, name, element, degree
        )
    return indices, symbols, types, rules


def _radii(symbols, types, rules):
    from molsysmt.physchem.atoms.radius import vdw

    values = np.empty(len(symbols), dtype=float)
    sources = []
    for i, (element, kind, rule) in enumerate(zip(symbols, types, rules, strict=True)):
        if kind is not None:
            values[i] = _PROTOR_RADII_BY_TYPE[kind] / 10.0
            source = "inferred" if rule == "sulfur_connectivity" else "typed"
        elif element in _HYDROGEN:
            values[i] = vdw["H"]
            source = "explicit_hydrogen"
        elif element in _PROTOR_FALLBACK_RADII:
            values[i] = _PROTOR_FALLBACK_RADII[element] / 10.0
            source = "element_fallback" if values[i] > 0 else "placeholder"
        elif vdw.get(element) is not None:
            values[i] = vdw[element]
            source = "vdw_fallback"
        else:
            # Preserve the historical radius-only return. This is not a measured radius.
            values[i] = 0.18
            source = "unsupported"
        sources.append(source)
    return values, sources


def _credit(caller):
    from molsysmt import _ackredit

    item = dict(
        id="tsai_1999",
        type="article",
        **ARTICLES["tsai_1999"],
        roles=["reference_scale"],
    )
    with _ackredit.scope(caller) as provider:
        _ackredit.credit(provider, [item], caller, contextual=True)


def _state_index(system, state):
    """Identify the effective state when the owner exposes it."""
    if isinstance(state, (int, np.integer)):
        return int(state)
    from molsysmt.native import MolSys

    if isinstance(system, MolSys) and system.chemical_states is not None:
        if state == "structure":
            return int(system._resolve_structure_chemical_state_index("all"))
        index = system.chemical_states.reference_chemical_state_index
        return None if index is None else int(index)
    return None


def _radius_report(indices, values, types, rules, sources, state, state_index):
    """Keep the full axis with the result and a bounded receipt in Recorda."""
    import json
    from collections import Counter
    from hashlib import sha256

    rows = dict(
        atom_indices=[int(i) for i in indices],
        radii_nm=values.tolist(),
        protor_types=types.tolist(),
        typing_provenance=rules.tolist(),
        radius_sources=sources,
    )
    digest = sha256(
        json.dumps(rows, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()
    counts = dict(Counter(sources))
    summary = dict(
        schema="molsysmt.protor_radii/1",
        definition="protor",
        length_unit="nm",
        chemical_state=int(state) if isinstance(state, (int, np.integer)) else state,
        chemical_state_index=state_index,
        n_atoms=len(indices),
        source_counts=counts,
        assignment_sha256=digest,
        reference_doi=_DOI if any(types) else None,
    )
    if captures_outputs():
        record_selection("protor_axis", atom_indices=rows["atom_indices"])
        record_execution(
            "protor_radii",
            **summary,
            examples={name: col[:8] for name, col in rows.items()},
        )
    return {**summary, **rows}


@recorded_call("molsysmt.physchem.get_protor_atom_type", "physchem")
@arg_digest()
def get_protor_atom_type(
    molecular_system,
    selection="all",
    syntax="MolSysMT",
    skip_digestion=False,
    *,
    chemical_state="reference",
    return_recorda=False,
):
    """
    Determining the ProtOr atom type for selected atoms.

    Assigns implicit-hydrogen-aware ProtOr atom types to protein heavy atoms
    based on residue identities, atom labels, and connectivity.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    selection : str, list, tuple, or numpy.ndarray, default='all'
        Selection string or boolean/integer array specifying elements.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    chemical_state : int or str, default='reference'
        Chemical state for the connectivity used in sulfur inference.
    return_recorda : bool, default=False
        Return the result together with its Recorda operation view.

    Returns
    -------
    tuple
        The first array contains the assigned ProtOr types (str or None).
        The second array contains the rule provenance/matching category (str).
        Both arrays have shape ``(n_atoms,)``. Recorda wraps the pair if requested.


    Notes
    -----
    Requested selection syntax is retained through typing and radius lookup.
    Explicit atom indices keep their order and repetitions.

    Types are assigned to standard amino acids and their common variants, and
    terminal caps. An unknown group cannot match a backbone by name alone.
    The rules distinguish protein sites, terminal caps, sulfur connectivity,
    element fallback and ignored explicit hydrogen isotopes.

    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.build.build_peptide("AlaGlySer")
    >>> types, rules = msm.physchem.get_protor_atom_type(
    ...     molsys, selection='atom_name == "CB"')
    >>> types.tolist()
    ['C4H3', 'C4H2']
    >>> rules.tolist()
    ['protein_heavy', 'protein_heavy']

    .. versionadded:: 1.0.0
    """
    indices, _, types, rules = _assign(
        molecular_system, selection, syntax, chemical_state
    )
    if any(types):
        _credit("molsysmt.physchem.get_protor_atom_type")
    if captures_outputs():
        from collections import Counter

        record_selection("protor_axis", atom_indices=indices)
        record_execution(
            "protor_typing",
            definition="protor",
            chemical_state=chemical_state,
            chemical_state_index=_state_index(molecular_system, chemical_state),
            n_atoms=len(indices),
            rule_counts=dict(Counter(rules)),
            reference_doi=_DOI if any(types) else None,
            protor_types=types[:8].tolist(),
            typing_provenance=rules[:8].tolist(),
        )
    return types, rules


@recorded_call(_CALLER, "physchem")
@arg_digest()
def get_protor_vdw_radius(
    molecular_system,
    selection="all",
    syntax="MolSysMT",
    skip_digestion=False,
    *,
    chemical_state="reference",
    return_report=False,
    return_recorda=False,
):
    """Calculating ProtOr radii and optionally reporting each assignment.

    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    selection : str, list, tuple, or numpy.ndarray, default='all'
        Atoms to type, retaining order and repetitions of explicit indices.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate ``selection``.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    chemical_state : int or str, default='reference'
        Chemical state for the connectivity used in sulfur inference.
    return_report : bool, default=False
        Include aligned atom indices, radii in nm, types, typing rules and sources.
    return_recorda : bool, default=False
        Return the result together with its Recorda operation view.

    Returns
    -------
    quantity, dict or tuple
        A length quantity in nm with one entry per selected atom. With a
        report, the dictionary has keys ``radii`` (the same quantity) and
        ``report`` (JSON-compatible details). Recorda wraps either result.

    Notes
    -----
    The ProtOr types represent heavy atoms with implicit hydrogens. Explicit
    hydrogen rows are untyped and retain a separate elemental radius. The
    source distinguishes template assignments, sulfur inference, elemental
    approximations and placeholders. Unsupported elements keep the historical
    0.18 nm default in this lookup. The steric screen leaves them unassessed.

    See Also
    --------
    molsysmt.physchem.get_protor_atom_type : Return the types and typing rules.
    molsysmt.structure.get_steric_overlaps : Compare heavy atoms using these radii.

    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.build.build_peptide("AceAlaNme")
    >>> result = msm.physchem.get_protor_vdw_radius(
    ...     molsys, selection=[8, 14, 8], return_report=True)
    >>> result["report"]["protor_types"]
    ['C4H1', 'C3H0', 'C4H1']

    .. admonition:: User guide

       See :ref:`Tutorial_Get_atomic_radius` for coverage and provenance.

    .. versionadded:: 1.0.0
    """
    return _evaluate_radii(
        molecular_system, selection, syntax, chemical_state, return_report, _CALLER
    )


def _evaluate_radii(
    molecular_system, selection, syntax, chemical_state, return_report, caller
):
    indices, symbols, types, rules = _assign(
        molecular_system, selection, syntax, chemical_state
    )
    values, sources = _radii(symbols, types, rules)
    if any(types):
        _credit(caller)
    radii = puw.quantity(values, "nm")
    if return_report or captures_outputs():
        report = _radius_report(
            indices,
            values,
            types,
            rules,
            sources,
            chemical_state,
            _state_index(molecular_system, chemical_state),
        )
        if return_report:
            return dict(radii=radii, report=report)
    return radii
