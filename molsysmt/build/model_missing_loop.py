from depdigest import dep_digest
from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.residue_insertions import DIGEST_OPTIONS
from molsysmt._private.smonitor import NotImplementedMethodError


@signal(tags=["api", "build", "reconstruction"])
@arg_digest(**DIGEST_OPTIONS)
@dep_digest("pdbfixer", when={"engine": "PDBFixer"})
@dep_digest("openmm", when={"engine": "PDBFixer"})
def model_missing_loop(
    molecular_system,
    missing_residues,
    *,
    detection_report=None,
    engine="PDBFixer",
    max_attempts=3,
    max_seconds=60.0,
    random_seed=0,
    clash_distance="0.18 nm",
    skip_digestion=False,
):
    """Generating and assessing candidate conformations for one internal peptide gap.

    Parameters
    ----------
    molecular_system : molecular system
        Input in a supported form with a topology, one assigned chemical
        state and one coordinate structure. The observed amino-acid groups
        beside the gap supply the flanks. The other atoms provide its
        molecular environment.
    missing_residues : dict
        One ``(chain_index, insertion_position)`` key with a list of standard
        amino-acid names. The position refers to the observed input chain.
    detection_report : dict or None, default=None
        Optional report from ``get_missing_residues(return_report=True)``
        for mapping the gap to its source chain and flanking groups.
    engine : str, default='PDBFixer'
        Candidate provider. This version uses PDBFixer's ``addMissingAtoms``
        with OpenMM on one CPU thread per attempt.
    max_attempts : int, default=3
        Maximum number of provider attempts, including timed-out, failed or
        duplicate candidates.
    max_seconds : float, default=60.0
        Shared wall-clock budget in seconds for preparing the provider input
        and running attempts. The active attempt is stopped when its time
        expires. Assessment of a completed attempt can finish after the budget.
    random_seed : int or None, default=0
        Starting seed. Zero starts with provider seed 1. None chooses a fresh
        starting seed. Subsequent attempts increment the nonzero seed within
        OpenMM's signed integer range. The report records each actual seed.
    clash_distance : quantity or str, default='0.18 nm'
        Positive distance cutoff for close nonbonded heavy-atom pairs.
    skip_digestion : bool, default=False
        Skip argument digestion for already validated inputs.

    Returns
    -------
    dict
        ``candidates`` holds distinct complete heavy-atom payloads ready for
        ``add_missing_residues`` and their assessments. The candidate atom and
        group maps describe a temporary assembled system. ``report`` records
        all attempts, the provider, the budget, the source flanks and the
        indices of candidates that pass the geometry screen.

    Raises
    ------
    ArgumentError
        If the gap, budget, detection report or cutoff is invalid.
    StructuralInconsistencyError
        If the observed flanks or required coordinate and chemical domains
        are absent or incompatible.
    NotImplementedMethodError
        If the requested engine is unsupported.
    LibraryNotFoundError
        If PDBFixer or OpenMM is unavailable.

    Notes
    -----
    The supplied environment stays fixed in Cartesian space. Make periodic
    chains whole before selecting this profile. Each attempt uses a separate
    provider process. Seeds may converge to the same geometry. Candidates
    within a maximum heavy-atom displacement of 0.0001 nm are reported
    as duplicates.

    The screen requires every new C–N link to lie within the MolSysMT
    distance interval, adjacent angles from 90 to 150 degrees and zero
    close nonbonded heavy-atom pairs involving the inserted atoms.
    Omega must be within 30 degrees of either planar orientation, following
    the cis/trans windows described in `Williams et al. (2018)
    <https://doi.org/10.1002/pro.3330>`_. The broad angle range is a
    MolSysMT screening policy. Inserted non-glycine residues must have L
    Cα handedness. Each assessment lists the output group indices of any
    inverted or planar centers in ``non_l_alpha_carbon_group_indices``.
    The return value includes the raw angles and torsions for further
    evaluation.
    Input coordinates and chemistry are preserved. A failed search can
    return an empty accepted list with budget or provider diagnostics.

    See Also
    --------
    add_missing_residues
        Insert a candidate with an exact atom and group correspondence.
    assess_peptide_junctions
        Measure distances, angles, torsions and close nonbonded pairs.

    Examples
    --------
    >>> import molsysmt as msm
    >>> reference = msm.build.build_peptide("AlaGlyVal")
    >>> molsys = msm.extract(reference, selection="group_index!=1")
    >>> result = msm.build.model_missing_loop(
    ...     molsys, {(0, 1): ["GLY"]}, max_attempts=1, max_seconds=10, random_seed=711
    ... )
    >>> len(result["report"]["attempts"])
    1

    .. admonition:: User guide

       :ref:`Tutorial_Model_missing_loop`

    .. versionadded:: 1.0.0
    """
    if engine != "PDBFixer":
        raise NotImplementedMethodError(
            method=engine, caller="molsysmt.build.model_missing_loop"
        )
    from ._loop_modeling import model

    return model(
        molecular_system,
        missing_residues,
        detection_report,
        max_attempts,
        max_seconds,
        random_seed,
        clash_distance,
    )
