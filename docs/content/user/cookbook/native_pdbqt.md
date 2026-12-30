(cookbook-native-pdbqt)=
# Reading and writing prepared PDBQT

The experimental `file:pdbqt` and `string:pdbqt_text` forms read a rigid
receptor, ligand with a balanced ROOT/BRANCH tree, or homogeneous MODEL ensemble. They require no RDKit,
Meeko or Vina installation. A string is explicit: prepend `pdbqt_text:` to its
raw contents. Raw text without that prefix is not promised as PDBQT; its
PDB-like atom records can otherwise be confused with ordinary PDB.

For a multi-MODEL docking ensemble, use
{func}`molsysmt.form.file_pdbqt.read_poses` with the known prepared source and its
completed export map. It validates every pose and imports only returned
coordinates onto that known chemical graph. Missing source atoms require an
explicit retained-subsystem policy; absent H never inherit original positions.
See {ref}`Tutorial_Read_PDBQT_Poses`. Generic form queries/conversions below
retain only the partial chemistry declared in PDBQT.
For coordinate blocks without a complete ensemble array, use the
{ref}`PDBQT handler <Tutorial_Form_PDBQTFileHandler>`. Use
`PDBQTFileHandler(path, storage_mode='indexed')` for source-bound disk reads;
file-form iterators choose this mode automatically. Opening validates every
model. Full coordinate/text/native results and known-source pose reading remain
materialized outputs; use block queries for large raw-coordinate ensembles.

To trace those atoms back through H generation and nonpolar-H merging, use
{func}`molsysmt.element.atom.compose_atom_maps` with the completed preparation,
projection, writer and pose reports in order. It distinguishes direct coordinate
correspondence from a merged atom's representative and leaves generated atoms
without an original source index. See {ref}`Tutorial_Compose_Atom_Maps`.

To change native names before preparation, for example `H1291`, explicitly call
{func}`molsysmt.build.project_atom_names` with `target_form='file:pdbqt'` before
serialization. Its native output retains the entire atom/structure axes, and
`return_report=True` supplies a reversible label map for the composition chain.
Valid names are reserved before invalid selected names are replaced; the writer
still rejects invalid unselected names and other unsupported fields. Apply this
before template-sensitive charge assignment, whose binding may otherwise become
invalid. If you only need different labels in the exported file, use
`output_presentation` below; it leaves the bound native chemistry unchanged. No implicit truncation, charge rebinding or new calculation occurs.
See {ref}`Tutorial_Project_Atom_Names`.

`msm.get_form()` confirms the declared `pdbqt_text:` representation through its
own detector without trying the unrelated RDKit SMILES parser. This recognition
does not validate PDBQT syntax or chemistry: reading/conversion still checks the
payload and its supported profile. See {ref}`Tutorial_Get_form`.

## Reading explicit data

Use `msm.get(source, partial_charge=True, atom_ff_type=True)` on a PDBQT
path, explicit text or open handler. Both arrays follow source atom order.
The first contains the written charges in elementary charge units. The
second contains the AutoDock labels. For repeated poses, select structures
when reading positions and B factors. The two mechanical arrays remain
one value per source atom.

If you already have a prepared source and only need new geometry, use the
{ref}`mapped coordinate projection <Tutorial_Project_Prepared_PDBQT>` through
the file/text adapter or `PDBQTFileHandler.project_coordinates()`. It preserves
the original non-coordinate atom fields and torsion tree, including charge
precision. Require explicit length units, all-atom correspondence and a
disposition for stale score remarks. Source and output hashes/maps are returned;
atomic file output avoids a full result string. Native copy/set/write remains
appropriate when the native writer's explicit canonical normalization is
acceptable. Neither route reassigns chemistry or evaluates a score.

For a complete chemically declared ligand, classify torsion candidates with
{func}`molsysmt.chemical_states.get_rotatable_bonds`, inspect its versioned criteria
and exclusions, then choose active source bond indices and call
{func}`molsysmt.chemical_states.get_rigid_fragments`. The resulting fragment graph is
unrooted; the docking workflow must still choose ROOT, branch orientation,
retained atom mappings and TORSDOF. See {ref}`Tutorial_Rotatable_Bonds`.
This calculation cannot run on a PDBQT read's partial graph: prepared PDBQT
supplies declared branch edges, not complete covalent chemistry.

