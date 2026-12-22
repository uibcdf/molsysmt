# OpenFF

Form adapters for OpenFF in-memory classes and objects.

| Class | Description |
| :--- | :--- |
| [Molecule](openff_Molecule.ipynb) | Form adapter for `Molecule` |
| [Topology](openff_Topology.ipynb) | Form adapter for `Topology` |

Use {func}`molsysmt.basic.convert` with the complete atom inventory in source
order when converting directly between these two forms. Converting a Molecule
to Topology keeps the requested conformers in one contained molecule. Converting
a Topology containing one Molecule back copies its embedded conformers by
default. An explicit structure selection addresses the single position set
exposed by the Topology. Check `return_report=True` for an omitted periodic box.

```{eval-rst}
.. toctree::
   :maxdepth: 1
   :hidden:

   Molecule <openff_Molecule.ipynb>
   Topology <openff_Topology.ipynb>
```
