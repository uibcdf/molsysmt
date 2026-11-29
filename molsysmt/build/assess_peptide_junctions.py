import numpy as np
from smonitor import signal

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.residue_insertions import DIGEST_OPTIONS
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError

from ._peptide_junctions import junction_quartets, named_atoms

_CALLER = "molsysmt.build.assess_peptide_junctions"


def _clashes(native, selection, index, cutoff, pbc):
    from molsysmt.structure import get_neighbors

    if native.chemical_states is None:
        raise StructuralInconsistencyError(
            reason="Excluding bonded pairs from a clash check requires a chemical state.",
            caller=_CALLER,
        )
    atoms = native.topology.atoms
    elements = atoms["atom_type"].astype("string").str.upper()
    heavy = np.flatnonzero(elements.notna() & elements.ne("H"))
    selected = np.intersect1d(selection, heavy)
    contacts = {}
    if len(selected):
        bonded = {
            tuple(sorted(pair))
            for pair in native.chemical_states.get_bonds()[
                ["atom1_index", "atom2_index"]
            ].itertuples(index=False, name=None)
        }
        pairs, distances = get_neighbors(
            native,
            selection=selected,
            selection_2=heavy,
            structure_indices=[index],
            threshold=puw.quantity(cutoff, "nm"),
            output_type="pairs",
            output_indices="atom",
            pbc=pbc,
        )
        values = puw.get_value(distances[0], to_unit="nm") if len(pairs[0]) else ()
        for (first, second), distance in zip(pairs[0], values, strict=True):
            pair = (min(first, second), max(first, second))
            if first != second and pair not in bonded:
                contacts[pair] = distance
    keys = sorted(contacts)
    return {
        "selected_atom_indices": selected,
        "clash_atom_pairs": np.asarray(keys, dtype=np.int64).reshape(-1, 2),
        "clash_distances": np.asarray([contacts[key] for key in keys], dtype=float),
        "clash_distance": cutoff,
    }


@signal(tags=["api", "build", "diagnostics"])
@arg_digest(**DIGEST_OPTIONS)
def assess_peptide_junctions(
    molecular_system,
    group_pairs,
    *,
    selection=None,
    structure_index=0,
    clash_distance="0.18 nm",
    pbc=False,
    syntax="MolSysMT",
    skip_digestion=False,
):
    """Measuring peptide junction geometry and close nonbonded heavy-atom pairs.

    Parameters
    ----------
    molecular_system : molecular system
        Input with a readable group hierarchy and coordinates.
    group_pairs : array-like of int
        Ordered pairs of input group indices. Each pair connects the carbonyl
        C of the first amino acid to the N of the second.
    selection : str, array-like or None, default=None
        Atoms to check against all heavy atoms in the system. A stored
        chemical state supplies bonded exclusions. None omits the clash check.
    structure_index : int, default=0
        Input structure index to evaluate.
    clash_distance : quantity or str, default='0.18 nm'
        Positive heavy-atom distance cutoff for the local clash check.
    pbc : bool, default=False
        Apply minimum-image geometry with the stored box.
    syntax : str, default='MolSysMT'
        Selection syntax.
    skip_digestion : bool, default=False
        Skip argument digestion for already validated inputs.

    Returns
    -------
    dict
        Input group pairs, corresponding CA-C-N-CA atom indices, C-N lengths
        in nm, and the two adjacent angles and omega in radians. The C-N
        check reports the native protein C-N reference plus and minus the
        existing bond-length tolerance. An optional clash report contains
        source atom pairs and distances at or below the declared cutoff.

    Raises
    ------
    ArgumentError
        If the group pairs, structure index or clash cutoff are invalid.
    StructuralInconsistencyError
        If required domains or unambiguous peptide backbone atoms are absent.

    Notes
    -----
    A clash is a distance observation in this explicit scope. The calculation
    excludes self pairs and stored bonds. Angles and torsions are measurements.
    These checks describe the supplied coordinates without changing the system.

    Examples
    --------
    >>> import molsysmt as msm
    >>> peptide = msm.build.build_peptide("AlaGly")
    >>> result = msm.build.assess_peptide_junctions(peptide, [(0, 1)])
    >>> result["cn_distance_within_bounds"].tolist()
    [True]

    .. admonition:: User guide

       :ref:`Tutorial_Assess_peptide_junctions`

    .. versionadded:: 1.0.0
    """
    from molsysmt.basic import convert, select
    from molsysmt.element.bond import bond_length_tolerance, max_expected_bond_length
    from molsysmt.native import MolSys
    from molsysmt.structure import get_angles, get_dihedral_angles, get_distances

    native = (
        molecular_system
        if isinstance(molecular_system, MolSys)
        else convert(molecular_system, to_form="molsysmt.MolSys")
    )
    if (
        native.topology is None
        or native.structures is None
        or native.structures._coordinates is None
    ):
        raise StructuralInconsistencyError(
            reason="Peptide geometry requires topology and coordinates.", caller=_CALLER
        )
    if not 0 <= structure_index < native.structures.n_structures:
        raise ArgumentError("structure_index", caller=_CALLER)
    quartets = junction_quartets(
        native.topology, group_pairs, named_atoms(native.topology), _CALLER
    )
    structure = [structure_index]
    if len(quartets):
        lengths = puw.get_value(
            get_distances(
                native,
                selection=quartets[:, 1],
                selection_2=quartets[:, 2],
                structure_indices=structure,
                pbc=pbc,
                pairs=True,
            ),
            to_unit="nm",
        )[0]
        angles = (
            puw.get_value(
                get_angles(
                    native,
                    np.concatenate((quartets[:, :3], quartets[:, 1:]), axis=0),
                    structure_indices=structure,
                    pbc=pbc,
                ),
                to_unit="radian",
            )[0]
            .reshape(2, -1)
            .T
        )
        omega = puw.get_value(
            get_dihedral_angles(
                native, dihedral_quartets=quartets, structure_indices=structure, pbc=pbc
            ),
            to_unit="radian",
        )[0]
    else:
        lengths, angles, omega = np.empty(0), np.empty((0, 2)), np.empty(0)

    reference = float(
        puw.get_value(max_expected_bond_length["protein"]["C"]["N"], to_unit="nm")
    )
    tolerance = float(puw.get_value(bond_length_tolerance, to_unit="nm"))
    bounds = np.array([reference - tolerance, reference + tolerance])
    clash_report = None
    if selection is not None:
        if not (
            puw.is_quantity(clash_distance)
            and puw.check(clash_distance, dimensionality={"[L]": 1})
        ):
            raise ArgumentError("clash_distance", caller=_CALLER)
        cutoff = np.asarray(puw.get_value(clash_distance, to_unit="nm"))
        if cutoff.ndim or not np.isfinite(cutoff) or cutoff <= 0:
            raise ArgumentError("clash_distance", caller=_CALLER)
        indices = select(molecular_system, selection=selection, syntax=syntax)
        clash_report = _clashes(native, indices, structure_index, float(cutoff), pbc)
    return {
        "schema": "molsysmt.peptide_junctions@1",
        "structure_index": int(structure_index),
        "pbc": pbc,
        "group_pairs": group_pairs.copy(),
        "atom_quartets": quartets,
        "cn_distance": lengths,
        "cn_check_bounds": bounds,
        "cn_distance_within_bounds": (bounds[0] <= lengths) & (lengths <= bounds[1]),
        "adjacent_angles": angles,
        "omega": omega,
        "distance_unit": "nm",
        "angle_unit": "radian",
        "clashes": clash_report,
    }
