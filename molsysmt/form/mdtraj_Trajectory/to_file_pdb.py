from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mdtraj.Trajectory")
def to_file_pdb(
    item,
    atom_indices="all",
    structure_indices="all",
    output_filename=None,
    skip_digestion=False,
):
    """
    Converting from mdtraj.Trajectory to file:pdb.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    output_filename : str or pathlib.Path, default=None
        Output file path for serialization.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    file:pdb
        Path written by MDTraj. Decimal text identifiers are converted to integers
        on a private topology. PDB field widths and MDTraj's multi-chain
        renumbering apply.

    Raises
    ------
    ArgumentError
        If a required serial or residue sequence label is nonnumeric. The
        writer checks these fields before opening the destination.


    .. versionadded:: 1.0.0
    """

    from molsysmt._recorda import captures_outputs, record_conversion_result

    from . import extract

    tmp_item = extract(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=False,
        skip_digestion=True,
    )

    writable = _pdb_labels(tmp_item)
    writable.save_pdb(output_filename)
    if captures_outputs():
        record_conversion_result(
            "mdtraj_pdb",
            engine="mdtraj.Trajectory.save_pdb",
            integer_labels_on_copy=writable is not tmp_item,
            serial_policy="provider_numbering"
            if writable.topology.n_chains > 1
            else "serial_when_present",
        )
    return output_filename


def _pdb_labels(trajectory):
    """Adapt string labels for MDTraj's numeric PDB fields before opening the file."""
    from copy import copy

    from molsysmt._private.smonitor import ArgumentError

    topology = trajectory.topology
    # MDTraj assigns serials itself for multiple chains.
    use_serial = topology.n_chains < 2
    if not (
        any(isinstance(group.resSeq, str) for group in topology.residues)
        or (use_serial and any(isinstance(atom.serial, str) for atom in topology.atoms))
    ):
        return trajectory

    def number(value, field):
        if not isinstance(value, str):
            return value
        try:
            if not value.removeprefix("-").isdecimal():
                raise ValueError
            return int(value)
        except ValueError as error:
            raise ArgumentError(
                "item",
                caller=to_file_pdb,
                value=value,
                message=f"MDTraj PDB output requires a decimal integer for {field}.",
            ) from error

    result = copy(trajectory)
    result.topology = topology.copy()
    for group in result.topology.residues:
        group.resSeq = number(group.resSeq, "resSeq")
    if use_serial:
        for atom in result.topology.atoms:
            atom.serial = number(atom.serial, "serial")
    return result
