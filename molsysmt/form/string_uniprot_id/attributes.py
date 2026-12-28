"""Expose the record hierarchy supported by the sequence topology."""

from ..file_fasta.attributes import attributes as _record_attributes

attributes = _record_attributes.copy()
for _attribute in (
    "group_id",
    "molecule_index",
    "molecule_id",
    "molecule_name",
    "molecule_type",
    "n_molecules",
):
    attributes[_attribute] = True
