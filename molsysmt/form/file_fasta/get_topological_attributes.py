"""Reading sequence inventory values in FASTA source order."""

from molsysmt.form._query_delegation import sequence_file_getters

_getters = sequence_file_getters("fasta", __name__)
globals().update(_getters)
__all__ = list(_getters)
