from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:mol2")
@dep_digest("parmed")
def to_file_pdb(
    item,
    atom_indices="all",
    structure_indices="all",
    output_filename=None,
    skip_digestion=False,
):
    """
    Converting from file:mol2 to file:pdb.


    Parameters
    ----------
    item : molecular system
        Single Tripos MOL2 record with explicit atom identifiers.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Retain each selected atom once in file order, with its induced bonds.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Zero-based structure positions. Repeated zeros repeat the MOL2 pose.
    output_filename : str or pathlib.Path, default=None
        New PDB path. The writer refuses to replace an existing file.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    file:pdb
        Resulting object in file:pdb form.


    Notes
    -----
    The native reader resolves bond endpoints by atom ID. The destination
    uses element symbols and omits MOL2 partial charges.
    PDB assigns new serials and retains connectivity through CONECT.
    Numeric bond orders and aromatic and amide types are omitted.

    .. versionadded:: 1.0.0
    """
    from pathlib import Path

    from molsysmt._private.files_and_directories import atomic_new_file
    from molsysmt._private.smonitor import ArgumentError
    from molsysmt.form.molsysmt_MolSys.to_file_pdb import to_file_pdb as export

    from ._projection import selected_native

    if output_filename is None or Path(output_filename).suffix.lower() != ".pdb":
        raise ArgumentError(
            "output_filename", caller=to_file_pdb, message="Supply a new .pdb path."
        )
    selected = selected_native(item, atom_indices, structure_indices, "file:pdb")
    with atomic_new_file(output_filename, suffix=".pdb") as staged:
        export(selected, output_filename=str(staged), skip_digestion=True)
    return output_filename