The input in this recipe is a **previously prepared** ligand. It must already
carry valid AutoDock4 labels and finite partial charges.

```python
import molsysmt as msm
from molsysmt.form.file_pdbqt import get_torsion_tree

source = 'prepared_ligand.pdbqt'
tree = get_torsion_tree(source)
molsys, report = msm.convert(source, to_form='molsysmt.MolSys',
                            discard_torsion_tree=True, return_report=True)
data = msm.get(source, element='atom', atom_type=True, atom_ff_type=True,
               partial_charge=True, coordinates=True, output_type='dictionary')
coordinates = data['coordinates']
labels = data['atom_ff_type']
charges = data['partial_charge']
```

Coordinates become native lengths through PyUnitWizard and charges are native
values in elementary charge. Atom serials become string IDs; atom indices
follow source line order, independently of serial values. Atom names,
residue/chain identity, present occupancy and B factors are retained. B factors
are explicitly read as angstrom squared and converted to native area units.
`atom_type` is a chemical element decoded from the declared AutoDock label;
`atom_ff_type` retains the label. An `A` label does not create a separate
stored aromaticity assignment.

Only BRANCH endpoints provide declared covalent bonds, with unknown orders.
The graph is marked **partial** even for a rigid receptor containing no
BRANCH records. Absence of a listed edge does not mean absence of a chemical
bond. Formal charges, aromaticity and implicit hydrogen assignments are not
inferred. Graph-dependent scientific tools requiring complete connectivity
must obtain that chemistry from another explicit source.

### Checking a ligand with generated W sites

When the prepared file contains AutoDock `W` rows, call
`data = msm.form.file_pdbqt.read_hydrated_poses(path)` first. Use
`data["physical_pdbqt_text"]` for the atom queries above. Inspect
`data["report"]["input_row_to_physical_atom_index"]` before joining
external values. A `None` marks a generated site. A polar hydrogen
can follow that site, so trimming the final rows can lose real atoms.
See {ref}`Tutorial_Read_PDBQT_Poses` for the pose and branch maps.

## Keeping the tree separately

The torsion tree has schema `molsysmt.pdbqt-torsion-tree@1`. It contains the
exact source `atom_ids` axis, packed `fragment_atom_indices` and
`fragment_offsets`, oriented `branch_atom_pairs` and `branch_fragment_pairs`,
`root_fragment_index=0`, `torsdof` and explicit evidence. Branch pairs use
**indices**, not atom serial IDs. The child endpoint belongs to the child
fragment. TORSDOF is the source value and need not equal the number of active
BRANCH records. The dictionary has detached NumPy arrays, with no hidden
mutation of the source. A rigid receptor without ROOT yields `None`.

Native MolSys has no general torsion-tree domain. A full ligand conversion
therefore requires explicit `discard_torsion_tree=True`; save the tree
separately first. Reduced Topology, Structures and MolecularMechanics
projections omit format metadata by default. Attribute queries use those
reduced projections without requiring authorization to discard an entire
MolSys result. The string adapter offers the equivalent public
`molsysmt.form.string_pdbqt_text.get_torsion_tree` tool.

## Writing supplied assignments

```python
msm.convert(molsys, to_form='roundtrip.pdbqt',
            typing_scheme='autodock4', torsion_tree=tree)
payload = msm.convert(molsys, to_form='string:pdbqt_text',
                      typing_scheme='autodock4', torsion_tree=tree)
```

The writer requires exactly one selected structure, topology, atom names,
by default unique canonical integer string atom IDs in `[1, 99999]`, explicit partial
charges and supported AutoDock4 labels matching the chemical elements. Supply
`typing_scheme='autodock4'` explicitly. `torsion_tree=None` requests rigid
receptor layout; a supplied tree requests ligand layout. Do not omit a saved
ligand tree when you intend to preserve its flexibility.

The tree must partition the selected atom inventory, connect every fragment
to ROOT without cycles, and match the **exact atom ID order**. If complete
native chemistry is present, branches and rigid fragments are checked against
that graph using {func}`molsysmt.chemical_states.get_rigid_fragments`. The writer
neither infers nor chemically classifies rotatable bonds.

