# Temporary environments and caches

Follow the [MolSysSuite temporary-resource policy](../MOLSYSSUITE_GUIDE.md#temporary-development-resources).

## Choosing a location

- Keep repository changes in the checkout for `main` or the relevant Forgejo
  work branch. This includes code, documentation and versioned fixtures.
- Put reusable development inputs kept outside Git in the
  [shared data area](shared_development_data.md). For example, use it for
  large reference datasets and exact artifacts used in more than one
  developer's validation.
- Keep regenerable caches and temporary files in Git-ignored paths in the
  checkout when local storage is convenient. Examples include pytest and
  Ruff caches and short-lived test outputs. Use disk-backed scratch for
  disposable environments and large builds or tests. In Ixtlilton, use a
  named run directory under the operator's private
  `/fast_data_2/scratch/<user>/`.

## Before a disposable build or validation run

1. Choose a new run directory and a separate location for the results and
   receipts that must survive cleanup.
2. Set the tool's environment prefix, cache and scratch paths explicitly.
   For example, use `conda create --prefix "$run_dir/env"` for a disposable
   environment and choose a run-specific `--basetemp` for pytest when the
   workload needs disk-backed scratch.
3. For benchmarks and qualification runs, record the source commit, input
   and dependency identities, the command, and the output locations. Check
   which paths the tool actually uses before starting a large build or test.

The following example sets paths for a one-off Ixtlilton shell. Use the
variables that apply to the selected tool.

```bash
scratch_root="/fast_data_2/scratch/$(id -un)"
run_dir=$(mktemp -d "$scratch_root/molsysmt-qualification.XXXXXXXX")
mkdir -p "$run_dir/tmp" "$run_dir/conda-pkgs" "$run_dir/xdg-cache"
export TMPDIR="$run_dir/tmp"
export CONDA_PKGS_DIRS="$run_dir/conda-pkgs"
export MAMBA_ROOT_PREFIX="$run_dir/mamba"
export CARGO_TARGET_DIR="$run_dir/cargo-target"
export XDG_CACHE_HOME="$run_dir/xdg-cache"
```

## At the end of a run

1. Confirm that the launcher and its child processes have exited.
2. Keep the result or failure report, the commands, the environment
   specification, the input hashes and any exact package that a receiving
   check still requires. Verify the retained files before removing their
   working copies.
3. Remove disposable prefixes, extracted packages, compiler outputs and
   caches after their last required use, including those under an ignored
   checkout path. Review failed and interrupted runs in the same way and
   keep the relevant diagnostics.
4. For a resource needed by a later run, record its exact path, owner,
   purpose and removal condition in the working record. Review it when that
   run closes. For a shared environment or package cache, follow its owner's
   cleanup process.

## Reviewing older directories

Balance the need for an exact receipt against the cost of retaining an
installed environment. An explicit package manifest and a preserved wheel
or Conda archive can often replace an entire finished environment. Inspect
old directories by exact path and check for links from retained environments
to a cache before removing it. For worktrees, preserve local changes and
required receipts, then use Git's worktree commands.
