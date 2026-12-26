# Devtools and CI

## Local developer toolbox (`devtools/tests/`)

The primary local workflow lives in `devtools/tests/`. It wraps `pytest` and
`coverage` with a `Makefile` designed for interactive analysis.

Run from that directory:

```bash
cd devtools/tests
make help           # full target + variable reference
```

### Core test and coverage targets

| Target | Description |
|--------|-------------|
| `make test` | Run the full suite (tests + doctests in `molsysmt/basic/`). `peptide_parity` tests are auto-deselected. |
| `make coverage` | Same as `test` with terminal output + writes `coverage.json` and `coverage.xml`. |
| `make coverage-html` | Run tests with coverage and generate `htmlcov/index.html`. |
| `make coverage-open` | Generate the HTML report and open it in the browser. |
| `make coverage-json` | Force a fresh run: deletes `coverage.json` and regenerates it. |
| `make slowest` | Show the slowest pytest items (`--durations=25`). |

Key variables (overridable on the command line):

| Variable | Default | Description |
|----------|---------|-------------|
| `TEST_DIR` | `../../tests` | Unit test root |
| `DOCTEST_DIR` | `../../molsysmt/basic` | Doctest source root |
| `NPROC` | `14` | Workers for `pytest-xdist` (`-n`) |
| `DIST_MODE` | `loadfile` | `pytest-xdist` distribution mode |
| `PACKAGE` | `molsysmt` | Package passed to `--cov` |

`peptide_parity` tests are auto-deselected at collection time by
`tests/conftest.py` (via `pytest_collection_modifyitems`) unless the mark is
explicitly requested with `-m`.  No flag needs to be added to the command line
— the deselection is transparent.  To run the parity suite explicitly:

```bash
pytest -m peptide_parity tests/build/build_peptide/test_build_peptide_molsysmt_MolSys.py
# or via the shell helper:
devtools/tests/run_tiers.sh peptide_extended
```

### Coverage analysis targets

All analysis targets reuse an existing `coverage.json` if present (with a
notice printed to the terminal). Use `make coverage-json` to force a fresh run
first.

| Target | Description |
|--------|-------------|
| `make coverage-hotspots` | Show the N lowest-coverage files. `HOTSPOT_TOP=15`, `SUBPACKAGE=` |
| `make coverage-packages` | Aggregate coverage by subpackage. `PACKAGE_DEPTH=1` |
| `make coverage-top` | Print total (depth 0) then depth-N breakdown. |
| `make coverage-map` | Hierarchical textual coverage map. `MAP_DEPTH=2`, `SORT=coverage\|name` |
| `make coverage-markdown` | Generate `coverage_summary.md` + `coverage_summary.json`. |

Common workflows:

```bash
make coverage-hotspots SUBPACKAGE=molsysmt.form   # worst files in form/
make coverage-packages PACKAGE_DEPTH=2            # e.g. molsysmt.form.file_pdb
make coverage-top PACKAGE_DEPTH=2
make coverage-map MAP_DEPTH=3 SORT=name
make coverage-markdown HOTSPOT_TOP=20
```

### Threshold checking and history

| Target | Description |
|--------|-------------|
| `make coverage-check` | Validate against thresholds in `coverage_thresholds.json`. |
| `make coverage-diff` | Compare current `coverage.json` against a baseline file. |
| `make coverage-history` | Append the current summary to `coverage_history.json`. |
| `make coverage-history-report` | Print the last N rows from `coverage_history.json`. |

The thresholds in `coverage_thresholds.json` are aspirational targets for the
1.0.0 stabilization pass (75% overall, 80–85% for core subpackages). They are
**not** enforced automatically — use `make coverage-check` manually to gauge
progress.

### Module/test association analysis

```bash
make module-test-map    # produces module_test_map.json
make module-test-gaps   # print modules with no associated tests (heuristic)
```

The matching is heuristic (path/name similarity). Use this to find areas that
have no test file at all — not as a proof of full coverage.

### CI pipeline target

```bash
make ci NPROC=12
```

Runs `coverage.json → coverage-markdown → coverage-check → coverage-history →
module-test-map` in sequence. Intended for manual periodic snapshots, not as an
automated gate.

### CI mirror targets

These targets reproduce locally what the GitHub Actions workflows do:

| Target | Description |
|--------|-------------|
| `make smoke` | Run the four selected smoke files. Mirrors `ci-smoke.yaml`. |
| `make weekly` | Full suite with coverage — produces `coverage.xml` and `junit.xml`. Mirrors `ci-weekly.yaml`. |
| `CODECOV_TOKEN=<token> make upload-codecov` | Upload `coverage.xml` to Codecov manually. See procedure below. |

