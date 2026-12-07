# Viewers and Visualization

`molsysmt.basic.view()` dispatches to MolSysViewer. The distribution requires
MolSysViewer and imports it lazily when constructing a view.

## Viewer objects as forms

MolSysMT registers `molsysviewer.MolSysView` as a Tier 1 form. Its adapter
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