Serialization converts lengths explicitly to angstroms, including under a
non-default unit policy. Coordinates and charges use three decimal places;
occupancy and B factors use two. Rooted tree traversal may reorder atoms;
retained serial IDs provide correspondence. Output atom records use ATOM.
Validation finishes before opening the destination. Unsupported assignments,
field overflows, missing data and stale trees raise clear errors.

## Presenting output without changing the source

Pass `output_presentation` to either native PDBQT writer, including through
`msm.convert()`. It changes serialized fields, retaining native IDs, names,
chemistry, hierarchy and assignment bindings. This also works when the native
small molecule has no groups or chains. Serialized group labels do not create
native membership.

```python
presentation = {
    'atom_serials': 'consecutive',
    'group_names': 'LIG', 'group_ids': '1', 'chain_ids': 'A',
    'occupancy': 1.0,
    'b_factor': msm.pyunitwizard.quantity(0.0, 'angstrom**2'),
}
payload, atom_map = msm.convert(molsys, to_form='string:pdbqt_text',
    typing_scheme='autodock4', torsion_tree=tree,
    output_presentation=presentation,
    remarks=['REMARK DOCKINGMT_ATOM_TYPES {"profile":"autodock4"}'],
    return_atom_map=True)
```

`atom_serials='preserve'` is the default. `'consecutive'` numbers atoms in the
actual written traversal order, including reordered tree fragments. Explicit
serial vectors must contain unique canonical integer labels in `[1, 99999]`.
An explicit serial policy allows arbitrary original source IDs, without
replacing them. Optional `atom_names`, `group_names`, `group_ids`, `chain_ids`,
`occupancy` and `b_factor` accept a scalar or an original-input-atom vector.
Vectors follow the source axis **before selection**; native extraction selects
and sorts that axis before tree traversal. A vector with only the selected
length is invalid unless that is the complete input axis. Atom names are at
most four printable characters, group names three, group IDs four canonical
integer characters, and chain IDs one. Values must fit their fixed columns;
there is no implicit truncation. Use the naming builder for automatic naming
policy, or provide your own explicit output labels.

B factors require a squared-length quantity and are converted to angstrom
squared. Occupancy is dimensionless. Overrides must be finite real values;
`None` explicitly clears either optional field. Omitted keys preserve native
data. Charges, types and geometry cannot be overridden through presentation.

`remarks` accepts complete printable ASCII `REMARK ...` lines, up to 4096
characters per line and 64 KiB in total, counting line endings. Newlines,
control characters and the provider's reserved `MOLSYSMT_` namespace are
rejected. Caller lines follow any original/derived assignment provenance and
precede the atom/tree records. They do not replace scientific attribution.

The completed `molsysmt.atom_export@1` map separates original source IDs/names
from written serials/names and preserves actual traversal correspondence.
Its SHA-256 covers **final UTF-8 bytes**, including all remarks; file output
writes those bytes without platform newline translation. Do not append lines
or relabel the file after completing its map. Compose this map with preparation
reports and use it with the known-source pose reader; that reader checks the
written labels and restores the original retained source axis. Invalid input
is rejected before opening a destination, including an existing file.

## Hydrogen and loss policy

To combine already prepared native systems, use {func}`molsysmt.basic.merge`.
Partial charges and parameter labels are retained along the combined selected
atom axis when present in every contributing input; a missing column is cleared
with a warning. No typing or charge calculation runs during merging. Scalar
mechanics settings come from the first input. Original named assignment reports
are invalidated with a warning when combining inputs or selecting atoms; their
source graphs are not a joint calculation. Inspect the combined parameters
before writing PDBQT. The H5MSM 1.0 default can retain supported mechanics columns
and reports; explicit 0.5 cannot.

{func}`molsysmt.basic.add` with `keep_ids=True` also preserves explicit native
chain IDs and names. Duplicate chain IDs remain valid labels for distinct chain
indices; selected source chains retain their labels after remapping. The PDBQT
writer projects those retained IDs into the chain field without repairing or
renaming them. Use `keep_ids=False` only when local ID regeneration is intended.
Direct native `MolSys.add` and `Topology.add` validate that boolean without
requiring `skip_digestion=True`; ordinary public calls should keep digestion enabled.

