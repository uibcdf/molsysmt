from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest

from ._file_export import incompatible, select_for_file


@arg_digest(form="parmed.Structure")
@dep_digest("parmed")
def to_file_pdb(
    item,
    atom_indices="all",
    structure_indices="all",
    output_filename=None,
    skip_digestion=False,
):
    """
    Writing selected ParmEd structures with PDB site identities and connectivity.

    Parameters
    ----------
    item : molecular system
        Source inventory and its available assignments.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Retain distinct atoms in source topology order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Write these structures in request order with coordinates in angstroms.
    output_filename : str or pathlib.Path, default=None
        New .pdb path to publish after successful serialization.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    str or pathlib.Path
        Supplied destination path.

    Notes
    -----
    Retain group numbers and insertion codes. Assign new atom serials in
    output order. Reciprocal CONECT records link the first alternate site
    of each atom and omit bond order. Formal charges use the PDB charge
    field. Partial charges and force-field terms remain on the source.

    .. versionadded:: 1.0.0
    """

    import numpy as np
    from parmed.formats.pdb import PDBFile

    from molsysmt._private.files_and_directories import atomic_new_file
    from molsysmt.form.molsysmt_MolSys.to_string_pdb_text import (
        _charge_field,
        _validate_coordinates,
    )

    from ._projection import record_projection

    selected, atoms, _ = select_for_file(
        item, atom_indices, structure_indices, output_filename, "file:pdb", to_file_pdb
    )
    coordinates = selected.get_coordinates("all")
    _validate_coordinates(coordinates)
    boxes = selected.get_box("all")
    if boxes is not None and not np.all(boxes == boxes[0]):
        incompatible("file:pdb", "box", "This PDB writer supports one shared cell.")
    serials = []
    charges = {}
    for atom in selected.atoms:
        group = atom.residue
        if (
            len(group.name) > 3
            or len(group.chain) > 1
            or len(group.insertion_code) > 1
            or not -999 <= group.number <= 9999
        ):
            incompatible(
                "file:pdb",
                "group_id",
                "PDB group names and numbers, chain labels and insertion codes must fit their fields.",
            )
        serials.append(f"{len(charges) + 1:5d}")
        # With renumber=False ParmEd sorts sites by serial. Assign them on
        # the detached copy to keep source order and original group numbers.
        for site in (
            atom,
            *(atom.other_locations[k] for k in sorted(atom.other_locations)),
        ):
            if len(site.name) > 4:
                incompatible(
                    "file:pdb", "atom_name", "PDB atom names must fit four columns."
                )
            site.number = len(charges) + 1
            charges[site.number] = _charge_field(site.formal_charge)
    if len(charges) > 99999 or len(coordinates) > 9999:
        incompatible("file:pdb", "atom_index", "PDB serial or model capacity exceeded.")
    with atomic_new_file(output_filename, suffix=".pdb") as staged:
        with staged.open("w") as stream:
            records = _PDBRecords(stream, charges)
            PDBFile.write(selected, records, renumber=False)
            records.finish(selected, serials)

    record_projection(item, atoms, "file:pdb")
    return output_filename


class _PDBRecords:
    """Stream ParmEd records, filling formal charges and deferring the final END."""

    def __init__(self, stream, charges):
        self.stream = stream
        self.charges = charges
        self.ended = False

    def write(self, line):

        if line.strip() == "END":
            self.ended = True
            return
        if line.startswith(("ATOM  ", "HETATM")):
            if len(line.rstrip("\n")) != 80:
                incompatible(
                    "file:pdb",
                    "atom_name",
                    "A PDB atom record exceeds its fixed fields.",
                )
            line = line[:78] + self.charges[int(line[6:11])] + "\n"
        self.stream.write(line)

    def finish(self, selected, serials):
        from molsysmt._private.pdb_connectivity import write_conect

        from ._chemical_state import _engine_omission

        if not self.ended:
            incompatible(
                "file:pdb", "coordinates", "ParmEd did not complete the PDB record."
            )
        pairs = (
            (b.atom1.idx, b.atom2.idx)
            for b in selected.bonds
            if not _engine_omission(b)
        )
        write_conect(self.stream.write, pairs, serials)
        self.stream.write("END\n")
