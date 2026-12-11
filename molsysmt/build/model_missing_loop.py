from depdigest import dep_digest
from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.residue_insertions import DIGEST_OPTIONS
from molsysmt._private.smonitor import ArgumentError, NotImplementedMethodError


@signal(tags=["api", "build", "reconstruction"])
@arg_digest(**DIGEST_OPTIONS)
@dep_digest("pdbfixer", when={"engine": "PDBFixer"})
@dep_digest("openmm", when={"engine": "PDBFixer"})
@dep_digest("promod3", when={"engine": "ProMod3"})
@dep_digest("ost", when={"engine": "ProMod3"})
@dep_digest("boltz.patchr_cli", when={"engine": "PATCHR"})
@dep_digest("Bio", when={"engine": "PATCHR"})
@dep_digest("openmm", when={"engine": "PATCHR", "refinement": "OpenMM"})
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
    refinement=None,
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
    engine : {'PDBFixer', 'ProMod3', 'PATCHR'}, default='PDBFixer'
        Candidate provider. PDBFixer uses ``addMissingAtoms`` with OpenMM.
        ProMod3 searches its fragment database, closes fragments with CCD
        and reconstructs the heavy side-chain atoms of the ranked proposals.
        PATCHR uses Boltz-2 inpainting on a CUDA GPU, conditioning on the
        observed chain and ranking samples by model confidence.
    max_attempts : int, default=3
        Maximum number of provider attempts, including timed-out, failed or
        duplicate candidates. For ProMod3 this caps the ranked proposals
        reconstructed after the shared database search and closure stage.
        For PATCHR this is the number of diffusion samples in one batch.
    max_seconds : float, default=60.0
        Shared wall-clock budget in seconds for preparing the provider input
        and running attempts. The active attempt is stopped when its time
        expires. With the default refinement setting, assessment of a completed
        attempt can finish after the budget. With refinement enabled, both raw
        and refined candidates must finish their geometry screen before the deadline.
    random_seed : int or None, default=0
        Starting seed for PDBFixer. None chooses a fresh seed. PDBFixer
        starts at seed 1 when given zero and increments the seed on each
        attempt. The deterministic ProMod3 profile uses no seed and accepts
        zero or None. PATCHR uses one seed in the interval 0 to 2**32 - 1
        for the entire batch.
    clash_distance : quantity or str, default='0.18 nm'
        Positive distance cutoff for close nonbonded heavy-atom pairs.
    refinement : {'OpenMM'} or None, default=None
        Experimental PATCHR fallback. If the raw shortlist has no admissible
        candidate, try restrained minimization of its L candidates in provider
        order, using the remaining ``max_seconds``. Requires OpenMM in the
        environment running MolSysMT.
    skip_digestion : bool, default=False
        Skip argument digestion for already validated inputs.

    Returns
    -------
    dict
        ``candidates`` holds distinct complete heavy-atom payloads ready for
        ``add_missing_residues`` and their assessments. The candidate atom and
        group maps describe a temporary assembled system. ``report`` records
        all attempts, the provider, the budget, the source flanks and the
        indices of candidates that pass the geometry screen. When refinement
        is requested, ``report["refinement"]`` records its outcome and attempts.
        The first admissible refinement is appended to the raw candidates and
        identifies its parent through ``refinement_of_candidate_index``.

    Raises
    ------
    ArgumentError
        If the gap, budget, detection report, cutoff or refinement setting is invalid.
    StructuralInconsistencyError
        If the observed flanks or required coordinate and chemical domains
        are absent or incompatible.
    NotImplementedMethodError
        If the requested engine is unsupported.
    LibraryNotFoundError
        If a library required by the selected route is unavailable.

    Notes
    -----
    Install the optional provider in the Conda environment running MolSysMT.
    Candidate generation runs in a subprocess using the current interpreter.
    The supplied molecular environment stays fixed in Cartesian space. Make periodic
    chains whole before selecting this profile. PDBFixer uses a separate
    process for each attempt. ProMod3 transports the selected chain's heavy
    atoms by PDB to one process and assesses its shortlist against the
    original coordinates and full environment. Its provider report records
    the transport maps, database hashes, scoring parameters and versioned
    software. If that process times out, the entire unfinished batch is lost.
    PATCHR receives only the observed chain with the requested gap masked.
    Observed modified amino acids require a recognized standard parent and
    their CCD entry in the model cache. MolSysMT checks that predictions
    preserve their component identities at the mapped positions.
    MolSysMT fits each prediction to up to two groups on each observed flank
    and screens the transferred loop in the original environment. PATCHR uses
    local model assets from ``BOLTZ_CACHE`` (default ``~/.boltz``) and an empty
    MSA. Its report includes model confidence, input and output hashes, and
    the fit. Allow time for GPU model startup, for example with a 150-second
    budget. An unfinished batch provides no candidates.
    Raw candidates within a maximum heavy-atom displacement of 0.0001 nm are
    reported as duplicates.

    The OpenMM fallback only moves the new loop. It uses AMBER14 with TIP3P
    water, restraints on peptide omega and L Cα volumes, and a CPU minimizer
    capped at 350 iterations per graft. OpenMM hydrogen preparation also runs
    on CPU inside the same subprocess to preserve the fixed coordinates.
    Unsupported disconnected groups remain
    fixed as obstacles and in the final geometry screen. The fallback stops at
    the first admissible refinement, leaving all raw candidates available.
    Each completed minimization reports whether the mobile force RMS met the
    tolerance and includes both force values in kJ/(mol*nm).

    The screen requires every new C–N link to lie within the MolSysMT
    distance interval, adjacent angles from 90 to 150 degrees and zero
    close nonbonded pairs involving the inserted atoms. The contact screen
    includes heavy atoms and atoms with missing elements.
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

    .. versionadded:: 0.24.0
    """
    caller = "molsysmt.build.model_missing_loop"
    if engine not in {"PDBFixer", "ProMod3", "PATCHR"}:
        raise NotImplementedMethodError(method=engine, caller=caller)
    if refinement is not None and (engine != "PATCHR" or refinement != "OpenMM"):
        raise ArgumentError(
            "refinement", caller=caller, message="OpenMM refinement requires PATCHR."
        )
    if engine == "ProMod3" and random_seed not in (0, None):
        raise ArgumentError(
            "random_seed",
            caller=caller,
            message="The deterministic ProMod3 profile uses no seed.",
        )
    if engine == "PATCHR" and random_seed is not None and not 0 <= random_seed < 2**32:
        raise ArgumentError(
            "random_seed",
            caller=caller,
            message="The PATCHR seed must be in the interval 0 to 2**32 - 1.",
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
        refinement,
    )