The hosted smoke workflow runs those four files on ordinary pushes. A deliberate
`[skip ci]` commit bypasses push CI and enters the nightly backlog until a full
Linux matrix succeeds. The 00:17 `America/Mexico_City` schedule checks that
backlog; the Monday 09:00 UTC schedule always runs the full matrix. To inspect
the backlog decision without starting three long test jobs, dispatch
`ci-weekly.yaml` with `probe_backlog=true`. A plain manual dispatch still runs
the full matrix. A probe only verifies the decision and never clears backlog.

### Manual Codecov upload procedure

Use this when you want to update the Codecov report without waiting for the
weekly CI run (e.g. after a significant coverage improvement).

**Requirements:**
- `codecov-cli` installed: `pip install codecov-cli`
- The org-level token stored in LastPass under `"codecov/token"`

**Step 1 — generate coverage.xml from the repo root:**

```bash
make weekly
```

`make weekly` runs pytest from the repo root so that paths in `coverage.xml`
are repo-root-relative. **Do not use `make coverage`** for this — it can
produce absolute local paths that Codecov cannot map to GitHub files.

**Step 2 — push any pending commits:**

Codecov must be able to find the commit SHA on GitHub before it can associate
the report with it.

```bash
git push
```

**Step 3 — upload:**

```bash
CODECOV_TOKEN=$(lpass show --password "codecov/token") make upload-codecov
```

The target runs `codecovcli upload-process` with:
- `--sha` / `--branch` auto-detected from the local git state
- `--git-service=github`
- `--network-root-folder=.` — normalises any residual absolute paths in the XML
- `--disable-search` — only uploads `coverage.xml`, ignores other files

**Step 4 — verify:**

The command prints a URL such as:

```
https://app.codecov.io/github/uibcdf/molsysmt/commit/<sha>
```

Allow ~30 seconds for Codecov to process the upload. Open the URL to confirm
the report appears.

**Why the local number differs from Codecov:**

Codecov blends line coverage and branch coverage into its reported percentage.
The local `make coverage-top` shows line coverage only. A ~5% gap between the
two is normal. Running `make weekly` after adding `relative_files = True` to
`.coveragerc` further reduces the gap by ensuring paths map correctly.

### Cleanup

```bash
make clean     # removes htmlcov/, .coverage, coverage.json, coverage.xml,
               # junit.xml, and summary files.
               # coverage_history.json is intentionally kept (persistent record)
```

---

## Tiered test helpers (`devtools/tests/run_tiers.sh`)

A lightweight shell script for focused test subsets:

```bash
devtools/tests/run_tiers.sh smoke            # 4-file fast gate
devtools/tests/run_tiers.sh build_topology   # peptide build + topology logic
devtools/tests/run_tiers.sh peptide_extended # 40-sequence LEaP parity suite
```

The `peptide_extended` tier is equivalent to running:
```bash
pytest -m peptide_parity tests/build/build_peptide/test_build_peptide_molsysmt_MolSys.py
```

---

## What each gate actually checks

A gate is only worth what it refuses. Classified by whether it can be satisfied *only* by
the property it protects (**intent**) or also by output shaped to match it (**form**):

| Gate | Class |
| --- | --- |
| `validate_form_adapters.py` — declared attribute against a real delivery route | intent |
| `validate_demo_assets.py` — actual HDF5 hierarchy against `demo_manifest.json` | intent |
| `validate_dependencies.py` — absence of real top-level soft imports | intent |
| `check_rust_hot_paths.py` — absence of libm rounding in kernel inner loops | intent |
| `audit_conversion_fidelity.py` — discovered edge set against the accepted-debt baseline | intent |
| `validate_api_stability.py` — every AST-discovered export classified | intent on coverage, form on the classification |
| `validate_function_tiers.py` — declared tiers against the stability registry | consistency; inherits the above |
| `validate_scientific_evidence.py` — every stable API classified, cited node defined | intent on coverage, form on the evidence: it confirms the test exists, not that it passes |
| `validate_citation.py` — exact agreement across the citation surfaces | consistency; form on the values |
| `validate_devguide.py` — front matter, vocabularies, links, indexes, `guard` path exists | form |
| `validate_course.py` — manifests, toctrees, labels, numbering | form, and the contract is structural |
| `validate_resources.py` — resource-manifest schema | form, and the contract is structural |
| `validate_docstrings.py` — signature fidelity plus content and example checks on registered functions | Detects known empty templates and missing calls. Reviewers assess the explanation. |

