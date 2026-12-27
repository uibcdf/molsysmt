from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MolSys")
def to_biopython_PDBStructure(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from molsysmt.MolSys to biopython.PDBStructure.


    Parameters
    ----------
    item : molsysmt.MolSys
        Native atom inventory with one or more coordinate structures.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    biopython.PDBStructure
        One independent Bio.PDB model per selected structure. The model
        position is distinct from its serial label. Coordinates and B factors
        use angstroms and square angstroms. Missing observations remain
        unassigned. The hierarchy does not carry a bond table or cell.

    Raises
    ------
    NotCompatibleConversionError
        If coordinates are absent or the selected inventory cannot be
        represented in Bio.PDB hierarchy order.


    .. versionadded:: 1.0.0
    """

    import re

    import numpy as np
    from Bio.PDB.Atom import Atom
    from Bio.PDB.Chain import Chain
    from Bio.PDB.Model import Model
    from Bio.PDB.Residue import Residue
    from Bio.PDB.Structure import Structure

    from molsysmt import pyunitwizard as puw
    from molsysmt._private.smonitor import NotCompatibleConversionError
    from molsysmt._recorda import record_conversion_result
    from molsysmt.basic import get

    def reject(field, message):
        raise NotCompatibleConversionError(
            "molsysmt.MolSys",
            "biopython.PDBStructure",
            {field},
            caller=__name__,
            message=message,
        )

    def serial_label(value):
        if value is None:
            return None
        label = str(value)
        return int(label) if label.isdecimal() and str(int(label)) == label else label

    selected = item.extract(
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=False,
        skip_digestion=True,
    )
    series = selected.structures
    if series is None or series.coordinates is None or not series.n_structures:
        reject("coordinates", "Bio.PDB export requires at least one coordinate model.")
    xyz = puw.get_value(series.coordinates, to_unit="angstrom")
    factors = (
        None
        if series.b_factor is None
        else puw.get_value(series.b_factor, to_unit="angstrom**2")
    )
    fields = get(
        selected,
        element="atom",
        output_type="dictionary",
        atom_name=True,
        atom_id=True,
        atom_type=True,
        group_name=True,
        group_index=True,
        group_id=True,
        chain_id=True,
        chain_index=True,
    )
    structure = Structure("MolSysMT")
    for row, coords in enumerate(xyz):
        serial = row if series.structure_id is None else series.structure_id[row]
        model = Model(row, serial_num=serial_label(serial))
        structure.add(model)
        last_chain = last_group = None
        for i, coord in enumerate(coords):
            chain_index = fields["chain_index"][i]
            group_index = fields["group_index"][i]
            if i == 0 or chain_index != last_chain:
                cid = str(fields["chain_id"][i])
                if model.has_id(cid):
                    reject("chain_id", "Bio.PDB needs distinct, contiguous chains.")
                chain = Chain(cid)
                model.add(chain)
                last_chain, last_group = chain_index, None
            if group_index != last_group:
                label = str(fields["group_id"][i])
                match = re.fullmatch(r"(-?\d+)([A-Za-z]?)", label)
                if not match or str(int(match[1])) != match[1]:
                    reject(
                        "group_id",
                        f"Cannot represent group label {label!r} in Bio.PDB.",
                    )
                key = (" ", int(match[1]), match[2] or " ")
                if chain.has_id(key):
                    reject(
                        "group_id",
                        "Bio.PDB needs distinct, contiguous groups per chain.",
                    )
                residue = Residue(key, fields["group_name"][i], "")
                chain.add(residue)
                last_group = group_index
            name = fields["atom_name"][i]
            if residue.has_id(name):
                reject(
                    "atom_name", f"Ambiguous Bio.PDB atom name {name!r} within a group."
                )
            factor = None if factors is None else factors[row, i]
            occupancy = None if series.occupancy is None else series.occupancy[row, i]
            atom_id = fields["atom_id"][i]
            residue.add(
                Atom(
                    name,
                    coord.copy(),
                    None if factor is None or np.isnan(factor) else float(factor),
                    None
                    if occupancy is None or np.isnan(occupancy)
                    else float(occupancy),
                    " ",
                    name,
                    serial_label(atom_id),
                    element=str(fields["atom_type"][i]).upper(),
                )
            )
    record_conversion_result(
        "biopython_export",
        n_models=len(structure),
        n_atoms=xyz.shape[1],
        occupancy=series.occupancy is not None,
        b_factor=factors is not None,
    )
    return structure
