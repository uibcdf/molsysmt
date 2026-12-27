(Tutorial_Get_Conversion_Report)=
# Getting conversion reports

*Inspecting detected information loss before requesting a conversion.*

{func}`molsysmt.basic.get_conversion_report`, also available as
`msm.get_conversion_report`, inspects the source using the same preflight as
`msm.convert(..., strict=True)` and `msm.convert(..., return_report=True)`.
It reads source files as needed and returns a report without writing the
destination or changing the source's molecular data.

:::{versionadded} 1.0.0
:::

:::{admonition} API documentation
:class: dropdown

{func}`molsysmt.basic.get_conversion_report`
:::

## Choosing the destination

Supply a supported form name or a filename, including a `pathlib.Path`.
The destination need not exist; an existing destination is never overwritten.
Supply a list of targets to receive a list of reports in the same order.
An empty target list returns an empty report list.

You can use the usual `selection`, `structure_indices` and `syntax` arguments
to inspect the requested subset. Structure indices are indices, not IDs.
The source may be any supported form or a composition of forms.

## Reading the report

Each immutable {class}`molsysmt.basic.ConversionReport` includes `from_form`,
`to_form`, `outcome`, `issues`, `audited_scopes` and `is_exhaustive`.
Use `is_lossy` to check whether any losses were detected. Issue records identify
the attribute, kind, scope and reason. Check `outcome` separately for
`rejected`. For example, a native or OpenMM topology alone lacks
the partial charges and force-field types needed for PSF output.
The report lists both fields with kind `missing_input`. No file is written.

An `equivalent` or `exact` outcome without exhaustive coverage does not prove
that every source detail survives. The report also does not prove that an
adapter exists, its optional dependencies are installed, or its writer accepts
every value. Request the actual conversion after reviewing the report.

Converter-specific options such as `ctfile_version` and `discard_properties`
remain arguments of `convert`; the report query does not interpret them. For
example, you can inspect SD property loss without first authorizing its discard,
but a later SDF conversion still requires explicit authorization.

## Checking a sequence projection

For `molsys = "amino_acids_3:AceAlaGlyNme"`,
`msm.get_conversion_report(molsys, to_form="string:amino_acids_1")`
reports a `terminal_capping` loss. With `selection=[1, 2]`, the selected
groups already fit the one-letter alphabet. The report becomes
`equivalent` and strict conversion yields `"AG"`. An incomplete three-letter
code prevents native construction and yields `rejected`.

FASTA and PIR files and Biopython records require whole-record conversion.
A structure selection on a sequence also yields `rejected`. When you request
plain sequences from a file, check for `record_header` loss. Check the
`source_metadata` scope before exporting an annotated record to FASTA or PIR.
For example, spaces in a FASTA identifier can shorten the ID on readback.
PIR can store the protein class, but exporting a protein fragment as a
generic protein changes its type code from `F1` to `P1`.
These checks cover selected metadata fields. Inspect `is_exhaustive` before
relying on a report for other fields.

## Checking intermediate losses

An OpenFF Molecule can pass atom map labels directly to RDKit. An OpenFF
Topology reaches RDKit through MolSys, where those labels are lost.
The report checks the selected atoms against the route available for
that source. A later adapter cannot recover a missing label from the
atom index. See the {ref}`paired exports <Cookbook_OpenFF_routes>`.

The SMILES and RDKit routes to OpenFF reject selected atoms with explicit
isotopes. A charged RDKit graph needs a complete, finite partial charge
series for the atoms that reach OpenFF. A cut can create implicit hydrogens
that would lack assigned charges. Check for a rejected `partial_charge`
before exporting. The report also identifies hydrogen expansion and
nonpositional conformer IDs.

On direct SMILES exports, inspect the omitted conformers and assigned
charges under the same atom selection. The standalone preview uses
reader defaults. To audit an explicit `remove_hs=True` request, use
`msm.convert(..., return_report=True)` as in the
{ref}`SMILES comparison <Cookbook_SMILES_H>`.

When exporting to MolSysBuilder, also check for partial charges. A
charge of zero is an assignment. An atom with no assigned value has
no charge to lose. To see which adapters ran, request
`return_recorda=True` on the conversion and inspect
`view.operations[0]["outputs"]["conversion_path"]` on the returned
Recorda view. A preflight query alone runs no destination writer.

