"""Resolve the same global scores for the provider and the all-path graph."""

import json
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256

import numpy as np

from molsysmt._private.smonitor import ArgumentError

SCALE = 10


@lru_cache(maxsize=1)
def _blosum62():
    """Keep a private copy of the named table, independent of each aligner."""
    from Bio.Align import substitution_matrices

    matrix = substitution_matrices.load("BLOSUM62")
    values = np.asarray(matrix)
    if not np.isfinite(values).all() or not np.equal(values, np.rint(values)).all():
        raise ValueError("BLOSUM62 requires finite integer substitution scores.")
    rows = values.astype(int).tolist()
    payload = json.dumps([matrix.alphabet, rows], separators=(",", ":")).encode()
    matrix.flags.writeable = False
    return matrix, sha256(payload).hexdigest()


@dataclass(frozen=True)
class Scoring:
    """Affine terms in tenths of a score unit, on both axes."""

    name: str
    internal: tuple[int, int]
    end_gap_policy: str

    @property
    def ends(self):
        return (0, 0) if self.end_gap_policy == "free" else self.internal

    @property
    def matrix(self):
        return _blosum62()[0] if self.name == "BLOSUM62" else None

    def describe(self, aligner=None):
        epsilon = None if aligner is None else float(aligner.epsilon)
        facts = dict(
            mode="global",
            match=1.0 if self.matrix is None else None,
            mismatch=0.0 if self.matrix is None else None,
            internal_open=self.internal[0] / SCALE,
            internal_extend=self.internal[1] / SCALE,
        )
        if self == DEFAULT:
            return dict(**facts, end_gap=0.0, epsilon=epsilon)
        facts.update(
            scoring_profile=self.name,
            end_gap_policy=self.end_gap_policy,
            end_open=self.ends[0] / SCALE,
            end_extend=self.ends[1] / SCALE,
            epsilon=epsilon,
            tie_rule="absolute score difference below epsilon",
        )
        if self.matrix is not None:
            facts.update(
                matrix=self.name,
                matrix_source="Bio.Align.substitution_matrices.load",
                matrix_sha256=_blosum62()[1],
            )
        return facts


DEFAULT = Scoring("default", (-5, -1), "free")


def resolve_scoring(scoring_profile, end_gap_policy, query, reference, *, caller):
    if scoring_profile == "default":
        return Scoring("default", DEFAULT.internal, end_gap_policy or "free")
    if scoring_profile != "BLOSUM62":
        raise ArgumentError("scoring_profile", value=scoring_profile, caller=caller)
    profile = Scoring("BLOSUM62", (-100, -5), end_gap_policy or "penalized")
    alphabet = set(profile.matrix.alphabet) - {"*"}
    for argument, sequence in (
        ("molecular_system", query),
        ("reference_molecular_system", reference),
    ):
        unknown = set(str(sequence)) - alphabet
        if unknown:
            raise ArgumentError(
                argument,
                caller=caller,
                message=f"Unsupported BLOSUM62 amino-acid symbols: {sorted(unknown)!r}.",
            )
    return profile
