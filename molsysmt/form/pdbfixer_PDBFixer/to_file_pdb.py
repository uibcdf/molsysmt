from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="pdbfixer.PDBFixer")
@dep_digest("openmm")
def to_file_pdb(
    item,
    atom_indices="all",
    output_filename=None,
    skip_digestion=False,
    *,
    structure_indices="all",
):
    """Writing a PDBFixer pose and its selected bonds to a PDB file.

    Parameters
    ----------
    item : pdbfixer.PDBFixer
        Source of the OpenMM atom hierarchy, positions, periodic box and bonds.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source atom positions to retain once each, in source order.
    output_filename : str or pathlib.Path, default=None
        Required destination. An existing file is replaced after a successful write.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Positions on the single-pose axis. Repeated zeros write separate models.
        At least one atom and one structure are required.

    Returns
    -------
    file:pdb
        Destination containing PDB coordinates in angstroms, the optional
        CRYST1 cell, and CONECT endpoints using the output atom serials.

    Notes
    -----
    OpenMM writes the atom records with PDB field precision and assigns file
    serials. Selected chain, residue and atom labels must fit their PDB fields.
    Reciprocal CONECT records group up to four neighbors per line without
    encoding chemical bond order. Endpoints use the serials assigned by OpenMM.

    Examples
    --------
    >>> import molsysmt as msm
    >>> from pdbfixer import PDBFixer
    >>> from pathlib import Path
    >>> from tempfile import TemporaryDirectory
    >>> molsys = PDBFixer(filename=str(msm.systems["Trp-Cage"]["1l2y.pdb"]))
    >>> with TemporaryDirectory() as directory:
    ...     output = msm.convert(molsys, to_form="file:pdb", selection=[3, 1, 3],
    ...                          structure_indices=[0, 0],
    ...                          output_filename=str(Path(directory) / "selected.pdb"))
    ...     assert msm.get(output, n_structures=True) == 2

    .. versionadded:: 1.0.0
    """
    from io import StringIO
    from pathlib import Path
    from tempfile import TemporaryDirectory

    from openmm.app import PDBFile

    from molsysmt import pyunitwizard as puw
    from molsysmt._private.pdb_connectivity import write_conect
    from molsysmt._private.smonitor import ArgumentError, NotCompatibleConversionError
    from molsysmt._private.variables import is_all
    from molsysmt.form.openmm_Topology.extract import extract as extract_topology

    from ._selection import retained_atoms, selected_coordinates
    from .get_structural_attributes import _selected_structure_indices

    if output_filename is None:
        raise ArgumentError(
            "output_filename",
            caller=to_file_pdb,
            message="Supply a destination PDB path.",
        )
    retained = retained_atoms(item, atom_indices, to_file_pdb)
    structures = _selected_structure_indices(item, structure_indices)
    count = 1 if is_all(structures) else len(structures or [])
    n_atoms = item.topology.getNumAtoms() if is_all(retained) else len(retained)
    if n_atoms == 0 or not 1 <= count <= 9999:
        raise NotCompatibleConversionError(
            "pdbfixer.PDBFixer",
            "file:pdb",
            {"coordinates"},
            caller=to_file_pdb,
            message="PDB export requires at least one atom and 1 to 9999 models.",
        )
    topology = extract_topology(
        item.topology, atom_indices=retained, copy_if_all=False, skip_digestion=True
    )
    if (
        any(len(c.id) != 1 for c in topology.chains())
        or any(
            len(r.id) > 4 or len(r.name) > 3 or len(r.insertionCode) > 1
            for r in topology.residues()
        )
        or any(len(a.name) > 4 for a in topology.atoms())
    ):
        raise NotCompatibleConversionError(
            "pdbfixer.PDBFixer",
            "file:pdb",
            {"topology"},
            caller=to_file_pdb,
            message="The selected chain, residue and atom labels must fit their PDB fields.",
        )
    coordinates = selected_coordinates(item, retained, to_file_pdb)
    positions = puw.convert(coordinates[0], to_unit="nm", to_form="openmm.unit")
    model = StringIO()
    PDBFile.writeModel(topology, positions, model, keepIds=True)
    records = model.getvalue()
    # TER consumes a serial, so use the actual written fields for CONECT.
    serials = [
        line[6:11]
        for line in records.splitlines()
        if line.startswith(("ATOM  ", "HETATM"))
    ]
    destination = Path(output_filename)
    with TemporaryDirectory(
        dir=destination.parent, prefix=".molsysmt-pdb-"
    ) as directory:
        staged = Path(directory) / "pose.pdb"
        with staged.open("w", encoding="ascii") as handle:
            PDBFile.writeHeader(topology, handle)
            for index in range(1, count + 1):
                if count > 1:
                    handle.write(f"MODEL     {index:4d}\n")
                handle.write(records)
                if count > 1:
                    handle.write("ENDMDL\n")
            write_conect(
                handle.write,
                ((a.index, b.index) for a, b in topology.bonds()),
                serials,
            )
            handle.write("END\n")
        staged.replace(destination)
    return str(destination)
