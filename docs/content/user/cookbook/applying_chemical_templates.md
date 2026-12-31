(Cookbook_Applying_Chemical_Templates)=
# Applying an explicit chemical template

*Preserving a molecular pose while filling declared missing chemical assignments.*

A ligand loaded from coordinates can have a useful pose and an incomplete chemical
description. Start with {ref}`Tutorial_Chemical_Readiness`, retain the ligand's
original indices when extracting it, and choose a prepared template independently.
The {ref}`template tutorial <Tutorial_Chemical_Templates>` demonstrates the complete
workflow with an independent methanol donor/acceptor control and optional RDKit
template construction. This narrative recipe records the decisions for real inputs.

:::{versionadded} 1.0.0
:::

Reading a local `.cif.gz` through `msm.convert()` uses independent temporary
storage without modifying the source directory. Concurrent preparation jobs can
read the same source file; no manual decompression beside it is needed.
Temporary storage must be available, and parsing remains eager.

For a native CIF/BinaryCIF input, pass `get_missing_bonds=False` to
`msm.convert()` when the workflow must inspect only supported deposited bond
declarations. The option also reaches compressed files and public identifier
acquisition. It disables the reader's template, terminal-H, peptide-link and
geometric additions, preserving explicit orders on every mapped edge even if
other atoms remain unmatched. The resulting graph remains partial. This is a
reading policy, not template application, protonation or chemical preparation;
keep the subsequent template/state decisions explicit.

Before isolating a group for template matching, check which stored bonds
lead outside it. Call `msm.get(molsys, element="group", selection=[i],
bond_index=True, inner_bond_index=True)` for group index `i`. If the returned
lists are `incident` and `internal`, then `sorted(set(incident[0]) -
set(internal[0]))` gives the crossing bond indices on this chemical state.
Inspect those endpoints on the original system before extraction. An empty
difference only describes the available graph.

Before assigning a charge from a template, read the original values with
`msm.get(molsys, element="atom", selection=indices, formal_charge=True)`.
Keep each known zero. On an OpenMM or MDTraj topology a missing charge
appears as `None` at its atom position. A native system can also return
`None` for the entire field when the column is absent. Inspect the
selected rows even when `msm.has_attribute(molsys, "formal_charge")` is
true, since a single known value suffices. A missing bond label leaves
aromaticity unknown. Keep atom and bond assignments separate.

When checking a labelled atom after applying a template, request
`isotope=True` on the same atom indices. The stable mass number must
survive a change of chemical state. Preserve an unknown mass number
as `None`.

(cookbook-ccd-reference-template)=
## Choosing a CCD reference

The generic {ref}`CCD factory <Tutorial_Get_Chemical_Template>` supplies a
coordinate-free template without a consumer-side parser or chemistry-transfer
loop. The following pattern uses previously acquired local files; you must
select the actual component and review the reference state for your experiment.

```python
import molsysmt as msm

molsys = msm.convert('complex.cif', to_form='molsysmt.MolSys',
                     get_missing_bonds=False)
selected = msm.select(molsys, selection='group_name == "BTN"')
definition = msm.physchem.get_chemical_template('BTN', source='BTN.cif')
correspondence = msm.topology.get_atom_name_correspondence(
    definition['template'], reference_molecular_system=molsys,
    reference_selection=selected)
assessment = msm.physchem.assess_chemical_template(
    molsys, selection=selected, template=definition['template'],
    atom_correspondence=correspondence,
    template_provenance=definition['template_provenance'])
```

Check the construction report and `assessment['status']` before calling
`apply_chemical_template()` with these same arguments. The name correspondence
uses full input indices, with template indices first; it is not proof of chemical
identity. Repeated component labels need an explicitly narrower selection.
Conflicting source charges, different graphs or incomplete reference declarations
must not be overwritten to make the assessment pass. The default
`require_same_graph` remains active; graph completion is a separate explicit choice.

If the descriptor check rejects every map, inspect
`definition["report"]["descriptor"]["chemistry_conflicts"]` when present.
Use the witness atom IDs to compare the original declarations with the
perceived values. Stop before application when they disagree. Normalizing
bond orders cannot resolve a disagreement in atom aromaticity.

For strict correspondence, start with a constructed canonical descriptor.
On an earlier sparse copy, repeat the assessment and apply the compatible
template by the verified atom map. This fills missing stereo declarations
while preserving the pose. If the CCD encodes declared aromatic bonds as
alternating integer orders, call
`msm.physchem.normalize_aromatic_bond_orders(molsys, return_recorda=True)`
on each partner. Unpack the result and Recorda view, inspect the changed
bond indices and pass the returned `result["molecular_system"]` to
`msm.chemical_states.get_atom_correspondences`. This copy uses fractional
order 1.5. The source retains its integer orders. A genuinely unassigned
potential stereocenter still prevents strict correspondence.

Offline regression controls apply the generic factory to deposited 1HSG/MK1 and
1STP/BTN, including selected full-system indices, atom reordering, three retained
structures, non-default units, refusals and H5MSM round trips. The fixtures contain
45 and 16 selected heavy atoms respectively. They establish reference transfer
and pose preservation, not their bound protonation or docking readiness.
Full indexed H requires a matching full-H observed inventory; the default
stored-count projection fits these heavy-only references and supplies no donor-H
geometry. The EST control below retains its independent stereochemical checks.

## Preparing correspondence context

When consulting a saccharide, small-molecule or cap bond-name template, pass a
flat list, tuple or NumPy array of atom names. Reference helpers return index
pairs: use a parallel integer `atom_indices` array to express them on your
source axes. Without it, pairs use positions in the supplied name sequence.
Repeated names in these helpers retain their first occurrence, and input arrays
are not modified. This lookup does not transfer chemistry or change a stored
graph; keep template application and its explicit correspondence separate.
For amino-acid, ion and water lookups, keep their distinct repeated-name and
endpoint conventions: water preserves oxygen as the first endpoint. Row sorting
does not give the same endpoint orientation in every family. Supply exactly
one nonnegative integer per atom name and keep the source index map with the
result. Invalid map values raise `ArgumentError`; missing or extra entries
raise `ArgumentLengthError` before reference access. Repeated indices remain
allowed; the mapping need not be a permutation.
See {ref}`Tutorial_Get_bonded_atom_pairs` for the exact family contracts.

Explicit atom stereochemistry is transferred when declared as `R`, `S`, `r`,
`s` or `unspecified`. Here `unspecified` is an explicit absence of an assigned
configuration, not a missing value and not proof that the atom is achiral.
Missing or `unknown` template values supply no stereo declaration. An existing
explicit source declaration must agree, including `unspecified`; application
never replaces it with a different label. Unsupported labels are rejected.

For correspondence workflows, apply the prepared template with its explicit
map, optionally materialize H with the fixed-state operation, then call
`msm.chemical_states.get_atom_correspondences()`. It independently checks the complete
chemical context and rejects potential stereochemistry that is still unassigned.
Do not fill every atom with `unspecified` as a generic preparation shortcut.
Template application neither infers stereo from coordinates nor certifies
stereogenicity. Assigned bond stereo keeps its existing reference-atom contract.

Before exporting a retained atom subset, inspect its induced graph with
`msm.chemical_states.get_bondgraph()` or its blocks with
`msm.chemical_states.get_covalent_blocks()`, passing the same atom selection and chemical
state. If the state is assigned by structure, pass `chemical_state='structure'`
and the relevant `structure_indices`. The retained atoms can be disconnected
even when their complete component is connected. Both tools keep source indices
and reject missing/mixed state associations. See {ref}`Tutorial_Get_covalent_blocks`.