Form is the right class where the contract *is* structural — the course layout and the
resource manifests are exactly that. It is the wrong class where the record is supposed
to carry meaning, and the consequence is measured: one generated sweep supplied 8,810
conforming, empty parameter descriptions and the earlier `validate_docstrings.py` passed
on all of them. The validator now rejects empty descriptions, name restatements, the
generated return placeholder and non-informative `object` parameter types on
registered stable and experimental functions. It also looks for an unskipped
call in a doctest. Reviewers still judge scientific usefulness. See
[`archive/resolved_bugs/validators_that_check_form_instead_of_intent_admit_conforming_emptiness.md`](archive/resolved_bugs/validators_that_check_form_instead_of_intent_admit_conforming_emptiness.md),
uibcdf/molsysmt#196, uibcdf/molsysmt#197, and the rule in the root `AGENTS.md`.

To check actual calls and results, run the [public example tests](../devtools/tests/public_api_examples.py)
explicitly in a development environment with the example providers installed,
including OpenFF Interchange. Each distinct function gets an empty example
namespace and a temporary working directory. The test observes entry into the
public callable, so a dead branch or a method with the same name cannot pass
by itself. A documented rejection can finish in argument validation before
reaching an engine. Positive engine validation belongs to the scientific
tests. The examples share the interpreter and its imported modules.

```bash
python devtools/scripts/validate_docstrings.py
python -m pytest --receptor=llm devtools/tests/public_api_examples.py
```

Keep this table current when a gate is added or its assertions change. It is judgement
applied to a read of each validator's assertion set, not a generated artifact.

---

## Active CI (GitHub Actions)

The repository currently contains these testing and validation workflows:

### `ci-devguide.yaml` — developer-guide changes

- Trigger: changes to `devguide/`, its validator, or the workflow itself.
- Runs: `python devtools/scripts/validate_devguide.py` without installing
  scientific dependencies.
- Purpose: reject broken local links, machine-specific paths, and references to
  retired developer-guide filenames.

### `ci-smoke.yaml` — on every push / PR to `main`

- Trigger: push or PR to `main` (skipped if commit message or PR title contains
  `[skip ci]`, or PR branch contains `skip-ci`). Also dispatchable manually.
- Matrix: `ubuntu-latest`, Python `3.13` only.
- Timeout: 15 minutes.
- Runs: `devtools/tests/run_tiers.sh smoke` (~4 tests).
- Also runs: `python devtools/scripts/validate_form_adapters.py`, including the
  explicit-tier completeness check and attribute-delivery debt ratchet.
- Purpose: fast signal that nothing is catastrophically broken.
- Concurrency: cancels in-progress runs on the same ref.

### `ci-weekly.yaml` — weekly and skipped-commit recovery

- Trigger: Monday 09:00 UTC, manual dispatch, and a conditional nightly
  schedule at 00:17 `America/Mexico_City`.
- The nightly decision compares `main` with the last successful run whose
  Linux 3.11–3.13 full-test steps all passed. It runs the complete matrix if
  any intervening commit used a GitHub CI-skip marker. A missed schedule, a
  failed matrix, or uncertainty about GitHub history leaves the backlog due;
  the next night tries again. A manual dispatch always runs the full matrix.
- Matrix: `ubuntu-latest` × `{3.11, 3.12, 3.13}`.
- Timeout: 180 minutes per combination.
- Python 3.13 also runs `release_gate.py`, including bundled-data integrity,
  so a skipped data change is covered by the nightly recovery.
- Runs the Scientific Truth Suite as an explicit early gate after importing and
  reporting the resolved MDTraj and MDAnalysis versions. The test environment
  includes both external oracles, so this gate must not rely on optional skips.
- Runs: full suite with `--cov=molsysmt --cov-report=xml --junitxml=junit.xml`.
- Coverage and test results uploaded to Codecov from the Python `3.13` run only.
- Supported Python versions: `3.11`, `3.12`, and `3.13`.

### `ci-full.yaml` — every PR and manual pre-release dispatch

- Trigger: every pull request to `main`, plus manual dispatch for a release
  candidate. Every PR runs the full matrix; no author-based CI bypass is used.
- PRs use the controlled MolSysViewer commit pinned in the routine CI. Manual
  release dispatch still requires the exact MolSysViewer candidate SHA.
- `PR full suite` is the stable aggregate job to require in branch protection.
  A skipped PR workflow remains pending and cannot satisfy that check.
- Matrix: `(ubuntu-latest + macos-15 arm64)` × `{3.11, 3.12, 3.13}` = 6 combinations.
- Timeout: 180 minutes per combination.
- Runs: `pytest -q --color=yes --junitxml=junit.xml` (no coverage upload).
- Purpose: validate all supported platforms before release candidates.

### `ci-rust-wheels.yaml` — native distribution gate

- Trigger: manual dispatch for the complete release matrix; pull requests that
  affect the native build run the Linux x86_64 boundary.
