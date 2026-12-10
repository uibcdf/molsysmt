"""Producing a missing-residue report on the selected and input axes."""

import pandas as pd

from molsysmt._private.variables import is_all


class _MissingResidueReport:
    def __init__(self, molecular_system, selection, syntax):
        from molsysmt.basic import convert, select

        source = convert(
            molecular_system, to_form="molsysmt.Topology", skip_digestion=True
        )
        if is_all(selection):
            topology, groups, chains = (
                source,
                range(source.n_groups),
                range(source.n_chains),
            )
        elif source.n_atoms:
            atoms = select(
                molecular_system,
                selection=selection,
                syntax=syntax,
                skip_digestion=True,
            )
            topology, groups, chains = source._extract_with_source_indices(atoms)
        else:
            from molsysmt.native._extract_group_inventory import extract

            groups = select(
                source,
                selection=selection,
                element="group",
                syntax=syntax,
                skip_digestion=True,
            )
            topology, groups, chains = extract(
                source, groups, "group", return_source_indices=True
            )
        self.topology = topology
        self._source_groups = groups
        self._source_chains = chains
        self._source_members = source.chain_groups
        self._selected_members = topology.chain_groups
        self.chains = []

    def _observed_group(self, observed, position):
        if not 0 <= position < len(observed):
            return None
        group = int(observed[position])
        label = self.topology.groups["group_id"].iat[group]
        return {
            "group_index": group,
            "source_group_index": int(self._source_groups[group]),
            "group_id": None if pd.isna(label) else str(label),
        }

    def add_chain(
        self, chain, observed, reference, gaps, numbering=None, *, ambiguous=False
    ):
        input_index = int(self._source_chains[chain])
        chain_id = self.topology.chains["chain_id"].iat[chain]
        selected = {
            self._source_groups[group] for group in self._selected_members[chain]
        }
        if reference is None:
            reason = "missing_reference"
        elif not len(reference):
            reason = "empty_reference"
        elif ambiguous:
            reason = "ambiguous_reference"
        elif not len(observed):
            reason = "no_observed_groups"
        else:
            reason = None
        rows = []
        for position, reference_indices in gaps.items():
            residues = []
            for index in reference_indices:
                labels = {} if numbering is None else numbering[index] or {}
                residues.append(
                    {
                        "reference_index": index,
                        "name": reference[index],
                        "author_sequence_id": labels.get("author_sequence_id"),
                        "pdb_sequence_id": labels.get("pdb_sequence_id"),
                        "insertion_code": labels.get("insertion_code"),
                    }
                )
            rows.append(
                {
                    "insertion_position": position,
                    "previous_group": self._observed_group(observed, position - 1),
                    "next_group": self._observed_group(observed, position),
                    "residues": residues,
                }
            )
        self.chains.append(
            {
                "chain_index": int(chain),
                "source_chain_index": input_index,
                "chain_id": None if pd.isna(chain_id) else str(chain_id),
                "status": "evaluated" if reason is None else "unevaluated",
                "reason": reason,
                "selection_covers_source_groups": selected
                == set(self._source_members[input_index]),
                "n_observed_groups": len(observed),
                "n_reference_residues": None if reference is None else len(reference),
                "gaps": rows,
            }
        )

    def result(self, missing, reference_source):
        return missing, {
            "schema": "molsysmt.missing_residue_report@1",
            "reference_source": reference_source,
            "chains": self.chains,
        }