When adding a subset of a prepared native source, provide unique atom indices.
The added atoms follow ascending source-index order, consistently across names,
coordinates, chemical assignments, connectivity and mechanical columns. For
example, `selection=[2, 0]` adds source atoms 0 then 2; it is not a permutation.
Structure indices retain their supplied order and repetitions. Inspect these
axes before creating an export map; see {ref}`Tutorial_Add`.

Every source hydrogen is retained. Parsing and writing do not prepare chemistry,
merge nonpolar hydrogen atoms, aggregate charges or assign parameter labels.
For an explicitly prepared chemical graph, use
{func}`molsysmt.build.assign_partial_charges` and
{func}`molsysmt.build.assign_autodock_atom_types` to attach named assignments.
These experimental operations require their documented chemical prerequisites
and optional providers; they do not make a partial PDBQT graph complete.
Choose graph-based torsion candidates separately with
{func}`molsysmt.chemical_states.get_rotatable_bonds`. No assignment runs during conversion.
Hydrogen merging with explicit projection and charge-conservation maps remains
tracked in [MolSysMT #223](https://github.com/uibcdf/molsysmt/issues/223).

A native projection drops arbitrary REMARK records and the ATOM/HETATM record
kind. Writing native data cannot preserve the complete chemical graph, bond
orders, general mechanics settings, structures beyond one structure, or named
interactions. Inspect {func}`molsysmt.basic.get_conversion_report` or use
`return_report=True`. `strict=True` rejects known losses; authorization to
omit a tree does not disable strict mode. Reports are conservative and do not
claim exhaustive auditing of native PDBQT output. Explicit
`format_version='0.5'` does not persist MolecularMechanics: that writer rejects
a system with nonempty mechanics before creating a file, including one containing
PDBQT labels or partial charges. It does not silently omit them.

File/string identity bridges preserve the original payload, including remarks,
trees, line endings and atom order. Rigid subsets are supported through native
projection. Tree subsets require explicit remapping through the native writer;
the adapter rejects implicit tree projection. Homogeneous MODEL ensembles can
be read as documented above; native writing still selects exactly one structure.
Flexible-receptor BEGIN_RES, alternate locations, insertion codes, macrocycle
glue types, hydrated-ligand pseudoatoms and custom labels remain unsupported.

## Saving prepared values

The default H5MSM 1.0 writer preserves supported stored parameter columns and
assignment reports. This transports the supplied values; it does not make the
partial graph complete or certify an unknown assignment. Keep the typed torsion
tree and original PDBQT separately: MolSys has no general torsion-tree domain.

```python
msm.h5msm.write(molsys, 'prepared_values.h5msm')
stored = msm.h5msm.read('prepared_values.h5msm')
stored_types = msm.get(stored, element='atom', atom_ff_type=True)
stored_charges = msm.get(stored, element='atom', partial_charge=True)
assert list(stored_types) == list(labels)
assert list(stored_charges) == list(charges)
```

## Format references

The supported layout follows the
[AutoDock4.2.6 manual](https://autodock.scripps.edu/wp-content/uploads/sites/56/2021/10/AutoDock4.2.6_UserGuide.pdf)
and was checked against [Vina's PDBQT parser](https://github.com/ccsb-scripps/AutoDock-Vina/blob/develop/src/lib/parse_pdbqt.cpp).
These are format references, not method names or required software providers.

## Projecting nonpolar hydrogens explicitly

The writer continues to retain every atom supplied to it. Apply the separate
{func}`molsysmt.build.merge_nonpolar_hydrogens` operation when you explicitly
want an H/HD type-driven reduction with charge transfer. It returns an independent
MolSys and optional source/retained/merged maps, preserving the original named
charge calculation as provenance of a derived assignment. Unknown parent H
inventories and missing chemistry remain errors.

Both native PDBQT outputs accept `return_atom_map=True`: the return becomes
`(destination_or_text, map)`. The `molsysmt.atom_export@1` map records actual
written order and serials, source indices, ROOT order/first atom, oriented
branches, charge precision and payload SHA-256. These completed facts are
separate from the preflight conversion report. Default output is unchanged.
See {ref}`Tutorial_Merge_Nonpolar_Hydrogens` for map composition, units, original
versus derived provenance, explicit name projection and serialization examples.
Maps describe the prepared input; earlier H generation retains its own history.
No pose reader or implicit H-coordinate reconstruction is introduced here.
