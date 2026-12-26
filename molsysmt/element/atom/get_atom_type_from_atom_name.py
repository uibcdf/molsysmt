from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import UnknownAtomNameWarning, warn

from .names import atom as atom_type_from_name


@arg_digest()
def get_atom_type_from_atom_name(atom_name):
    """
    Inferring the chemical element from a standard atom name string.

    Looks up the atom name in the internal ``atom_type_from_name`` dictionary and
    returns the corresponding element symbol. If the name is not found, a structured
    warning is emitted and the string ``'UNK'`` is returned.


    Parameters
    ----------
    atom_name : str
        Atom label in the biomolecular naming table. For example, CA denotes
        the alpha carbon of an amino acid.

    Returns
    -------
    str
        Element symbol of the atom (e.g. ``'C'``, ``'O'``, ``'H'``, ``'N'``), or
        ``'UNK'`` if the name is not recognised.


    Notes
    -----
    The mapping is stored in
    ``molsysmt.element.atom.names.atom`` and covers common atom names from standard
    biomolecular force fields. Unrecognised names emit
    :class:`molsysmt.UnknownAtomNameWarning` rather than raising an exception.

    Examples
    --------
    >>> import molsysmt as msm
    >>> msm.element.atom.get_atom_type_from_atom_name("CA")
    'C'

    .. versionadded:: 1.0.0
    """

    try:
        return atom_type_from_name[atom_name]
    except KeyError:
        warn(UnknownAtomNameWarning(atom_name=atom_name), stacklevel=2)
        return "UNK"
