from copy import deepcopy

from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.resident_inventory import retained_atoms
from molsysmt._recorda import _recorded_indices, record_conversion_result


@arg_digest(form="parmed.Structure")
@dep_digest("parmed")
def to_parmed_GromacsTopologyFile(
    item, atom_indices="all", skip_digestion=False, *, structure_indices="all"
):
    """Building a detached GROMACS topology from a ParmEd structure.

    Parameters
    ----------
    item : parmed.Structure
        Structure with the interaction terms to project.
    atom_indices : array-like of int or str, default='all'
        Atom positions to retain once in source order.
    skip_digestion : bool, default=False
        Skip validation for a checked provider instance.
    structure_indices : array-like of int or str, default='all'
        Coordinate and cell positions in output order, including repetitions.
        An empty axis drops both coordinates and cells.

    Returns
    -------
    parmed.GromacsTopologyFile
        Independent ParmEd inventory and retained interactions. ParmEd derives
        GROMACS defaults from the source terms. The result has no original
        TOP text, include tree or ordered list of molecule templates.

    .. versionadded:: 1.0.0
    """
    from parmed.gromacs import GromacsTopologyFile

    from .extract import extract
    from .get_structural_attributes import get_n_structures_from_system

    atoms = retained_atoms(
        item, atom_indices, to_parmed_GromacsTopologyFile, provider="parmed"
    )
    # from_structure borrows the graph and reads only the live positions
    # and first box. Lend it a detached selection and attach the full axes.
    selected = extract(
        item,
        atom_indices=atoms,
        structure_indices=structure_indices,
        copy_if_all=True,
        skip_digestion=True,
    )
    result = GromacsTopologyFile.from_structure(selected)
    if selected.atoms and selected.coordinates is not None:
        result.coordinates = selected.get_coordinates("all")
    result.box = selected.get_box("all")
    result.symmetry = deepcopy(selected.symmetry)
    result.unknown_functional = selected.unknown_functional
    record_conversion_result(
        "gromacs_from_structure",
        source_structure_indices=_recorded_indices(structure_indices),
        n_structures=get_n_structures_from_system(result, skip_digestion=True),
        n_atoms=len(result.atoms),
        n_explicit_pair_adjustments=len(result.adjusts),
        nrexcl=result.nrexcl,
        combining_rule=result.combining_rule,
        gen_pairs=result.defaults.gen_pairs,
        fudge_lj=float(result.defaults.fudgeLJ),
        fudge_qq=float(result.defaults.fudgeQQ),
        detached=True,
    )
    return result