- Builds one `cp311-abi3` wheel for Linux x86_64 immediately. Its artifact
  starts the Python 3.11–3.13 public installed-runtime smokes and NumPy-floor
  checks without waiting for slower portability runners.
- Builds Linux aarch64, macOS arm64, and Windows x86_64 in parallel.
  Their installed-extension checks complete the four-platform matrix.
- Runs Rust formatting, Clippy, unit, security, dependency, and license checks,
  plus a source-distribution round trip.
- Keeps normal pytest and the installed public-runtime validator authoritative;
  Conda publication is a separate delivery track.

Before dispatching the complete matrix, build a clean local wheel and run
`devtools/scripts/validate_installed_molsysmt.py` from outside the checkout in
an isolated environment containing the controlled hard sibling sources. The
environment should deliberately omit optional packages such as OpenMM. This
preflight exercises form discovery as well as representative conversion,
selection, geometry, PBC, PCA, SASA, and topology operations. It cannot replace
the platform matrix, but it detects shared installed-runtime defects before
the slowest native runner completes.

### Other validation and delivery workflows

- `ruff.yaml` runs the configured Ruff correctness checks on Python changes.
- `benchmarks.yml` compares a benchmark run with the stored baseline on pull
  requests. It installs the compiled source checkout editably with the source-CI
  Rust toolchain, since benchmark modules explicitly import checkout sources.
  Fresh-process reference guards execute before timings. The runner prints
  interpreter/package/backend origins and H5 existence/classification before
  converting the complete reference; a missing backend fails explicitly. This
  is source evidence, not installed-package qualification. Because hosted runners
  are noisy, investigate a failure before treating a 15% delta as a deterministic
  regression. See [the #539 record](archive/resolved_bugs/benchmark_reference_h5_conversion_fails_in_ci.md).
- `test_import.yaml` provides a manually dispatched import check.
- `sphinx_docs_to_gh_pages.yaml` builds and publishes documentation.
- `build_and_upload_conda_packages.yaml` builds Conda packages when dispatched. Its
  `target` input accepts either all four supported native platforms or one platform, so a failed
  platform can be rebuilt and published without repeating successful ones.

MolSysMT adopts the pinned `gh-run-receptor` 0.6.1 contract through
`.github/gh-run-receptor.yaml` (uibcdf/gh-run-receptor#5). The build, Conda ABI3 test,
Rattler experiment, and staging-validation workflows select the Conda profile by exact
path. Only `validate_conda_staging.yaml` requires all four native platforms: the other
three workflows deliberately support a one-platform dispatch, so declaring a fixed
four-platform expectation for them would turn a valid targeted retry into a false
failure. Validate client rules with `gh run-receptor config check` and inspect each path
with `config explain` before changing them.

The smoke, full, weekly, developer-guide, bundled-data, Rust-wheel, Ruff, and import
workflows select the CI profile by exact path (uibcdf/gh-run-receptor#6). This profile
groups repeated failed-step signatures in compact output but leaves every job in JSON and
never turns a GitHub CI failure into `PARTIAL`.

The Sphinx/GitHub Pages workflow selects the documentation profile by exact path
(uibcdf/gh-run-receptor#8). The profile preserves every step in JSON and treats its
combined Sphinx-to-Pages action as one indivisible `build_deploy` evidence unit.

The Zenodo verification workflow selects the release profile by exact path
(uibcdf/gh-run-receptor#9). The profile preserves event, observed ref, and exact SHA while
distinguishing a successful archive-verification step from an external query performed by
the receptor. Conda publication remains on the Conda profile.

### Python version policy

Package metadata and release workflows support Python **3.11–3.14**. Python
3.10 is outside the package contract and must not be reintroduced into package
classifiers, `requires-python`, Conda build matrices, or support badges.

### Skipping CI

Internal maintainers may put `[skip ci]` on a direct push when rapid iteration
matters. The ordinary choice is to omit it and get the short smoke signal.
GitHub's skip markers suppress push and PR workflows, so they must not be used
on a PR. Omit them when preparing a release candidate. An already recorded
producer carrying a marker can qualify through an explicitly authorized manual
route only when every mandatory gate is executed and verified for that exact
commit and its installed artifacts. Preserve its original identity and artifact
bytes/digests; the marker neither waives gates nor disqualifies complete evidence.
The nightly Linux full matrix detects skipped
commits since the last successful full run and retries after any failure.
The weekly full matrix runs regardless of skip markers. Scheduled workflows
can be delayed or dropped, so the detector uses a successful-run watermark
rather than a calendar-day window. A red nightly run remains red; it is not
converted into a passing CI status.

### Release validation scripts (run manually)

- `devtools/scripts/validate_dependencies.py`
- `devtools/scripts/validate_devguide.py`
- `devtools/scripts/validate_resources.py`