(cookbook-native-reconstruction-evidence)=
## Retaining reconstruction evidence

Use native terminal completion's optional result to keep an exact correspondence
when atoms are inserted in group order. Indices can change even when all
observed coordinates are preserved:

```python
import molsysmt as msm

molsys = msm.build.build_peptide("AA", engine="MolSysMT")
result = msm.build.add_missing_terminal_cappings(
    molsys, engine="MolSysMT", return_report=True,
    attribute_policy="intersection")
molsys_completed = result["molecular_system"]
report = result["report"]
old_to_new = report["source_to_output_atom_indices"]
new_to_old = report["output_to_source_atom_indices"]
generated = report["generated_atom_indices"]
composed = msm.element.atom.compose_atom_maps([report])
```

Use `molsys_completed.chemical_states.get_bonds()` to inspect the pairs in
`report["introduced_bond_atom_pairs"]`. Native placement marks these links
as covalent with inferred evidence. Their order can remain unknown.
Check pre-existing relationships separately. Even with
`assume_complete_connectivity=True`, hydrogen-bond analysis requires a known
relationship type for every edge. For a Recorda receipt, also pass
`return_recorda=True` and unpack `result, record`.

The optional result always contains native MolSys, even with another supported
input form. The default still returns the input form. Maps are int64 arrays;
`new_to_old[generated]` is `-1`, meaning no original atom, not NumPy's last
array entry. `introduced_bond_atom_pairs` uses final output indices and can
include new-to-new bonds. Each `steps` entry keeps its own local source/output
axis, placement rule and evidence. Heavy-template fits identify their exact
bundled resource/hash and anchors; OXT and terminal H use distinct local rules.
The quaternion fitting criterion is attributed to
[Horn (1987)](https://doi.org/10.1364/JOSAA.4.000629) when executed, with portable
references in the report and optional Ackredit tracking. Local cap and OXT
rules are identified descriptively, without attributing them to that fit.

For this reconstruction route, native explicit caps are exactly `N_terminal="ACE"`
and `C_terminal="NME"`; either can be `None` for uncapped completion.
An unsupported label or wrong end raises `NotImplementedMethodError` before
any reconstruction, even for an empty selection. In particular, `NH2`/`NHE`
primary-amide requests are unsupported and never replaced with NME. Other
tools' cap recognition or construction profiles do not extend this route.

For a fragment of an observed protein, inspect the local reference atoms
used to construct each cap. This example withholds the first and last
groups of the bundled villin structure. The fragment has an N-bound H
and no OXT. Its two new peptide links start in the trans orientation.

```python
protein = msm.convert(msm.systems["chicken villin HP35"]["1vii.pdb"])
fragment = msm.extract(protein, selection="group_index >= 1 and group_index <= 34")
capped, view = msm.build.add_missing_terminal_cappings(
    fragment, N_terminal="ACE", C_terminal="NME", engine="MolSysMT",
    attribute_policy={"b_factor": "preserve", "occupancy": "preserve"},
    return_report=True, return_recorda=True)
step = capped["report"]["steps"][-1]
placements = [row["placement"] for row in step["coordinate_evidence"]]
assert placements == ["nitrogen_hydrogen", "carbonyl_oxygen"]
assert view.operations[0]["outputs"]["terminal_caps"]["n_trans_caps"] == 2
```

An intact terminal ammonium has excess hydrogens for ACE. A terminal
carboxylate has an extra oxygen for NME. Review the intended chemistry
before removing any atoms. On input without an N-bound H, inspect
`extended_phi` for the assumed starting orientation or
`nitrogen_ring_carbon` for a proline ring. Check contacts before dynamics.

Completion retains earlier preparation history and appends its own record.
Requested heavy-atom reports from `add_missing_heavy_atoms(return_report=True)`
also archive their own operation; a composed terminal operation retains that
substep's evidence. H5MSM preserves the reports without repeated coordinate
arrays. Their historical indices stay in the original operation domain after
extraction/reordering. Do not treat them as current atom indices automatically.

Intersection policy warns and records actual losses, such as occupancies,
B-factors or force-field atom parameters. Strict rejects those losses and keeps
the source unchanged. Named interaction analyses become unevaluated after atom
expansion. Empty selections requested with a report retain identity maps and a
distinct unchanged-outcome record. PDBFixer has no exact-report route here;
an unsupported report/strict request fails before provider execution.

Stored backbone context remains required. Reading 1HSG with inference disabled
does not establish peptide bonds or termini: completion can report an unchanged,
unassessed result. If you explicitly choose bounded native connectivity
inference first, retain that separate operation and its limitations. Generated
coordinates and terminal atom counts do not assign complete chemistry or
validate clashes, rotamers, environmental protonation or an energy minimum.

(cookbook-pdb-connectivity-policy)=
## Choosing PDB connectivity

Coordinate reading also accepts opaque, unnumbered `REMARK` comments such as
GHECOM's `COMMAND` and `COMMENT` records. You can query
`msm.get("observed.pdb", coordinates=True)` without stripping those records.
Their full trimmed payload remains accessible in the native PDB handler;
it is not interpreted as chemistry. Provider-specific occupancy values are
not automatically radius measurements. See
{ref}`user-foundations-native-world-file-handlers-molsysmt-pdbfilehandler`
for comment retention and the separate validation of structured declarations.

Gzip PDB archives use the same connectivity policy through the experimental
`file:pdb.gz` input adapter. For example,
`msm.convert("observed.pdb.gz", to_form="molsysmt.MolSys", get_missing_bonds=False)`
retains deposited connectivity without producing a decompressed file. String and
Path inputs are accepted. See {ref}`Tutorial_Form_file_pdb_gz` for an executed
bundled example, native targets, selected structures and integrity diagnostics.


Before assessing a PDB input, choose whether to retain only file-declared bonds:

```python
import molsysmt as msm
path = msm.systems["T4 lysozyme L99A"]["181l.pdb"]
molsys = msm.convert(path, to_form="molsysmt.MolSys",
                     get_missing_bonds=False)
```

This input retains the 13 declared atom pairs, their explicit evidence and all
observed coordinates; it does not reconstruct the protein graph. The same option
works for `molsysmt.Topology` and through `PDBFileHandler`. It is independent of
OpenMM availability. The existing file/handler default `True` attempts optional
OpenMM inference and can retain only declared edges if that legacy inference
fails or is unavailable, with a warning and an archived failure cause. Review the returned chemical coverage rather than
assuming that a loaded structure is chemically complete.

Choose `bond_inference_engine='MolSysMT'` with `get_missing_bonds=True` for the
bounded native reader policy, or `'OpenMM'` for an explicit provider request that
raises on absence/failure. The native reader composes supported heavy, observed-H
and peptide candidates on source structure index 0 before extraction. Its graph
remains partial; unresolved groups, H names and mixed inventories remain recorded.
For an already loaded system, use `msm.build.infer_covalent_bonds()` on the chosen
state/structure. It returns a detached system and retains operation history;
changed connectivity makes output interaction occurrences unevaluated. See
{ref}`Tutorial_Infer_Covalent_Bonds` for evidence, defaults and persistence.

The native report's `excluded_inference_policies` records that disulfides and
metal coordination retain stored edges only, while geometry for groups without
an exact template is disabled. Its typed `unsupported_group_indices` names the
selected source groups affected by that exclusion. A close water, ligand, metal
or unreviewed modified group does not acquire bonds from a universal cutoff.
For a separate S-S proximity inspection, use
`msm.interactions.disulfides.get_disulfide_candidates(molsys, pbc=False)`.
Those candidates do not select a covalent partner or repair contradictory
SSBOND declarations. Keep their geometric evidence separate from stored bonds;
the detector and inference operation both preserve the source.

Inspect deposited declarations separately from inferred candidates:

```python
history = molsys.chemical_states.get_preparation_history()
declarations = history[0]['report']['declaration_issues']
records = declarations['records']
records['record_type'], records['line_number'], records['status']
```

The typed columns locate each declared connection in its original PDB record.
`line_number` starts at 1; `record_index` starts at 0 within CONECT, LINK or
SSBOND, and `target_index` identifies the CONECT target field (-1 otherwise).
Directed `atom_indices` refer to the first source model's canonical sites;
-1 means an endpoint is missing or ambiguous, and `endpoint_match_counts`
distinguishes these cases. These are historical operation indices, not the
current indices after extraction. Arrays, original fixed-column text, symmetry
operators and alternate labels survive H5MSM round trips.

`accepted=True` means that a literal declaration contributes a canonical edge;
it does not certify a chemically valid bond. The native PDB writer groups up
to four neighbors per CONECT line and lists both directions. On reopening,
one declaration and its exact reverse give one bond with unknown order.
The diagnostics retain both rows and set `repeated_pairs=True`. Additional
repetition sets `repeated_beyond_reciprocity=True` and the conversion report
flags the ambiguity. Known alternate serials map to canonical
sites with `conditional=True`; complete alternate-specific chemistry remains
unassessed. An absent requested alternate or a nonidentity symmetry image is
reported without being projected onto a different observed atom. Conflicting
declared CYS sulfur partners remain explicit with conflict evidence. LINK and
CONECT can describe connections whose chemical bond kind is not established by
these records alone. Use `return_report=True` or `strict=True` on `msm.convert`
to inspect or refuse adapter limitations, respectively. This interpretation
follows [wwPDB connectivity annotations](https://www.wwpdb.org/documentation/file-format-content/format33/sect6.html)
and [CONECT](https://www.wwpdb.org/documentation/file-format-content/format33/sect10.html).

For a separate native audit, `msm.build.get_missing_bonds(molsys)` returns
template/geometric candidates without changing the source. Peptide candidates
require consecutive source group indices in the same defined chain; selections
cannot invent adjacency. Integer selections refer to atom indices. Review these
candidates before using `msm.build.add_missing_bonds(molsys, in_place=False)`.
These build tools do not establish complete chemistry or replace the explicit
choice of a PDB reader inference policy.

For capped peptides, N/C cap names describe the protected peptide end, rather
than the cap's connecting atom. ACE is an N-terminal cap whose C bonds to the
first amino-acid N; C-terminal NME/NHE/NH2 supply N for the last amino-acid C.
The cap templates retain their existing atom names and bonds. The candidate
operation applies its existing same-chain, consecutive-group and distance
criteria to these connections; template-only mode does not infer peptide links.
Classifying a cap label does not itself add or prepare that cap.

For exact heavy-group templates with an inspectable report, use
`msm.build.get_covalent_bond_candidates(molsys, structure_indices=0)`.
Its typed pairs, aligned `missing_mask`, template hashes and coverage let you
review supported candidates before choosing an application policy. The report
includes unsupported groups; the default proposes no hydrogen or inter-group edges.
It leaves the source unchanged and does not invoke OpenMM for a PDB input.
See {ref}`Tutorial_Covalent_Bond_Candidates`.

The inspectable auditor and native inference tool also reuse the local
ACE/NME/NHE/NH2 references with explicit `amber` or `legacy` declarations:

```python
molsys = msm.convert(pdb_file, to_form='molsysmt.MolSys', get_missing_bonds=False)
# Declare only the cap groups whose source convention you have reviewed.
molsys.topology.set_group_naming_schemes('amber', group_indices=cap_group_indices)
report = msm.build.get_covalent_bond_candidates(molsys, structure_indices=0)
result = msm.build.infer_covalent_bonds(molsys, structure_indices=0, return_report=True)
```

Here `cap_group_indices` are source group positions, not group IDs. Declaring a
convention changes no atom names or chemistry. Bare cap labels and unsupported
conventions remain unassessed. Heavy layouts must agree; ambiguous missing NME
methyl names cannot select a first variant. The same H-parent and peptide guards
then operate on the cap reference. Cap identity records allowed backbone roles,
content hashes and the historical dataset; its original external provenance,
bond orders and complete terminal state remain unassessed. No caps or H atoms
are added, and inferred amide links still require compatible chain/geometry
evidence. This two-step route supplies native naming context explicitly rather
than assuming that a PDB label declares a convention.

When every group uses the same reviewed source convention, the reader can
receive it directly before native inference:

```python
molsys = msm.convert(
    pdb_file, to_form='molsysmt.MolSys', from_naming_scheme='amber',
    get_missing_bonds=True, bond_inference_engine='MolSysMT')
```

Do not use one file-wide declaration for a mixed Amber/CCD system; keep the
per-group route above. Context-dependent selections run on interpreted native
inventory. The same source keyword works for file, text and handler conversions,
including pure Topology projections; a pure Topology retains stable inventory
and declarations, not ChemicalStates bonds/history. Request MolSys to inspect
the reader's source_naming_scheme and inference evidence. An unsupported
OpenMM naming interpretation is refused before provider execution; the legacy
optional policy warns and archives failure rather than substituting chemistry.

For H atoms already present, call the same tool with
`method='observed_hydrogen_template_consensus'`. Its separate H-parent report
requires exact-name agreement among every matching heavy-compatible reference
variant. Inspect `groups[*]['hydrogen_coverage']`: unresolved names, missing
parents or conflicting stored H assignments are explicit, and local parent
consensus does not imply a jointly compatible naming inventory. This is candidate
connectivity, not H addition, protonation assignment or coordinate placement.

If the source uses supported PDB H-name alternatives, select that interpretation
explicitly instead of renaming its atoms:

```python
report = msm.build.get_covalent_bond_candidates(
    molsys, structure_indices=0,
    method='observed_hydrogen_alias_consensus')
result = msm.build.infer_covalent_bonds(
    molsys, structure_indices=0,
    method='supported_group_templates_with_hydrogen_aliases', return_report=True)
```

The returned system is independent. Its H-parent evidence records literal and
alternative reference names, dataset hashes and bibliography, with no OpenMM
import. Only twenty canonical group labels have alias mappings; group-name
interpretation still follows the source naming declarations. This does not
assign stereochemical H identity, a complete H inventory or protonation. The
default methods continue requiring exact H-name matches.

Review inter-group peptide candidates separately with
`msm.build.get_peptide_bond_candidates(molsys, structure_indices=0)`.
The default report requires consecutive source group indices in one chain and
compatible C-N distance evidence. For groups stored out of polymer order, the
optional `method='unique_backbone_distance'` searches nearby same-chain C/N
endpoints and checks competing partners across the full source before filtering
your selection. It does not sort group IDs or certify sequence order. Alternate
or non-finite backbone geometry prevents uniqueness assessment throughout the
affected chain; ordinary alternate backbone links remain unassessed. Native PDB
TER segments and insertion-code groups retain their distinct indices. This tool
does not apply bonds or change the reader's engine. See
{ref}`Tutorial_Peptide_Bond_Candidates`.

Template application remains a separate explicit operation. Its supported
`complete_from_template` policy can fill reviewed missing edges under an
exhaustive atom map; it does not make an unknown component compatible or place
missing atoms. See {ref}`Tutorial_Chemical_Templates`.

## Establishing the input

1. Extract one intended component and retain its map to the complete system, or
   select that component explicitly inside the original system. The default
   requires its stored graph to be connected; stored external edges are unassessed.
2. Identify the intended source and template chemical states explicitly.
3. Curate the template's identity, revision, source URI/checksum and hydrogen policy.
4. Supply an exhaustive map from template indices to source indices, including all
   existing explicit H atoms. Names alone do not validate correspondence.
5. Run `msm.physchem.assess_chemical_template()` and review every indexed issue.

For a heavy-only deposited ligand, a heavy-only template with declared stored H
counts is a different input from a hydrogen-complete template. Applying it does
not create donor-H coordinates. Hydrogen placement must be a separate fixed-state
operation; importing ideal template coordinates would change the observed pose.

(cookbook-component-chemical-transfer)=
## Retaining the original complex

To update the observed complex instead of keeping only an extracted ligand,
compose the previously reviewed template-to-ligand map with the retained
ligand-to-source map. In the continuation below, `molsys` is the original system,
`template` is the curated same-atom template, `source_atom_indices` contains the
original indices in extracted-ligand order, and `atom_correspondence` is the
exhaustive template-to-extracted-ligand map. All maps contain indices, not IDs.

```python
full_map = atom_correspondence.copy()
full_map[:, 1] = source_atom_indices[atom_correspondence[:, 1]]
options = dict(
    template=template, atom_correspondence=full_map,
    template_provenance=template_provenance, selection=source_atom_indices,
)
assessment = msm.physchem.assess_chemical_template(molsys, **options)
# Inspect issues and coverage before the transactional application.
result = msm.physchem.apply_chemical_template(molsys, **options)
molsys_A = result['molecular_system']
msm.convert(molsys_A, to_form='file:h5msm',
            output_filename='chemically_updated_complex.h5msm')
```

The pinned EST control applies 20 heavy atoms to full-source indices 5,940–5,959
of 1QKU, retaining all 6,596 atoms, their original positions and every unrelated
relationship. The remaining chemical atom fields stay unknown; global connectivity
stays `partial`. Native and H5MSM inputs, full-complex persistence, and extraction
of the assigned EST are checked in `tests/physchem/test_chemical_template_est.py`.
The extracted ligand still inherits `partial`; explicitly applying the reviewed
whole-ligand template again justifies its own complete connectivity for recognition.

The default requires the same stored internal atom pairs. To fill a reviewed
missing selected bond, explicitly choose `complete_from_template`. Inspect the
proposed edges first. Rebuilding can renumber component indices but preserves
IDs, names and types of unchanged atom sets, including unrelated components.
Merged or split selected components have missing labels. An inconsistent unrelated
stored partition remains unassessed; resolve it separately before scoped completion.
This route transfers chemical assignments to existing atoms. It does not insert
generated H or missing heavy atoms, reconcile representation differences, or
prepare excluded receptor regions. A peptide fragment whose stored bonds reach
outside the selection remains unassessed; its artificial terminal chemistry
cannot be inserted across that cut. Retain the detached preparation report with
the map. Named observations are invalidated on a changed output copy, while the
original complex remains unchanged. Full-graph interaction recognizers can still
reject this partially prepared complex even if participants select only EST.

## Declaring missing connectivity

If the source graph is incomplete, you can explicitly pass
`connectivity_policy='complete_from_template'` to both assessment and application.
Supply a connected, chemically prepared template with exhaustive correspondence
over the existing atoms. Review its proposed `added_bonds` before applying. No
extra source edge is removed, known assignment overwritten, or missing atom created.
Keep `require_same_graph` when missing bonds are not part of your preparation decision.

For a linear peptide, construct a coordinate-free reference with
`msm.physchem.get_peptide_chemical_template()` and explicit ordered residue states,
terminal chemistry and any disulfide group pairs. Inspect the
{ref}`factory contract <Tutorial_Get_Peptide_Chemical_Template>` before mapping
observed atoms. HIS alone is insufficient: choose HID, HIE or HIP explicitly.
Free carboxyl ends include OXT. The default stores H as counts. Repair missing
heavy atoms separately. The factory leaves stereochemistry unspecified and does not
certify L residues or peptide cis/trans. Use a separately prepared template when
your workflow requires those assignments.

An extracted
pocket is not necessarily a chemically closed polymer: decide its boundary chemistry
explicitly rather than treating cut peptide bonds as complete residues. The tools
transfer the prepared template; a compatible local map does not certify chemistry
of the remainder of a receptor. Preserve the factory provenance and application
report as distinct records alongside the original observed system. Construction
is retained in the reference template's history; application does not import
that history automatically into an observed source.

After adding bonds, inspect the old-to-final `source_bond_correspondence` and new
edge indices in the detached report. Connected-component indices are rebuilt
in the selected state. Whole-input completion regenerates IDs; scoped completion
preserves them for unchanged atom sets. Names/types of unchanged atom sets are
preserved; labels of merged or split components become missing. Group and molecule
inventory, other states, existing structure/state associations and pose remain intact.

## Assigning only the caps and their links

Consider an Ala–Gly fragment with only heavy atoms. Native cap placement
adds ACE and NME with seven indexed H. Declare `explicit_caps` to match that
inventory. In this example the reference and source have the same group
order but different atom orders. Confirm the group correspondence first.
Then map each group separately so repeated names like C remain unambiguous.

```python
import numpy as np
import molsysmt as msm

molsys = msm.build.build_peptide("AG")
molsys = msm.extract(molsys, selection='atom_type != "H" and atom_name != "OXT"')
molsys.molecular_mechanics = None  # This example uses only the molecular graph and pose.
molsys = msm.build.add_missing_terminal_cappings(
    molsys, N_terminal="ACE", C_terminal="NME", engine="MolSysMT")
definition = msm.physchem.get_peptide_chemical_template(
    ["ALA", "GLY"], "ACE", "NME", hydrogen_policy="explicit_caps")
template = definition["template"]
for system in (template, molsys):
    assert msm.get(system, element="group", group_name=True) == ["ACE", "ALA", "GLY", "NME"]
groups = msm.get(template, element="group", atom_index=True)
observed = msm.get(molsys, element="group", atom_index=True)
pairs = np.vstack([
    msm.topology.get_atom_name_correspondence(
        template, selection=i, reference_molecular_system=molsys, reference_selection=j)
    for i, j in zip(groups, observed, strict=True)
])

cap_indices = msm.select(molsys, 'group_name == "ACE" or group_name == "NME"')
on_cap = np.isin(pairs[:, 1], cap_indices)
on_link = np.isin(pairs[:, 0], definition["report"]["cap_bond_pairs"])
options = dict(
    template=template, template_provenance=definition["template_provenance"],
    selection=cap_indices, atom_correspondence=pairs[on_cap],
    context_atom_correspondence=pairs[on_link & ~on_cap])
check = msm.physchem.assess_chemical_template(molsys, **options)
assert check["status"] == "compatible", check["issues"]
assigned = msm.physchem.apply_chemical_template(molsys, **options)
assert len(assigned["report"]["coverage"]["external_source_bond_indices"]) == 2
```

The two context atoms are Ala N and Gly C. Their bonds to the caps receive
assignments. Their own atom fields remain unchanged. The copy retains the
original positions and partial connectivity declaration. For a larger
complex, keep the source indices on the full input axis and identify the
chain as well as the group. A mismatch in the incident bonds prevents
transfer. For an already closed, exhaustively mapped peptide, pass all
`pairs` as `atom_correspondence` and omit both selection and context.

## Applying, recognizing and saving

Apply only a compatible template with `msm.physchem.apply_chemical_template()`.
Use the returned `molecular_system` for downstream recognition and retain the
detached `report` with your workflow records. Independently check the expected
chemical properties for your ligand; successful transfer is not a valence,
protonation or docking certification. Preserve the original unprepared input for
comparison. Named interactions invalidated on the returned copy require explicit
recalculation before use.

Save the prepared system through `msm.convert(..., to_form='file:h5msm',
output_filename=...)`. H5MSM 0.5 preserves chemical values, structures and
template-application history. On reload, inspect
the stored chemical state and pose, rather than interpreting the installed
software version as the original producer version. Retrieve template history with
`molsys.chemical_states.get_preparation_history()`. Each record's `report` holds
the provider report and `output` holds the original output dimensions.

These are the original operation's indices, even if you later extract, reorder,
merge or edit the system. Retain intervening maps separately; history is evidence
of the operation, not a certificate for current assignments. Fixed-state
hydrogen-generation and terminal-attachment reports also attach automatically
to their own results. Archive a component's selected historical records in a
destination explicitly when reinserting its generated H.

(cookbook-component-hydrogen-reinsertion)=
## Reinserting generated H

You can append a prepared component's generated H to the original atom domain
using existing public tools. The following continuation assumes `molsys_A` is
the chemically updated complex from {ref}`Retaining the original complex
<cookbook-component-chemical-transfer>`, with **one chemical state and one
structure**. The reviewed template and the two retained index maps are the same
as in that example. They declare correspondence; neither matching atom IDs nor
matching axis lengths proves it.

Extract the component and explicitly apply its exhaustive template again:
extraction conservatively inherits the parent connectivity status. Fixed-state
H generation requires a declared complete isolated graph. The `intersection`
policy below deliberately accepts reported attribute removal. On observed
1QKU it removes `b_factor`; choose `strict` to reject that loss instead.

If the complex carries mechanical parameters, keep an original copy.
Extracting a component loses whole-system particle data. Reinserting H
also changes the atom inventory of the complex. Inspect `dropped_attributes`
after [attachment](../tools/build/add_terminal_atoms.md#checking-mechanical-data-after-attachment)
and parameterize the expanded complex even if its force-field name survives.

```python
import numpy as np

prepared_complex = molsys_A
isolated = msm.extract(prepared_complex, selection=source_atom_indices)
isolated = msm.physchem.apply_chemical_template(
    isolated, template=template, atom_correspondence=atom_correspondence,
    template_provenance=template_provenance,
)['molecular_system']
generated = msm.build.add_missing_hydrogens(
    isolated, pH=None, engine='RDKit', mode='fixed_chemical_state',
    return_report=True, attribute_policy='intersection',
)
hydrogenated = generated['molecular_system']
generation_report = generated['report']
pairs = generation_report['parent_hydrogen_pairs']
n_original = len(source_atom_indices)
np.testing.assert_array_equal(
    generation_report['atom_correspondence'],
    np.column_stack((np.arange(n_original), np.arange(n_original))),
)
np.testing.assert_array_equal(
    pairs[:, 1], np.arange(n_original, msm.get(hydrogenated, n_atoms=True)),
)
if (len(np.unique(source_atom_indices)) != n_original
        or np.any(source_atom_indices < 0)
        or np.any(source_atom_indices >= msm.get(prepared_complex, n_atoms=True))):
    raise ValueError('The declared component-to-source map is not one-to-one.')
original_pose = msm.get(prepared_complex, selection=source_atom_indices,
                       coordinates=True)
retained_pose = msm.get(hydrogenated, selection=np.arange(n_original),
                       coordinates=True)
np.testing.assert_array_equal(
    msm.pyunitwizard.get_value(original_pose, to_unit='nm'),
    msm.pyunitwizard.get_value(retained_pose, to_unit='nm'),
)
implicit, explicit = msm.get(
    prepared_complex, selection=source_atom_indices,
    n_implicit_hydrogens=True, n_explicit_hydrogens=True,
)
np.testing.assert_array_equal(
    np.asarray(implicit, dtype=int) + np.asarray(explicit, dtype=int),
    np.bincount(pairs[:, 0], minlength=n_original),
)
```

Map each generated H's parent through the retained source indices and copy its
declared chemical fields from the producer result. Omit the isolated system's
atom IDs: the attachment tool synthesizes unique string IDs in the destination.
It appends atoms without moving or reordering the existing atom axis.
To preserve measured occupancies and B factors on the destination, pass
`attribute_policy={"occupancy": "preserve", "b_factor": "preserve"}` to
`add_terminal_atoms`. The added H have NaN in both fields. H5MSM preserves
these values and the attachment report when you reopen the result.

```python
fields = {
    'formal_charge': 'formal_charge', 'atom_is_aromatic': 'is_aromatic',
    'n_unpaired_electrons': 'n_unpaired_electrons',
    'n_implicit_hydrogens': 'n_implicit_hydrogens',
    'n_explicit_hydrogens': 'n_explicit_hydrogens',
    'allows_implicit_hydrogens': 'allows_implicit_hydrogens',
    'atom_stereochemistry': 'stereochemistry',
}
values = msm.get(hydrogenated, selection=pairs[:, 1],
                 **{field: True for field in fields})
types, names = msm.get(hydrogenated, selection=pairs[:, 1],
                      atom_type=True, atom_name=True)
records = [
    dict(parent_atom_index=int(source_atom_indices[parent]),
         atom_type=types[k], atom_name=names[k],
         chemical_attributes={field: column[k]
                              for field, column in zip(fields.values(), values)})
    for k, (parent, _) in enumerate(pairs)
]
attached = msm.build.add_terminal_atoms(
    prepared_complex, records,
    msm.get(hydrogenated, selection=pairs[:, 1], coordinates=True),
    attribute_policy='intersection',
)
molsys_B = attached['molecular_system']
parents = np.unique(source_atom_indices[pairs[:, 0]])
if len(parents):
    msm.set(molsys_B, selection=parents,
            n_implicit_hydrogens=np.zeros(len(parents), dtype=int),
            n_explicit_hydrogens=np.zeros(len(parents), dtype=int))
# Retain the isolated producer's original report in the destination history.
molsys_B.chemical_states.append_preparation_history(
    hydrogenated.chemical_states.get_preparation_history()[-1:])
msm.convert(molsys_B, to_form='file:h5msm',
            output_filename='complex_with_generated_hydrogens.h5msm')
```

The indexed H now replace their parents' virtual counts: leaving both in place
would count the same H twice. Only parents whose complete virtual inventory was
materialized are updated; unrelated chemical assignments stay unchanged.
The attachment preserves the parent global connectivity status. A prepared
ligand does not establish complete chemistry for the rest of the complex.
Named analyses become unevaluated, and each new atom has source index `-1`.
No additions preserve evaluated coverage. This workflow has no implicit alignment,
protonation choice or environmental minimization.

The observed EST control appends 24 H to 6,596 existing atoms, yielding 6,620,
with every deposited coordinate retained and global connectivity still partial.
Its extracted 44-atom ligand has the known six-member aromatic ring and no
remaining virtual H after an explicit complete-template reassessment. Synthetic
methanol and ammonium controls cover implicit/explicit counts, charged chemistry,
ID collisions, native/H5MSM inputs, invalid maps/inventories and no-op repetition.
See `tests/build/add_terminal_atoms/test_component_hydrogen_reinsertion.py`.

The attachment result already retains its report. The explicit
`append_preparation_history()` above also archives the isolated producer's last
H-generation record, so H5MSM 0.5 retains **both** reports with original units
and producer versions. On reload, inspect `molsys_B.chemical_states.get_preparation_history()`.
The final generation record still describes a 44-atom output with 20 original
ligand atoms; the preceding attachment record describes the 6,620-atom complex
with 6,596 original atoms. Record order is append order, including imports.
Their indices are historical and are not remapped or certified as current.
Retain `source_atom_indices` separately: generation describes local geometry,
attachment destination parents/new indices, IDs and dropped attributes. The
reports store no duplicate coordinate arrays. This is a bounded terminal-H
workflow; arbitrary heavy-atom replacement, bonds between new atoms, multiple
states/structures and receptor-fragment boundary reconciliation require separate
contracts. A cut peptide's artificial terminal H cannot be reinserted into the
uncut chain through this recipe.

## Handling unresolved cases

Keep an unresolved assessment when chemistry conflicts, required fields are
missing, the graph needs unsupported reconciliation or aromatic/stereo normalization is not
supported. Application raises a catalog-backed structural error containing that
report and changes neither input. Do not hide it with an empty interaction result,
neutral-charge fallback or an unconditional `complete` assignment.

Before applying chemistry, inspect stored alternate-site evidence with
`msm.get(molsys, selection=source_atom_indices, structure_indices=[0],
alternate_location=True)`. Sparse dictionary keys remain integer atom indices
in `molsys`, even when the inspection selection is reordered. Site `atom_id`
values are string labels. Keep the extraction map when switching to a fragment's
atom domain. An empty dictionary means no alternate sites in that structure;
`None` means no stored alternate-site attribute. This inspection does not resolve
alternate conformations or certify a preparation geometry.

For a small snapshot of a native system's structural evidence, write
`msm.convert(molsys.structures, to_form='file:structures_yaml',
output_filename='structural_evidence.yaml')`. Schema 0.2 preserves alternate
geometry with verified physical units. If you select atoms while writing, site
keys belong to the file's new local atom axis; retain the source correspondence
separately. H5MSM remains the complete archive for chemical states, preparation
history and named interaction analyses. See {ref}`Structures YAML
<Tutorial_Form_file_structures_yaml>` for reading older snapshots.

## Preserving measurements during terminal repair

For a one-state native peptide with missing terminal atoms, request the
observations you need. The default intersection policy can drop these fields
when the atom inventory expands.

```python
import numpy as np
import molsysmt as msm

policy = {"occupancy": "preserve", "b_factor": "preserve"}
result = msm.build.add_missing_terminal_cappings(
    peptide, attribute_policy=policy, return_report=True
)
out, report = result["molecular_system"], result["report"]
kept = report["source_to_output_atom_indices"]
added = report["generated_atom_indices"]
for name in policy:
    if report["structural_attributes"][name]["status"] == "absent":
        continue
    before = getattr(peptide.structures, name)
    after = getattr(out.structures, name)
    if name == "b_factor":
        before = msm.pyunitwizard.get_value(before, to_unit="nm**2")
        after = msm.pyunitwizard.get_value(after, to_unit="nm**2")
    np.testing.assert_array_equal(after[:, kept], before)
    assert np.isnan(after[:, added]).all()
```

Use the same policy for hydrogen addition. For OpenMM pH placement on a
single structure and state, the retained indices are under
`report["atom_map"]["source_to_output_atom_indices"]` and new sites under
`report["generated_output_atom_indices"]`. This projects observations onto
the returned native system. To retain the input's bond assignments use the
parent map and `add_terminal_atoms` on the input. Interpret the B-factor
column according to its origin. A confidence score remains a prediction.

## Preparing a bounded observed peptide

The pinned 1QKU receptor control uses label chain A. Residues with IDs 301–303
have missing heavy atoms and are excluded from this scenario. The contiguous
304–550 fragment contains 247 residues, 1,975 observed heavy atoms and 2,013
stored bonds, including terminal OXT. Keep the extraction's source atom-index
map: those residue IDs are strings, not group or atom indices.

Declare the fragment's chemistry explicitly: the regression chooses HIE for
every HIS, ammonium at the artificial N-terminal cut at residue 304, and
carboxylate at residue 550. These are scenario choices, not an assignment of the
receptor's environmental protonation. Build that reference with
`msm.physchem.get_peptide_chemical_template()`.

The deposited aromatic bonds use an encoding that differs from the reference.
Call {ref}`the aromatic normalization tool <Tutorial_Normalize_Aromatic_Bond_Orders>`
as a separate recorded representation choice before assessment. For the eleven
ARG groups, explicitly map template NH1 to source NH2 and template NH2 to source
NH1: their equivalent terminal guanidinium nitrogens use opposite single/double
drawings. This map does not rename or move observed atoms, and the tool does not
guess it. Other atoms use the declared group/name correspondence. Review the
exhaustive map and assessment; the default identical-graph policy suffices and
no missing edge is added in this fragment.

Applying the reference retains every heavy atom's ID and pose. Recognition finds
31 aromatic rings. Use `get_hbond_sites(method='smarts_donor_acceptor')` when you
need the attributed chemical rules; the default elemental N/O method deliberately
includes amide and positively charged nitrogens as candidate acceptors.

The separate `build.add_missing_hydrogens()` fixed-state operation adds 2,028 H
with RDKit, preserving the 1,975 heavy-atom coordinates. It reports the loss of
observed B-factors under the intersection attribute policy. H5MSM retains the
resulting chemical state and coordinates. New H geometry has no environmental
optimization; stereo and biological acceptance remain unvalidated. Native to
RDKit conversion retains declared prohibitions of implicit H after sanitation,
including aromatic NH; do not relax the fixed-state checks to bypass conflicts.

This offline path is protected by
`tests/physchem/test_chemical_template_receptor.py`. It does not repair excluded
residues, prepare the complete receptor, or reinsert the fragment into the source.
Template and fixed-state H-placement reports accompany their output in H5MSM
preparation history. Normalization history accompanies the fragment too. The
reference template retains construction evidence; archive selected reference
records explicitly in the destination if needed. Keep extraction maps and
explicit boundary/protonation choices separately. Historical reports
retain original indices; importing them does not reconcile the fragment boundary.

(cookbook-polymer-context-template)=
## Preparing a receptor selection with context

For the observed 1QKU receptor, a ligand shell is an inspection selection inside
the full chain. Keep its peptide links to external residues. Assume `molsys` is
the observed complete source loaded as a native MolSys. The following scenario
choices declare HIE for every HIS, ammonium at residue 301, carboxylate at 550,
and no disulfides. They are not environmental protonation predictions.

Build a reference for all 250 residues, without reconstructing the nine missing
heavy atoms in SER301/LYS302/LYS303. Explicitly declare the ARG NH1/NH2 map as in
the bounded fragment scenario. The separate aromatic normalization acts on the
entire extracted receptor and returns its own representation report. Context
application preserves outside assignments relative to that normalized input.

```python
import numpy as np

receptor_selection = 'molecule_type == "protein" and chain_id == "A"'
source_atom_indices = msm.select(molsys, selection=receptor_selection)
receptor = msm.extract(molsys, selection=source_atom_indices)
assert receptor.topology.groups.group_id.tolist() == [str(i) for i in range(301, 551)]
names = receptor.topology.groups.group_name.tolist()
definition = msm.physchem.get_peptide_chemical_template(
    ['HIE' if name == 'HIS' else name for name in names],
    'ammonium', 'carboxylate')
normalization = msm.physchem.normalize_aromatic_bond_orders(receptor)
molsys_A = normalization['molecular_system']

lookup = {(int(row.group_index), row.atom_name): int(index)
          for index, row in receptor.topology.atoms.iterrows()}
mapped_pairs = []
for index, row in definition['template'].topology.atoms.iterrows():
    name = row.atom_name
    if names[int(row.group_index)] == 'ARG' and name in {'NH1', 'NH2'}:
        name = 'NH2' if name == 'NH1' else 'NH1'
    source_index = lookup.get((int(row.group_index), name))
    if source_index is not None:
        mapped_pairs.append((int(index), source_index))
mapped_pairs = np.asarray(mapped_pairs, dtype=np.int64)

shell_groups = np.asarray(msm.select(
    molsys, selection=f'({receptor_selection}) within 0.5 nm without pbc of '
                      '(group_name == "EST" and chain_id == "D")', element='group'), dtype=np.int64)
shell_source_atoms = msm.select(molsys, selection=f'group_index in {shell_groups.tolist()}')
source_to_local = np.full(msm.get(molsys, n_atoms=True), -1, dtype=np.int64)
source_to_local[source_atom_indices] = np.arange(msm.get(receptor, n_atoms=True))
selected = source_to_local[shell_source_atoms]
assert np.all(selected >= 0)
inside = np.isin(mapped_pairs[:, 1], selected)
result = msm.physchem.apply_chemical_template(
    molsys_A, template=definition['template'], selection=selected,
    atom_correspondence=mapped_pairs[inside],
    context_atom_correspondence=mapped_pairs[~inside],
    template_provenance=definition['template_provenance'])
molsys_B = result['molecular_system']
assert result['report']['coverage']['scope'] == 'selected_with_context'
assert result['report']['coverage']['unmapped_template_atom_indices'].size == 9
# Archive reference production with its original synthetic axes, without remapping.
molsys_B.chemical_states.append_preparation_history(
    definition['template'].chemical_states.get_preparation_history())
msm.convert(molsys_B, to_form='file:h5msm', output_filename='receptor_with_prepared_shell.h5msm')
```

The primary map covers every selected atom; the context map covers other observed
reference/source atoms. Missing reference atoms can be left unmapped only when
they are not required neighbors or stereo references of the selection. Selecting
an incomplete residue instead would fail, rather than making its missing neighbors
disappear. This recipe uses an explicitly inspected name/group map for the pinned
case; it does not provide general atom matching or alias/resonance reconciliation.
Retain `source_atom_indices` separately. Normalization and application reports
are attached to `molsys_B`; the explicit import above also archives reference
construction. Record order is append order, not execution chronology. Construction
indices belong to the original 1,999-atom template; normalization/application
indices belong to their original 1,990-atom receptor operation domains.

The 0.5 nm shell contains 19 whole residues; 0.4/0.6 nm variants contain 12/23.
No atom is added or moved. Only selected atom fields and incident bonds are
assigned, including peptide links crossing the selection. Unknown outside atom
fields remain unknown, and outside-only bonds remain as supplied. H5MSM retains
the historical context/assignment maps and coverage report. The 1,990-atom receptor
remains globally partial; no H geometry is generated, and full-graph recognition
still rejects it. Additional preparation, repair and consumer acceptance are
required before treating it as a complete receptor. Executed recipe and native/H5MSM
controls live in `tests/physchem/test_chemical_template_context.py`.

## Assessing excluded residue gaps

Before expanding the bounded fragment, audit the full label-chain A inventory.
Native `msm.build.add_missing_heavy_atoms()` reconstructs SER301 OG as an initial
local-template estimate, retaining observed coordinates and IDs. Its four-atom
gaps in each of LYS302 and LYS303 remain unassessed; a guessed lysine rotamer is
not a validated reconstruction. Query `get_missing_heavy_atoms()` again and retain
the warnings. This is not preparation of the complete receptor.

If you already assigned chemistry, native expansion preserves known fields and
state provenance but leaves added fields unknown and connectivity partial.
Reassess and apply your explicit chemical template after reconstruction. Named
interactions become pending for recalculation, with their definitions and axes
preserved. Under `attribute_policy='intersection'`, missing values for added
atoms cause existing B-factors or force-field atom parameters to be reported as
dropped. Use `attribute_policy='strict'` to reject such loss transactionally.
The source is unchanged in either case. The bounds above still deliberately
exclude all three residues and retain their original regression evidence.

## Checking a deposited ligand

The offline EST control from RCSB entry 1QKU illustrates the distinction between
chemical assignment and coordinate generation. A separately curated heavy-only
template fills the 20 observed atoms, retaining their pose and 23 heavy bonds.
Recognition yields the six-atom aromatic ring and acceptors O3/O17. Its 24 stored
H counts do not provide explicit donor-H pairs or H positions.

After selecting that chemical state, request the separate
{ref}`fixed-state hydrogen operation <Tutorial_Fixed_State_Hydrogens>` with
`mode='fixed_chemical_state'`, `pH=None`, `engine='RDKit'` and `return_report=True`.
For the pinned EST pose, the regression produces 44 atoms and 47 bonds, retains
all 20 original coordinate values and five CIP centers, and exposes donor-H
pairs for O3/O17. Those new H positions are modeled local geometry; no receptor
optimization or minimization has been performed. The roundtrip is protected by
`tests/build/add_missing_hydrogens/test_fixed_state.py`. B-factors are reported
as dropped when expanding this observed structure; strict attribute policy
rejects that loss. Keep both detached preparation reports with the input provenance.

The same public template-to-H composition accepts observed 181L BNZ with an
explicitly mapped heavy-only benzene template. Its six aromatic bonds retain
their flags and fractional orders of 1.5 without guessed integer Kekule orders.
H addition produces C6H6 with the six observed carbon IDs and positions unchanged.
This provider control validates the prepared ligand representation and local H
placement; final DockingMT scoring and receptor preparation remain separate.

Choose the stereochemical source explicitly when reference fields disagree.
For the pinned EST definition, the CACTVS canonical descriptor and independent
CIP assignment from the deposited pose agree at five centers; the atom-level CCD
flag differs at C8. The fixture records that difference and the selected descriptor.
It does not silently substitute conflicting fields or infer the cause.

The source revisions, atom maps and checksums are recorded in
`tests/physchem/data/chemical_templates/manifest.json`; the reproducible curation
and its limits are described in the adjacent README. Native application can read
the curated H5MSM template without the RDKit used to produce it. This is evidence
for chemical transfer and pose preservation, not biological acceptance of the
consumer's complete ERalpha workflow.

(cookbook-prepared-interface)=
## Checking indexed waters in a solvated AMBER trajectory

The [galectin-3 example](https://git.uibcdf.org/MolI/molsysmt/src/commit/e44d684d29a89726baec0cca3b2579a654128d00/devtools/tests/test_galectin_water_sites.py)
uses the [J. Choutka deposit, version 2](https://zenodo.org/records/20086271).
It checks ten structures, one complete protein, thiolactose and two
nonconsecutive waters. The test pins the input hashes and runs offline.

1. Read the PRMTOP and DCD together. Confirm the source molecule
   boundaries and inspect `msm.physchem.get_chemical_readiness` for one
   structure. Complete connectivity alone leaves formal charges unknown.
   Keep mechanical partial charges separate.
2. Extract intact components and keep an array of original atom indices
   in extraction order. Declare terminal and histidine states explicitly
   with `msm.physchem.get_peptide_chemical_template` and
   `hydrogen_policy="explicit_atoms"`. Match indexed H as well as heavy
   atoms by group position, name and element. The example records a
   single terminal hydrogen name difference.
3. Match the ligand SDF to the **initial PDB** within its rounding
   precision. Reject missing or ambiguous matches and check atom labels
   against the PRMTOP. The SDF in this example contains all hydrogens
   and only single bonds. The example declares its remaining hydrogen
   and aromaticity fields explicitly. These assumptions are specific to
   this ligand.
4. Use `msm.convert("smiles:O([H])[H]", to_form="molsysmt.MolSys")` for
   each neutral three-site water reference. Apply the four references
   separately with `msm.physchem.apply_chemical_template`,
   `connectivity_policy="require_same_graph"` and pairs of template
   indices and extracted-system indices. Each call returns an independent
   system and report. Use that system in the next call.
5. Call `msm.physchem.get_water_sites(prepared, chemical_state="structure")`.
   Map each oxygen and both H atoms back through the extraction array.
   The original triples are `[2275, 2276, 2277]` and
   `[23764, 23765, 23766]`. Check bonds, state associations, positions
   and boxes again after H5MSM readback.

This check establishes indexed sites for the declared chemical state.
It leaves bridge geometry, sampling and thermodynamic interpretation open.

## Composing a prepared interface

You can compose the separately prepared receptor fragment and ligand with
`msm.merge()` and calculate interactions on that new system. This gives the
recognizers a declared chemical graph for every included atom. A selection of
participants alone does not restrict full-graph chemical recognition on the raw
complex; unprepared components can still prevent that calculation.

For the bounded 1QKU scenario above, fixed-state H addition followed by merging
produces 4,047 atoms: 4,003 in the receptor fragment and 44 in EST. All 1,995
deposited heavy-atom coordinates remain unchanged. The included chemical graph
has 4,088 bonds and 32 aromatic rings. Connectivity completeness applies to
this new system, not to the original 6,596-atom complex or excluded residues.

The following continuation assumes `molsys_A` and `molsys_B` are those prepared,
H-added native systems, and `molsys` is the original observed complex. Retain
each extraction's source atom indices and extend its map with `-1` for each
appended H. The supplied `atom_source_indices_A` and `atom_source_indices_B`
therefore map every local atom, including generated atoms, to that same original
index domain. String atom IDs can repeat across independently expanded systems;
IDs do not establish this correspondence. Use matching structures and compatible
states when merging, and retain the separate preparation reports.

```python
import numpy as np

n_A = molsys_A.get_n_atoms()
n_B = molsys_B.get_n_atoms()
molsys_C = msm.merge([molsys_A, molsys_B], to_form='molsysmt.MolSys')
indices_A = np.arange(n_A)
indices_B = np.arange(n_A, n_A + n_B)
analysis = msm.interactions.hydrophobic.get_hydrophobic_interactions(
    molsys_C, selection=indices_A, selection_2=indices_B,
    selection_mode='between', structure_indices=[0], pbc=False,
)

# Declare the inspected local-to-source map through the typed public form.
payload = msm.convert(analysis, to_form='molsysmt.InteractionsDict')
payload.data['atom_source_indices'] = np.concatenate(
    [atom_source_indices_A, atom_source_indices_B]
)
payload.data['source_n_atoms'] = molsys.get_n_atoms()
payload.data['source_id'] = 'rcsb:1QKU:deposited-atom-order'
analysis = msm.convert(payload, to_form='molsysmt.Interactions')
molsys_C.interactions = {**molsys_C.interactions, 'hydrophobic': analysis}

visible = analysis.query(
    structure_indices=[0], atom_indices=indices_B, mode='involving_selection'
)
msm.convert(molsys_C, to_form='file:h5msm',
            output_filename='prepared_interface.h5msm')
```

This source label is a caller declaration, not authentication. Typed conversion
checks map bounds and uniqueness of known source indices; it retains the local
participant indices, evaluated coverage and original producer versions. A
missing source index (`-1`) does not make a generated atom an observed atom.

The offline control produces 12 hydrophobic observations using the default
`atom_pair_distance` method and its chemical profile. H-bond detection with
`method='donor_acceptor_distance_angle', profile='smarts_donor_acceptor'` and
π–π detection with `method='plane_angle_intersection', profile='smarts_5_6'`
produce zero observations for this locally H-added geometry, with structure 0
explicitly evaluated. Store these as separate named analyses using the same
source map; zero observations must remain distinct from an unevaluated structure.
Local H geometry has not been refined in the environment, so these counts do not
establish biological absence. Future refinement is tracked by
[MolSysMT #323](https://github.com/uibcdf/molsysmt/issues/323).

The native and H5MSM-input controls verify queries by structure and atoms, between
selections, independent hydrophobic pair distances, named-result roundtrips,
occurrence indices, source maps, parameters, units and producer attribution in
`tests/physchem/test_chemical_template_receptor.py`. H5MSM saves the new system
and its analyses, including histories of applied chemical templates; it does not
reinsert chemistry into the raw complex or attach detached H-placement reports.
Complete receptor preparation and consumer
biological acceptance remain separate work.

The bounded public regression workflow covers reordered atoms, multiple structures
and states, nondefault units, H5MSM roundtrips and an independent methanol
recognition control in `tests/physchem/test_chemical_template.py`. Consumer-specific
biological acceptance remains separate evidence. The real EST control is in
`tests/physchem/test_chemical_template_est.py`.

:::{seealso}
:class: dropdown

- {ref}`Tutorial_Chemical_Templates` — complete public example and report contract.
- {ref}`cookbook-native-sdf` — native SDF inspection before preparation.
- {ref}`Cookbook_Auditing_Residue_Chemistry` — bounded receptor-residue assessment.
:::

## Checking the configuration map before transfer

```python
declared = msm.physchem.get_peptide_chemical_template(
    ["THR"], "ACE", "NME", stereocenters=[(1, "CA", "S"), (1, "CB", "R")]
)
assert declared["report"]["n_unassigned_centers"] == 0
print(declared["report"]["stereocenters"])
```

ACE occupies template group zero. Confirm each absolute label against your
own reference before applying it. Omitting `stereocenters` retains the
original factory behavior. Never use unassigned sites to override evidence.
