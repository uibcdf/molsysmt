(Tutorial_Apply_Hydrogen_Addition)=
# Transferring selected hydrogen positions

Use {func}`molsysmt.build.apply_hydrogen_addition` to attach new hydrogens
to a copy of the system that entered OpenMM. A pH placement can interleave
hydrogens with existing atoms and renumber atoms. Select parents by position
on the original native MolSys. Supply one structure and one chemical state.

```python
import molsysmt as msm
import numpy as np

source = msm.convert(msm.systems["Met-enkephalin"]["met_enkephalin.pdb"],
                     selection='atom_type != "H"')
addition = msm.build.add_missing_hydrogens(
    source, engine="OpenMM", pH=7.4, return_report=True
)
projected = msm.build.apply_hydrogen_addition(
    source, addition, parent_selection="group_index == 0",
    attribute_policy={"occupancy": "preserve", "b_factor": "preserve"},
    return_report=True,
)
output = projected["molecular_system"]
report = projected["report"]
attached = report["attached_output_atom_indices"]
assert len(attached) > 0 and len(report["skipped_addition_atom_indices"]) > 0
assert set(output.topology.atoms.iloc[attached].group_index) == {0}
n = source.get_n_atoms()
np.testing.assert_array_equal(
    msm.pyunitwizard.get_value(output.structures.coordinates, to_unit="nm")[:, :n],
    msm.pyunitwizard.get_value(source.structures.coordinates, to_unit="nm"),
)
```

For a complete transfer use `parent_selection="all"`. A partial selection
deliberately leaves other groups unchanged. Check the hydrogen inventory and
chemical state of the full system before parameterization. A parent gains
all of its new H once, in placement order. An empty selection returns an
independent copy with status `unchanged` and a history entry.

## Using a relaxed pose

Keep both inputs unchanged. Provide `coordinates=` as a separate length
quantity in the complete order of `addition["molecular_system"]`, including
all original atoms and all generated H. Accepted shapes are `(1, n, 3)`
and `(n, 3)`. If a physical model reordered particles, map the positions
back first. Array dimensions alone cannot prove that correspondence.
Only attached H use the supplied coordinates. Check bond geometry if the
relaxation also moved their parents.

The placement report carries fingerprints of the inventory, chemical graph,
coordinates and correspondence. Regenerate a placement that predates this
evidence. Fingerprints check consistency within the workflow. They cannot
authenticate an arbitrary external report.

## Reading the two maps

| Report field | Input axis | Output axis |
| --- | --- | --- |
| `atom_map` | Original native system | Projected native system |
| `addition_atom_map` | Full hydrogenated system | Projected native system |

Both maps support {func}`molsysmt.element.atom.compose_atom_maps`.
In the first inverse map, new H have position `-1`. In the second forward
map, excluded H have position `-1`. The paired vectors
`generated_addition_atom_indices` and `generated_parent_source_atom_indices`
describe all proposed H. Compare `attached_addition_atom_indices`,
`attached_output_atom_indices` and `skipped_addition_atom_indices` to see
which positions were transferred. The original atom IDs stay unchanged.
{ref}`Terminal attachment <Tutorial_Add_Terminal_Atoms>` assigns fresh IDs
and one single covalent bond per new H. Its observation policy applies.
The report includes coverage for both occupancy and B factors.
Check `dropped_attributes` for atom assignments, particle parameters and
saved sets after attaching H. An empty selection keeps the original model
on a detached copy. See [mechanical data after attachment](add_terminal_atoms.md#checking-mechanical-data-after-attachment).

The resulting ChemicalStates history contains the terminal attachment and
the projection with both maps. H5MSM preserves the original operation axes.
With `return_recorda=True`, read the bounded decision summary from
`view.operations[0]["outputs"]["hydrogen_projection"]`.

Projection cannot change heavy-atom bonds, move old H, assign formal
charges or implement a tautomer change. Selected parents carrying nonzero
virtual H counts need fixed-state materialization first. Review proposed
variants separately. The placement is a source of coordinates, and
acceptance remains a decision for the caller.

:::{admonition} API documentation
{func}`molsysmt.build.apply_hydrogen_addition`
:::

:::{versionadded} 1.0.0
:::
