"""Read the represented hierarchy without inventing atom membership."""

from molsysmt.form._query_delegation import make_native_getter
from molsysmt.form.molsysmt_Topology import get_topological_attributes as _native

from ._entry import native as _read_source
from .attributes import attributes as _attributes

_EXAMPLES = {
    "get_group_name_from_group": (", indices=[1, 0, 1]", "['CYS', 'ALA', 'CYS']"),
    "get_molecule_id_from_group": (", indices=[1, 0, 1]", "['0', '0', '0']"),
    "get_n_entities_from_system": ("", "1"),
    "get_n_molecules_from_system": ("", "1"),
}


def _record_doc(name, attribute, element):
    """Describe the accession input and the represented hierarchy of one record."""
    indices = ""
    if element != "system":
        indices = f"""
indices : int, list, tuple, numpy.ndarray or 'all', default='all'
    Zero-based {element} positions. Repeated positions retain their order."""
    result = "int" if element == "system" else "list"
    description = {
        "group_name": "Sequence letters interpreted as native group names.",
        "entity_name": "Complete FASTA header without the leading marker.",
        "chain_name": "First token of the FASTA header, including database and accession if present.",
        "molecule_name": "First token of the FASTA header, shared with the chain name.",
        "chain_id": "Local chain label assigned to the single FASTA record.",
    }.get(attribute)
    if description is None:
        if attribute.startswith("n_"):
            description = "Count on the sequence inventory. One record defines one molecule, chain and entity."
        elif attribute.endswith("_index"):
            description = "Zero-based positions within the retrieved sequence topology."
        elif attribute.endswith("_id"):
            description = (
                "Local string labels assigned when the sequence topology is built."
            )
        else:
            description = (
                "Classification derived from the sequence without atomic coordinates."
            )
    example = ""
    if name in _EXAMPLES:
        arguments, expected = _EXAMPLES[name]
        example = f"""
Examples
--------
>>> from io import BytesIO
>>> from unittest.mock import patch
>>> record = BytesIO(b">sp|P12345|TEST Synthetic\\nACDE\\n")
>>> with patch("urllib.request.urlopen", return_value=record):
...     {name}("P12345"{arguments})
{expected}
"""
    return f"""Reading ``{attribute}`` at {element} level from a UniProtKB sequence.

Parameters
----------
item : str
    UniProt accession with optional ``uniprot_id:`` prefix.{indices}
skip_digestion : bool, default=False
    Whether to skip MolSysMT's internal argument digestion mechanism.

Returns
-------
{result}
    {description}
{example}
.. versionadded:: 1.0.0
"""


__all__ = []
for _name in _native.__all__:
    _attribute, _element = _name[4:].rsplit("_from_", 1)
    if _attributes.get(_attribute) and _element in {
        "group",
        "molecule",
        "chain",
        "entity",
        "system",
    }:
        globals()[_name] = make_native_getter(
            _name, getattr(_native, _name), "string:uniprot_id", _read_source
        )
        globals()[_name].__doc__ = _record_doc(_name, _attribute, _element)
        __all__.append(_name)
