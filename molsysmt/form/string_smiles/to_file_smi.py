from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError


@arg_digest(form="string:smiles")
def to_file_smi(
    item, output_filename=None, name=None, skip_digestion=False, *, atom_indices="all"
):
    """
    Converting from string:smiles to file:smi.


    Parameters
    ----------
    item : molecular system
        Argument item.
    output_filename : str or pathlib.Path, default=None
        Output file path for serialization.
    name : object, default=None
        Optional single-line label to write after the SMILES string.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Positions of written atoms, including explicit hydrogens. A graph
        subset uses RDKit and may change implicit hydrogen counts.

    Returns
    -------
    file:smi
        Resulting object in file:smi form.


    .. versionadded:: 1.0.0
    """

    if output_filename is None:
        raise ArgumentError(
            argument="output_filename",
            caller="molsysmt.form.string_smiles.to_file_smi",
            message="output_filename is required to write a file:smi.",
        )

    from .extract import extract

    selected = extract(item, atom_indices=atom_indices, skip_digestion=True)
    smiles = selected.removeprefix("smiles:")

    line = smiles if name is None else f"{smiles} {name}"

    with open(output_filename, "w") as fff:
        fff.write(line + "\n")

    return output_filename
