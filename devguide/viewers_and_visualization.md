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

For source review, pair this change with MolSysViewer
`9e122d84ddce7163a13e4767506ffb4690dcbbab` on Forgejo. Run
`tests/integration/test_molsysmt_view_contract.py` from that revision
in both import orders and check the MolSysMT
[form tests](../tests/form/molsysviewer_View/test_extract.py) and
[add-on tests](../tests/molsysviewer_molsysmt/test_read_tools.py).
Before integration, update the routine CI source pin to a compatible
commit available on GitHub. Establish the first compatible package versions
with the installed pair and align the runtime requirements on both sides.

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
