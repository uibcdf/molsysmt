"""Reading physical PDBQT poses and declared W sites separately."""

from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._recorda import recorded_call


@signal(tags=["api", "form"])
@recorded_call("molsysmt.form.file_pdbqt.read_hydrated_poses", "molecular_conversion")
@arg_digest(form="file:pdbqt")
def read_hydrated_poses(
    item, structure_indices="all", *, skip_digestion=False, return_recorda=False
):
    r"""Separating generated AutoDock W sites from physical ligand atoms.

    Parameters
    ----------
    item : str or pathlib.Path
        Path to the original UTF-8 PDBQT file.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Nonempty, unique zero-based positions in the requested output order.
        All models are checked before projection.
    skip_digestion : bool, default=False
        Whether to skip argument digestion.
    return_recorda : bool, default=False
        Return the result and an operation record.

    Returns
    -------
    dict
        ``physical_pdbqt_text`` is a prefixed PDBQT string. Its physical
        atom serials and branch endpoints are unchanged. ``report`` links
        these atoms and the separate W rows to their input positions and
        MODEL labels. Site coordinates are in nm.

    Raises
    ------
    ArgumentError
        If the input form or structure indices are invalid.
    FormatError
        If a ligand tree, explicit zero-charge W rows or consistent model
        identities are missing, or the projection cannot be serialized.

    Notes
    -----
    Experimental resident reader for a prepared ligand or raw poses.
    The report maps ATOM and HETATM rows in each model. It makes no
    assignment to a chemical source or to individual water molecules.
    It cannot write a hydrated document or read blank-charge derivatives.

    See Also
    --------
    molsysmt.form.file_pdbqt.read_poses : Read coordinates with a known export map.

    Examples
    --------
    >>> import molsysmt as msm
    >>> text = ("pdbqt_text:ROOT\n"
    ...         "ATOM      1  C   LIG A   1       0.000   0.000   0.000  1.00  0.00     0.000 C\n"
    ...         "ATOM      7 WAT  LIG A   1       2.000   0.000   0.000  1.00  0.00     0.000 W\n"
    ...         "ENDROOT\nTORSDOF 0\n")
    >>> from pathlib import Path
    >>> from tempfile import TemporaryDirectory
    >>> with TemporaryDirectory() as folder:
    ...     path = Path(folder) / "ligand.pdbqt"
    ...     _ = path.write_text(text.removeprefix("pdbqt_text:"), encoding="ascii")
    ...     result = msm.form.file_pdbqt.read_hydrated_poses(path)
    >>> result["report"]["poses"][0]["sites"][0]["coordinates_nm"]
    [0.2, 0.0, 0.0]

    .. admonition:: Tutorial

       See :ref:`Tutorial_Read_PDBQT_Poses` for the row and serial maps.

    .. versionadded:: 1.0.0
    """
    from molsysmt._private.pdbqt_hydrated import read_hydrated_poses

    return read_hydrated_poses(item, structure_indices, text=False)
