# OpenMM

Form adapters for OpenMM in-memory classes and objects.

(Tutorial_OpenMM_periodic_box_export)=
## Exporting a periodic box

OpenMM expects a lower-triangular periodic basis with bounded tilts.
For an already aligned native system, choose `box_basis="reduce"`
to send an equivalent basis to OpenMM.

```python
topology = msm.convert(
    molsys,
    to_form="openmm.Topology",
    structure_indices=0,
    box_basis="reduce",
)
```

The same option is available when converting native `MolSys` to
`Modeller`, `System`, `Context` or `Simulation`. Select the structure
whose box you want to export. For standalone `molsysmt.Topology`, pass
a length quantity as `box`. The default `box_basis="preserve"` forwards
the selected box to OpenMM as supplied.

The export uses the same Cartesian axes and keeps the source system
independent of the engine object. Position rows in native `Modeller`,
`Context` and `Simulation` exports follow the exported atom order.
Use {ref}`the basis reduction report <Tutorial_Reduce_triclinic_box>`
when you also need the correspondence for fractional positions or images.

| Class | Description |
| :--- | :--- |
| [AmberInpcrdFile](openmm_AmberInpcrdFile.ipynb) | Form adapter for `AmberInpcrdFile` |
| [AmberPrmtopFile](openmm_AmberPrmtopFile.ipynb) | Form adapter for `AmberPrmtopFile` |
| [CharmmCrdFile](openmm_CharmmCrdFile.ipynb) | Form adapter for `CharmmCrdFile` |
| [CharmmPsfFile](openmm_CharmmPsfFile.ipynb) | Form adapter for `CharmmPsfFile` |
| [Context](openmm_Context.ipynb) | Form adapter for `Context` |
| [GromacsGroFile](openmm_GromacsGroFile.ipynb) | Form adapter for `GromacsGroFile` |
| [GromacsTopFile](openmm_GromacsTopFile.ipynb) | Form adapter for `GromacsTopFile` |
| [Modeller](openmm_Modeller.ipynb) | Form adapter for `Modeller` |
| [PDBFile](openmm_PDBFile.ipynb) | Form adapter for `PDBFile` |
| [Simulation](openmm_Simulation.ipynb) | Form adapter for `Simulation` |
| [State](openmm_State.ipynb) | Form adapter for `State` |
| [System](openmm_System.ipynb) | Form adapter for `System` |
| [Topology](openmm_Topology.ipynb) | Form adapter for `Topology` |

```{eval-rst}
.. toctree::
   :maxdepth: 1
   :hidden:

   AmberInpcrdFile <openmm_AmberInpcrdFile.ipynb>
   AmberPrmtopFile <openmm_AmberPrmtopFile.ipynb>
   CharmmCrdFile <openmm_CharmmCrdFile.ipynb>
   CharmmPsfFile <openmm_CharmmPsfFile.ipynb>
   Context <openmm_Context.ipynb>
   GromacsGroFile <openmm_GromacsGroFile.ipynb>
   GromacsTopFile <openmm_GromacsTopFile.ipynb>
   Modeller <openmm_Modeller.ipynb>
   PDBFile <openmm_PDBFile.ipynb>
   Simulation <openmm_Simulation.ipynb>
   State <openmm_State.ipynb>
   System <openmm_System.ipynb>
   Topology <openmm_Topology.ipynb>
```
