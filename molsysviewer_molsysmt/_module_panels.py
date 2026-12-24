"""Studio navigation organized by the public MolSysMT modules."""

import json
from importlib import import_module
from secrets import token_urlsafe

from molsysviewer import AddonPanelWidget

_EDITORS = {
    "geometry": ("._geometry_panel", "_GeometryPanel"),
    "chemistry": ("._chemistry_panel", "_ChemistryPanel"),
    "analysis": ("._analysis_panel", "_AnalysisPanel"),
}

_MODULE_ESM = r"""
export function render({ model, el }) {
  let active, cleanup;
  const abort = new AbortController();
  const body = document.createElement('div');
  if (Object.keys(groups).length > 1) {
    const label = document.createElement('label');
    label.className = 'msm-module-group';
    label.append('Tools');
    const select = document.createElement('select');
    select.dataset.toolGroup = '';
    for (const [id, group] of Object.entries(groups)) {
      select.add(new Option(group.title, id));
    }
    select.addEventListener('change', () => {
      if (!active) return;
      const group = select.value;
      select.value = active.group;
      model.send({
        type: 'action',
        id: 'switch_group',
        payload: { group, activation: active.activation },
      });
    }, { signal: abort.signal });
    label.append(select);
    el.append(label);
  }
  el.append(body);

  function mount(message) {
    if (message.type !== 'task_group') return;
    const { group, activation, state_key: stateKey } = message;
    cleanup?.();
    active = message;
    const select = el.querySelector('[data-tool-group]');
    if (select) select.value = group;
    const listeners = new Map();
    const editorModel = {
      get: key => model.get(stateKey)?.[key] ?? model.get(key),
      set: (key, value) => model.set(stateKey, { ...model.get(stateKey), [key]: value }),
      on(event, receive) {
        if (event === 'msg:custom') {
          const scoped = packet => {
            if (packet?.activation === activation) receive(packet);
          };
          listeners.set(receive, scoped);
          model.on(event, scoped);
        } else {
          model.on(event, receive);
        }
      },
      off(event, receive) {
        model.off(event, listeners.get(receive) ?? receive);
        listeners.delete(receive);
      },
      send(message) {
        model.send({
          ...message,
          id: group + '.' + message.id,
          payload: { ...message.payload, activation },
        });
      },
      presentation_destinations: () => model.presentation_destinations?.(),
      present_view: (...args) => model.present_view(...args),
    };
    cleanup = renderers[group]({
      model: editorModel, el: body, scope: { title, tasks: groups[group].tasks },
    });
  }

  model.on('msg:custom', mount);
  return () => {
    abort.abort();
    model.off('msg:custom', mount);
    cleanup?.();
    el.replaceChildren();
  };
}
"""

_MODULE_CSS = """
.msm-module-group { display: grid; gap: 0.25rem; margin: 0.65rem; }
"""


class _ModulePanel(AddonPanelWidget):
    def __init__(self, view=None, **kwargs):
        self._group = self._activation = self._editor = None
        self._editor_types = {}
        for key in self.groups:
            path, name = _EDITORS[key]
            self._editor_types[key] = getattr(import_module(path, __package__), name)
        self.read_only_actions = ("switch_group",) + tuple(
            f"{group}.{action}"
            for group, editor in self._editor_types.items()
            for action in editor.read_only_actions
        )
        super().__init__(view=view, **kwargs)
        self._css = "\n".join(
            [_MODULE_CSS, *(editor._css for editor in self._editor_types.values())]
        )
        self._esm = self._renderer()

    def _renderer(self):
        groups = {
            name: {"title": label, "tasks": tasks}
            for name, (label, tasks) in self.groups.items()
        }
        sources = [
            f"const title = {json.dumps(self.title)};",
            f"const groups = {json.dumps(groups)};",
            "const renderers = {};",
        ]
        for group, editor in self._editor_types.items():
            source = editor._esm.replace(
                "export function render(", "function render(", 1
            )
            sources.append(
                f"renderers[{json.dumps(group)}] = (() => {{\n{source}\nreturn render;\n}})();"
            )
        return "\n".join([*sources, _MODULE_ESM])

    def on_mount(self, view, *, skip_digestion=False):
        group = self.state.get(f"studio_{self.module}_group")
        if not isinstance(group, str) or group not in self.groups:
            group = next(iter(self.groups))
        self._mount_editor(view, group)

    def _mount_editor(self, view, group):
        editor = self._editor_types[group](view=view)
        editor._addon_name = self._addon_name
        editor._editor_key = f"studio_{self.module}_{group}"
        editor._allowed_tasks = self.groups[group][1]
        activation = token_urlsafe(12)
        self._group, self._activation, self._editor = group, activation, editor

        def send(message, buffers=None):
            if self._editor is editor:
                self.send({**message, "activation": activation}, buffers=buffers)

        editor.send = send
        self.send(
            {
                "type": "task_group",
                "group": group,
                "activation": activation,
                "state_key": editor._editor_key,
            }
        )
        editor.on_mount(view)

    def on_unmount(self, view, *, skip_digestion=False):
        editor = self._editor
        self._group = self._activation = self._editor = None
        if editor is None:
            return
        try:
            editor.on_unmount(view)
        finally:
            del editor.send
            layout = getattr(editor, "layout", None)
            editor.close()
            if layout is not None and layout is not editor:
                layout.close()
            editor._view = None

    def handle_action(self, view, action_id, payload, *, skip_digestion=False):
        if (
            self._editor is None
            or view is not self._view
            or view.closed
            or not isinstance(action_id, str)
            or not isinstance(payload, dict)
            or payload.get("activation") != self._activation
        ):
            return
        if action_id == "switch_group":
            group = payload.get("group")
            if isinstance(group, str) and group in self.groups and group != self._group:
                self.on_unmount(view)
                self.set_state({f"studio_{self.module}_group": group})
                self._mount_editor(view, group)
            return
        group, _, action = action_id.partition(".")
        if group == self._group and action:
            arguments = {
                key: value for key, value in payload.items() if key != "activation"
            }
            self._editor.handle_action(view, action, arguments)


