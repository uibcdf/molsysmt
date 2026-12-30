(user-foundations-support-viewers)=
# Viewers

Open an interactive MolSysViewer scene with `msm.view(molsys)`.

## Supported 3D Rendering Backends

| Viewer Backend | Description | Environment | Support Level |
| :--- | :--- | :--- | :--- |
| **MolSysViewer** | Native web-based 3D visualization widget | Jupyter Notebook, JupyterLab, Web | Native |

The MolSysMT 0.26.0 review uses `molsysviewer.viewer.View` for a molecular
scene. The registered form is `molsysviewer.View`. The MolSysViewer 0.26.0
tag still exposes `MolSysView`. For this review use the
[MolSysViewer development source](https://git.uibcdf.org/MolI/molsysviewer/src/commit/c64e35f061f4220ce9bd47bf5b15652cbde1793b)
and verify that `from molsysviewer.viewer import View` succeeds in the
notebook kernel.

Omitting `viewer` uses MolSysViewer. An explicit `viewer=None` reads
`msm.configure.default_viewer`. If MolSysViewer is unavailable, `msm.view()`
raises a dependency diagnostic.

`msm.view()` and `msm.view(None)` create an empty workspace. Without a source,
`selection` and `structure_indices` can be `'all'`, `None` or flat empty sequences;
expressions and explicit indices have no source axis and are rejected before
creation. With a molecular source, its extraction and backend loading requirements
still apply. The caller owns the returned widget and closes it when finished.
Python construction is distinct from browser rendering and session persistence.

## Molecular tools

The optional MolSysMT tools addon exposes molecular calculations alongside the
scene. In Studio → Add-ons, select **MolSysMT**. Its **Structures** tools distinguish
user-declared atom correspondences from
sequence-derived component alignment. Those operations edit molecular coordinates
or create independent systems; camera movement changes only the presentation.
Review identifies the molecular scope before confirmation. Native tools retain
scientific ownership, units and prerequisites. See
{ref}`user-tools-molsysviewer-sequence-fit` for the sequence workflow and its
reference-memory limits.
