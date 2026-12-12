"""Explicit read/calculation wrappers for independent native domains."""

from argdigest import arg_digest
from smonitor import signal

from ._basic import _native_documentation


class _TopologyTools:
    _NAMES = (
        "get_sequence_alignment",
        "get_sequence_identity",
        "get_atom_name_correspondence",
    )

    def __init__(self, owner):
        self._owner = owner

    def __dir__(self):
        return list(self._NAMES)

    def _call(self, name, parameters, extra=None):
        from molsysmt import topology

        return self._owner._read(getattr(topology, name), parameters, extra)

    @_native_documentation("get_sequence_alignment", module="topology")
    @signal(tags=["addon", "topology"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def get_sequence_alignment(
        self,
        selection="all",
        reference_molecular_system=None,
        reference_selection="all",
        engine="Biopython",
        syntax="MolSysMT",
        prettyprint=False,
        alignment_index=0,
        skip_digestion=False,
        *,
        scoring_profile="default",
        end_gap_policy=None,
        return_report=False,
        return_recorda=False,
    ):
        return self._call(
            "get_sequence_alignment",
            {
                "selection": selection,
                "reference_molecular_system": reference_molecular_system,
                "reference_selection": reference_selection,
                "engine": engine,
                "syntax": syntax,
                "prettyprint": prettyprint,
                "alignment_index": alignment_index,
                "scoring_profile": scoring_profile,
                "end_gap_policy": end_gap_policy,
                "skip_digestion": skip_digestion,
                "return_report": return_report,
                "return_recorda": return_recorda,
            },
        )

    @_native_documentation("get_sequence_identity", module="topology")
    @signal(tags=["addon", "topology"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def get_sequence_identity(
        self,
        selection="all",
        reference_molecular_system=None,
        reference_selection="all",
        syntax="MolSysMT",
        engine="Biopython",
        *,
        scoring_profile="default",
        end_gap_policy=None,
        skip_digestion=False,
    ):
        return self._call(
            "get_sequence_identity",
            {
                "selection": selection,
                "reference_molecular_system": reference_molecular_system,
                "reference_selection": reference_selection,
                "syntax": syntax,
                "engine": engine,
                "scoring_profile": scoring_profile,
                "end_gap_policy": end_gap_policy,
                "skip_digestion": skip_digestion,
            },
        )

    @_native_documentation("get_atom_name_correspondence", module="topology")
    @signal(tags=["addon", "topology", "read"])
    @arg_digest(config="molsysviewer_molsysmt._argdigest")
    def get_atom_name_correspondence(
        self,
        selection="all",
        reference_molecular_system=None,
        reference_selection=None,
        syntax="MolSysMT",
        skip_digestion=False,
    ):
        return self._call(
            "get_atom_name_correspondence",
            {
                "selection": selection,
                "reference_molecular_system": reference_molecular_system,
                "reference_selection": reference_selection,
                "syntax": syntax,
                "skip_digestion": skip_digestion,
            },
        )