For a {ref}`ParmEd Structure <Tutorial_Form_parmed_Structure>`, check
`source_metadata` for lost insertion codes and `molecular_mechanics` for
omitted assignments. A typed bond can lose its force constant while its
chemical bond order survives. An interaction contributes to this check
when you keep all its atoms. A pair of atoms you excluded from the
selection is different from an exclusion stored in the force field.
See the {ref}`pentalanine comparison <Cookbook_ParmEd_projection>`.

For {ref}`direct ParmEd files <Cookbook_ParmEd_files>`, inspect atom
and group renumbering, omitted insertion codes, charge rounding and
PSF segment labels. A PSF has no coordinates. A default MOL2 export
keeps just the first structure and omits an all-zero charge column.
The audit is partial. A writer can still reject invalid field widths,
a missing assignment or a group collision.

On reading a PSF into MolSys, `particle_mass` identifies a different
loss. The reader keeps charges and type labels but omits the PSF mass
column. A later PSF export from MolSys uses element reference masses.
Keep the original file if you need the supplied masses.

## Selecting a chemical state for OpenMM

When converting a native MolSys to OpenMM, the default uses the source's reference
chemical state. Use `chemical_state=2` to select state index 2, or
`chemical_state="structure"` to follow the selected structures' association. The
association must resolve to one state across the selection. For example, to
export the topology associated with structure index 3 and inspect the result:

```python
topology, report = msm.convert(
    molsys, to_form="openmm.Topology", structure_indices=3,
    chemical_state="structure", return_report=True,
)
report.chemical_state_index
```

The resulting topology uses the chosen state's stored bonds and formal charges.
For OpenMM System, Context, and Simulation, the force field still supplies the
mechanical parameters. If it cannot parameterize the selected graph, the
conversion raises an error that identifies the selected state. The source
retains its complete state inventory and its structure associations.

## Retaining naming context

Group labels and their declared vocabulary are distinct information. Native
inventories, their supported typed dictionaries and H5MSM carry the versioned
`group_naming_schemes` declaration. PDB, other label-only representations and
coordinate-only projections do not. Their reports contain an `unsupported`
issue for `group_naming_schemes` in the `topology` scope when selected groups
have a declaration. `convert(strict=True)` rejects that loss before creating
or replacing the destination. Ordinary conversion retains its existing policy
of permitting loss; inspect its returned report when fidelity matters.

You can supply `from_naming_scheme` to audit a prospective source declaration
with the same spelling and meaning as in `convert`. Existing selected declarations
must agree with it. The query does not assign it to the source. An unknown
vocabulary is not inferred from a group label, Python class or file format.
Empty selections and undeclared selected groups do not invent a loss of known
metadata merely because another, unselected group has a declaration.

Known declarations can be lost even when the target keeps the same label. A
same-format foreign conversion with an explicit source interpretation therefore
does not inherit the exhaustive byte-copy claim of an ordinary file identity
conversion. This scope does not certify every foreign adapter or chemical method.
The executed {ref}`Tutorial_Group_Name_Code` demonstrates naming preflight.

## Retaining interaction evidence

Named analyses are represented information even when they contain no occurrences.
A target without their storage reports an `interactions` loss in that scope.
When an explicit source convention adds a previously missing declaration,
MolSysMT's existing lifecycle policy invalidates attached evaluated interaction
coverage on the independent result. Preflight reports this as `invalidation`,
including structures evaluated without occurrences. Strict conversion refuses
before publication; ordinary conversion keeps its existing invalidation policy.
The original source and its analysis snapshots stay unchanged.

Matching declarations do not invalidate analyses. Coverage outside the selected
structures, or an already unevaluated analysis, does not create an invalidation
loss in the selected output. The metadata preflight inspects coverage without
expanding interaction occurrence columns; other report scopes can still read
source data. Neither this query nor conversion recalculates interactions.

:::{seealso}
:class: dropdown

- {ref}`cookbook-native-sdf` for an SDF preflight workflow.
- {func}`molsysmt.basic.convert` for strict loss rejection and actual conversion.
:::
