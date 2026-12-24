# Viewers and Visualization

`molsysmt.basic.view()` dispatches to MolSysViewer. The distribution requires
MolSysViewer and imports it lazily when constructing a view.

## Viewer objects as forms

The coordinated migration uses the concrete class `molsysviewer.viewer.View`,
also exported as `molsysviewer.View`. Use `molsysviewer.View` in `to_form`
and expect the same spelling from `get_form`. The former class and form
names are retired. `molsysviewer.Viewer` manages a collection of views.
For molecular operations, pass an individual view. Static documentation
can still return `IframeMarkup` under the same form key.

## Checking a coordinated source change

Exchange the two full commit SHAs and run the
[pair check](../devtools/scripts/check_viewer_pair.py) once from MolSysMT
in the development environment. The following example uses the two
integrated revisions for [PR #772](https://git.uibcdf.org/MolI/molsysmt/pulls/772).

```bash
python devtools/scripts/check_viewer_pair.py \
  80f95425ad47db168479063a34a450aea33d84ef \
  90eca46799ae115c74dd46228911ac63d292993c
```

The script reads both committed trees from local clones and removes its
working copies. Use `--viewer-root` for a checkout outside the sibling
directory. The default Linux wheel comes from the [shared data area](shared_development_data.md).
When native inputs change, pass `--wheel` with its adjacent `SHA256SUMS`
and `source-head.txt`. The script checks the wheel and producer checksums
and compares the Rust build inputs. It runs the MolSysViewer 181L contract
in both import orders, the panel controls and the three add-on preflights.

Share the printed receipt directory or use `--receipt` to select a new
directory. The JSON summary, pytest-receptor events and JUnit record the
source check. Add focused tests for the changed behavior. Coordinate the
two updates and compare the published trees with the receipt. Repeat the
check if either tree changes. Track CI pins and installed compatibility
under [#49](https://git.uibcdf.org/MolI/molsysmt/issues/49).

## Form operations

MolSysMT registers `molsysviewer.View` as a Tier 1 form. Its adapter
exposes conversion, `get`, `extract`, `copy`, `append_structures`, and attribute
getters. Consult the public delivery and parity tests for the capabilities and
fidelity of a specific workflow.

## State and fidelity

Viewer state can diverge from the source through selection, trajectory slicing,
interactive edits, representation state, or lossy serialization. Claims that a
viewer is a transparent molecular system require tests for:

- topology and structure retrieved from the current view;
- selection and frame ordering;
- mutations and edits in both directions where supported;
- unit and identifier preservation;
- behavior after widget disposal or backend disconnection.

Visual representations, colors, cameras, and UI selections are not molecular
attributes unless an explicit schema says so.

## Failure behavior

Unavailable viewers should fail with an actionable dependency/capability error.
Notebook rendering and browser success are separate from Python backend
correctness. Headless tests, widget integration tests, and browser tests provide
different evidence and should be reported separately.

The native MolSysViewer integration and legacy-addon migration contract are in
[molsysviewer_addon.md](molsysviewer_addon.md). No separate MolSysMT addon is
required or advertised by current-source packages.
