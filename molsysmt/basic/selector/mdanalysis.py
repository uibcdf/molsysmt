from molsysmt._private.smonitor import ArgumentError
from molsysmt._private.variables import is_all
from molsysmt._recorda import captures_outputs, record_execution, record_selection

from ._indices import atom_indices_for_export


def select(molecular_system, selection="all", structure_indices="all"):

    from molsysmt.basic import convert, get_form

    form_in = get_form(molecular_system)

    universe = (
        molecular_system
        if form_in == "MDAnalysis.Universe"
        else convert(molecular_system, to_form="MDAnalysis.Universe")
    )
    trajectory = getattr(universe, "trajectory", None)
    active_scope = structure_indices is None or is_all(structure_indices)
    if active_scope:
        frames = [] if trajectory is None else [trajectory.frame]
        atom_indices = universe.select_atoms(selection).indices.tolist()
    else:
        if trajectory is None or len(structure_indices) == 0:
            raise ArgumentError(
                argument="structure_indices",
                value=structure_indices,
                caller="molsysmt.select",
                message="MDAnalysis selection requires at least one available structure for an explicit scope.",
            )
        frames = list(dict.fromkeys(structure_indices))
        original_frame = trajectory.frame
        atom_indices = None
        try:
            for frame in frames:
                if trajectory.frame != frame:
                    trajectory[frame]
                selected = universe.select_atoms(selection).indices.tolist()
                if atom_indices is None:
                    atom_indices = selected
                elif selected != atom_indices:
                    raise ArgumentError(
                        argument="structure_indices",
                        value=structure_indices,
                        caller="molsysmt.select",
                        message=(
                            f"MDAnalysis selected different atom indices in structures "
                            f"{frames[0]} and {frame}. Select one structure at a time."
                        ),
                    )
        finally:
            if trajectory.frame != original_frame:
                trajectory[original_frame]

    if captures_outputs():
        from MDAnalysis import __version__

        record_execution(
            "mdanalysis_selection",
            engine="MDAnalysis",
            version=__version__,
            scope="current_structure"
            if active_scope
            else "identical_across_structures",
            coordinate_unit="angstrom",
            periodic_geometry="provider_default_with_structure_cell",
        )
        record_selection(
            "mdanalysis_selection_axes",
            structure_indices=frames,
            atom_indices=atom_indices,
        )

    return atom_indices


def indices_to_selection(molecular_system, indices, element="atom"):
    atoms = atom_indices_for_export(molecular_system, indices, element, "MDAnalysis")
    return "index " + " ".join(map(str, atoms)) if len(atoms) else "not all"