class _BuildPanel(_ModulePanel):
    module = "build"
    title = "Build"
    description = (
        "Construct systems, assess preparation needs and prepare molecular chemistry."
    )
    groups = {
        "chemistry": (
            "Preparation and construction",
            (
                "peptide",
                "water_cell",
                "bioassembly",
                "solvate",
                "ions",
                "coverage",
                "terminals",
                "protonation",
                "heavy",
                "add_hydrogens",
                "infer_bonds",
                "add_bonds",
                "terminal_cappings",
                "remove_hydrogens",
                "autodock_types",
                "partial_charges",
            ),
        ),
    }


class _TopologyPanel(_ModulePanel):
    module = "topology"
    title = "Topology"
    description = "Inspect the amino-acid sequence of selected molecular groups."
    groups = {"analysis": ("Sequence", ("sequence",))}


class _StructuresPanel(_ModulePanel):
    module = "structure"
    title = "Structures"
    description = "Transform and compare structures or measure their geometry."
    groups = {
        "geometry": (
            "Transformations",
            ("translate", "rotate", "center", "fit", "sequence", "axes"),
        ),
        "analysis": (
            "Measurements",
            (
                "distances",
                "minimum",
                "maximum",
                "neighbors",
                "contacts",
                "vectors",
                "angles",
                "torsions",
                "rmsd",
                "least_rmsd",
                "gyration",
                "rmsf",
                "pca",
                "secondary_structure",
            ),
        ),
    }


class _ChemicalStatesPanel(_ModulePanel):
    module = "chemical_states"
    title = "Chemical States"
    description = "Inspect bonds, connected blocks and rings in a chemical state."
    groups = {"analysis": ("Connectivity", ("bonds", "blocks", "rings"))}


class _PBCPanel(_ModulePanel):
    module = "pbc"
    title = "PBC"
    description = "Assign a periodic cell, wrap coordinates or unwrap a trajectory."
    groups = {"geometry": ("Periodicity", ("cell", "wrap", "unwrap"))}


class _PhysChemPanel(_ModulePanel):
    module = "physchem"
    title = "PhysChem"
    description = "Inspect chemical assignments and compute physicochemical properties."
    groups = {
        "analysis": (
            "Properties",
            ("mass", "reference_charge", "hydrophobicity", "polarity", "sasa"),
        ),
        "chemistry": ("Chemical inventory", ("chemistry", "hydrogens")),
    }


class _MolecularMechanicsPanel(_ModulePanel):
    module = "molecular_mechanics"
    title = "Molecular Mechanics"
    description = "Inspect the physical model, calculate energies and forces, or minimize coordinates."
    groups = {
        "analysis": (
            "Model and measurements",
            (
                "model_recipe",
                "potential_energy",
                "energy_terms",
                "forces",
                "mechanical_dof",
            ),
        ),
        "geometry": ("Minimization", ("minimize",)),
    }


class _InteractionsPanel(_ModulePanel):
    module = "interactions"
    title = "Interactions"
    description = "Calculate and inspect molecular interactions with explicit scientific criteria."
    groups = {
        "analysis": (
            "Interaction detection",
            (
                "interaction_hbonds",
                "interaction_disulfides",
                "interaction_ionic",
                "interaction_hydrophobic",
                "interaction_halogen",
                "interaction_metal",
                "interaction_pi_pi",
                "interaction_cation_pi",
                "interaction_water",
            ),
        ),
    }


MODULE_PANELS = (
    _BuildPanel,
    _TopologyPanel,
    _StructuresPanel,
    _ChemicalStatesPanel,
    _PBCPanel,
    _PhysChemPanel,
    _MolecularMechanicsPanel,
    _InteractionsPanel,
)
