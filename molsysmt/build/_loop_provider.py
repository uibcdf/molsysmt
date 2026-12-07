"""Run a loop provider with a parent-owned time budget and result file."""

import json
import os
import subprocess


def run(command, directory, timeout, *, environment=None):
    env = os.environ.copy()
    if environment is not None:
        env.update(environment)
    for key in (
        "OPENMM_CPU_THREADS",
        "PM3_OPENMM_CPU_THREADS",
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    ):
        env[key] = "1"
    log_path = directory / "provider.log"
    result_path = directory / "result.json"
    result_path.unlink(missing_ok=True)
    try:
        with log_path.open("wb") as log:
            process = subprocess.run(
                command,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=timeout,
                env=env,
                check=False,
            )
    except subprocess.TimeoutExpired:
        return {"status": "time_budget"}
    except OSError as error:
        return {"status": "provider_error", "message": str(error)}

    if process.returncode:
        with log_path.open("rb") as log:
            log.seek(max(0, log_path.stat().st_size - 2048))
            lines = log.read().decode(errors="replace").strip().splitlines()
        return {
            "status": "provider_terminated"
            if process.returncode < 0
            else "provider_error",
            "message": lines[-1] if lines else f"Provider exit {process.returncode}.",
        }
    try:
        result = json.loads(result_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {
            "status": "provider_error",
            "message": "The provider did not write a valid result.",
        }
    if not isinstance(result, dict):
        return {
            "status": "provider_error",
            "message": "The provider result must be a JSON object.",
        }
    return {"status": "modelled", **result}
