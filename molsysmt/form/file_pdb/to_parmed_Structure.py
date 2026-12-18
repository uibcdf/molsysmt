from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:pdb")
@dep_digest("parmed")
def to_parmed_Structure(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from file:pdb to parmed.Structure.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    parmed.Structure
        Structure with PDB formal charges and no assigned partial charges.
        ParmEd may infer connectivity when reading the source.


    .. versionadded:: 1.0.0
    """

    from parmed import load_file

    from molsysmt.form.parmed_Structure import extract
    from molsysmt.native._pdb_file_handler_content import _parse_formal_charge

    from ._model_records import checked_file_records, record_projection

    # ParmEd reads columns 79–80 as numeric charge and substitutes 0.0
    # for both a blank field and a PDB value such as 1+.
    formal = {}
    first = True
    for line in checked_file_records(item):
        if line.startswith("ENDMDL"):
            first = False
        if first and line.startswith(("ATOM  ", "HETATM")) and line[78:80].strip():
            value, _ = _parse_formal_charge(line[78:80])
            if value is not None and line[6:11].strip().isdigit():
                key = (
                    int(line[6:11]),
                    line[12:16].strip(),
                    line[16].strip(),
                    line[21].strip(),
                )
                formal[key] = value
    tmp_item = load_file(str(item))
    for atom in tmp_item.atoms:
        for site in (atom, *atom.other_locations.values()):
            site.charge = None
            site.formal_charge = formal.get(
                (
                    site.number,
                    site.name.strip(),
                    site.altloc.strip(),
                    atom.residue.chain.strip(),
                )
            )
    record_projection(
        "parmed.Structure",
        structure_indices,
        charge_field="formal_charge",
        partial_charges_assigned=False,
    )
    tmp_item = extract(
        tmp_item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=False,
        skip_digestion=False,
    )

    return tmp_item
