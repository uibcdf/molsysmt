import os
from pathlib import Path

from depdigest import dep_digest
from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.residue_insertions import DIGEST_OPTIONS
from molsysmt._private.smonitor import ArgumentError, NotImplementedMethodError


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
    engine_python=None,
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
    engine : {'PDBFixer', 'ProMod3'}, default='PDBFixer'
        Candidate provider. PDBFixer uses ``addMissingAtoms`` with OpenMM.
        ProMod3 searches its fragment database, closes fragments with CCD
        and reconstructs the heavy side-chain atoms of the ranked proposals.
    engine_python : str, path-like, or None, default=None
        Path to the Python executable in the separate ProMod3 Conda
        environment. Required for ProMod3. PDBFixer uses the current interpreter.
    max_attempts : int, default=3
        Maximum number of provider attempts, including timed-out, failed or
        duplicate candidates. For ProMod3 this caps the ranked proposals
        reconstructed after the shared database search and closure stage.
    max_seconds : float, default=60.0
        Shared wall-clock budget in seconds for preparing the provider input
        and running attempts. The active attempt is stopped when its time
        expires. Assessment of a completed attempt can finish after the budget.
    random_seed : int or None, default=0
        Starting seed for PDBFixer. None chooses a fresh seed. PDBFixer
        starts at seed 1 when given zero and increments the seed on each
        attempt. The deterministic ProMod3 profile uses no seed and accepts
        zero or None.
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
        If the gap, budget, detection report, cutoff or interpreter path is invalid.
    StructuralInconsistencyError
        If the observed flanks or required coordinate and chemical domains
        are absent or incompatible.
    NotImplementedMethodError
        If the requested engine is unsupported.
    LibraryNotFoundError
        If a library required by the selected route is unavailable.

    Notes
    -----
    The supplied environment stays fixed in Cartesian space. Make periodic
    chains whole before selecting this profile. PDBFixer uses a separate
    process for each attempt. ProMod3 transports the selected chain's heavy
    atoms by PDB to one process and assesses its shortlist against the
    original coordinates and full environment. Its provider report records
    the transport maps, database hashes, scoring parameters and versioned
    software. If that process times out, the entire unfinished batch is lost.
    Candidates within a maximum heavy-atom displacement of 0.0001 nm are
    reported as duplicates.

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
    caller = "molsysmt.build.model_missing_loop"
    if engine not in {"PDBFixer", "ProMod3"}:
        raise NotImplementedMethodError(method=engine, caller=caller)
    if engine == "ProMod3":
        if random_seed not in (0, None):
            raise ArgumentError(
                "random_seed",
                caller=caller,
                message="The deterministic ProMod3 profile uses no seed.",
            )
        if engine_python is None:
            raise ArgumentError(
                "engine_python",
                caller=caller,
                message="Supply the Python executable of the ProMod3 environment.",
            )
        # Preserve virtual-environment executable symlinks and their prefixes.
        engine_python = Path(engine_python).expanduser().absolute()
        if not engine_python.is_file() or not os.access(engine_python, os.X_OK):
            raise ArgumentError(
                "engine_python",
                caller=caller,
                value=engine_python,
                message="The path must name an executable Python interpreter.",
            )
    elif engine_python is not None:
        raise ArgumentError(
            "engine_python",
            caller=caller,
            message="An explicit interpreter is supported only for ProMod3.",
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
        engine,
        engine_python,
    )
