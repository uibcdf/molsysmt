(Tutorial_Chemical_Templates)=
# Assessing and applying chemical templates

*Transferring declared chemical assignments through an explicit atom correspondence.*

Use `msm.physchem.assess_chemical_template()` to check a prepared template against
one isolated component, either as the full input or selected inside a larger
system. Use `msm.physchem.apply_chemical_template()` to fill missing
assignments on an independent native system after the same preflight succeeds.
Both experimental functions accept supported molecular forms. Native templates
need neither coordinates nor RDKit. Converting other forms retains their existing
dependency requirements.

:::{versionadded} 1.0.0
:::

:::{admonition} API documentation
:class: dropdown

- {func}`molsysmt.physchem.assess_chemical_template`
- {func}`molsysmt.physchem.apply_chemical_template`
- {func}`molsysmt.physchem.get_peptide_chemical_template`
- {func}`molsysmt.physchem.get_chemical_template`
- {func}`molsysmt.physchem.normalize_aromatic_bond_orders`
:::

(Tutorial_Get_Chemical_Template)=
## Constructing a CCD reference

Use `msm.physchem.get_chemical_template()` to construct a coordinate-free native
reference from a CCD component definition. Choose the source explicitly:

```python
from pathlib import Path
import molsysmt as msm

# Read your previously acquired component file; this operation stays offline.
definition = msm.physchem.get_chemical_template('BTN', source=Path('BTN.cif'))
template = definition['template']
assert template.structures is None
```

An explicit `source='rcsb'` downloads that individual component. Other sources
are exact caller bytes, a local component CIF, a local CCD catalogue, or a
directory containing a matching component file. Gzip input is supported. A local
miss, invalid input or ambiguous match never triggers online fallback. This
factory reads CCD definitions; it is not a general chemical database resolver.

| Method | Interpretation and requirements |
| :--- | :--- |
| `ccd_canonical_descriptor` | Default. Uses optional RDKit to validate graph, charges, aromatic declarations and H inventory against the chosen `SMILES_CANONICAL` descriptor. Transfers assignments only when all admissible graph maps agree. |
| `ccd_tables` | Projects declared tables without RDKit. Radical counts and conjugation remain unknown; CCD stereo flags are retained without independent interpretation. The result remains `unassessed`. |

`descriptor_program='CACTVS'` selects that exact descriptor source. It does not
run CACTVS or choose another available program when its row is missing or
ambiguous. The result retains descriptor text, program/version and original CCD
flags. Canonical interpretation reuses RDKit's accurate CIP implementation,
attributed to [Hanson et al. (2018)](https://doi.org/10.1021/acs.jcim.8b00324);
conflicting CCD stereo flags remain
explicit disagreements. Unknown potential stereocenters stay unknown. It does
not copy every `N` flag into an achiral assignment.

After a complete canonical assessment, the template retains every assigned
CIP label. Other atoms carry `unspecified`, an explicit declaration that the
descriptor assigns no configuration. An unresolved potential site prevents
this completion. Check the descriptor's `n_unresolved_stereo_sites` and the
overall report status. The `ccd_tables` method still preserves unknowns.
Pass `return_recorda=True` to retain the source hashes, policy, graph consensus
and stereo counts in a Recorda view.

With `hydrogen_policy='stored_counts'`, ordinary indexed CCD H atoms become
heavy-atom H counts. Isotopic, charged, unknown-charge, isolated or multiply linked
H cannot be collapsed without loss and cause an error; request `explicit_atoms`
to retain their source axis. Neither policy generates H coordinates. Charges
remain integer multiples of the elementary charge; bond orders are dimensionless.

Inspect `definition['report']['status']`, `issues` and `descriptor` before
application. Missing or unsupported declarations remain unknown. Contradictory
aromatic declarations or a component charge inconsistent with its atom sum are
reported as conflicts. A descriptor match never certifies a truncated search:
exceeding `max_matches` or the candidate memory budget raises explicitly.

The report contains original atom IDs and row indices, original bond-row maps,
both directions of the H projection, source revision, software versions and
exact component bytes encoded as base64. `resource_sha256` hashes the complete
original resource, including gzip encoding; `definition_sha256` hashes the
selected decompressed definition. These hashes identify different byte sets.
Local catalogue scanning bounds physical-line and retained-definition buffers
against a quarter of `msm.configure.max_ram_usage` each. These are estimated input
budgets, not a promise about total process RSS or parser/object allocations.

The template's `ChemicalStates` history archives the construction report. H5MSM
0.5 and `ChemicalStatesDict` retain its original maps and producer versions.
Returned provenance and reports are independent copies. Reading them later does
not rerun the calculation or credit the reader's software as the original
producer. Optional Ackredit credits executed software, consulted definitions and
the [CCD reference](https://doi.org/10.1093/bioinformatics/btu789); descriptor
program metadata is provenance, not executed-software credit. Caller-supplied
definitions are declarations, not authenticated wwPDB records.

:::{warning}
A CCD component is a chosen reference state. It does not establish the bound
ligand's protonation, tautomer, experimental pH or force-field coverage. CCD
ideal/model coordinates are never substituted for the observed pose. Constructing
a reference does not modify the observed system or make it ready for docking.
:::

Use the separate {ref}`exact-name correspondence tool
<Tutorial_Get_Atom_Name_Correspondence>` when a selected observed component and
the template share unique atom labels. The existing assessment below must still
validate their chemistry and graph. See the
{ref}`CCD application recipe <cookbook-ccd-reference-template>`.

### Diagnosing rejected descriptor maps

When the report lists `descriptor_chemistry_conflict`, inspect
`report["descriptor"]["chemistry_conflicts"]`. The reason `no_graph_match`
means that no correspondence reached the field checks. For
`incompatible_assignments`, `matches_by_field` counts each rejected map once
per differing field, even if several atoms disagree. Counts for different
fields can overlap. The first 32 distinct examples are retained in
`witnesses`. The flag `witnesses_truncated` describes this list only.

For an atom disagreement, look up the original CCD row by `source_index`
and `source_atom_id`. Compare `source_value` and its `source_origin` with
`sanitized_ccd_value` and `descriptor_value`. RDKit can perceive the same
aromatic ring in both graphs while the CCD atom flags still disagree with
that perception. A witness gives one representative descriptor index and
the number of maps exhibiting the same discrepancy. Source indices refer
to the original definition before hydrogen projection. Both axes start at
zero. Capture with `return_recorda=True` to retain this summary under
`outputs.chemical_template`.

## Transferring stereo declarations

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

## Declaring the correspondence

`atom_correspondence` is an exhaustive integer array of shape `(n_selected_atoms, 2)`.
Column zero contains **template atom indices**; column one contains **source atom
indices**. Both refer to the full respective inputs, starting at zero. Each atom
in the selected source scope and every template atom occurs exactly once in its
column, including every explicit H atom. Names and
IDs do not substitute for indices. An identity map is valid only when you know
the orders correspond; neither function performs automatic matching.

Elements and declared isotopes must agree. The default
`connectivity_policy='require_same_graph'` requires the same stored covalent graph
and one connected component within the scope. The default `selection='all'`
retains the whole-input contract. You can extract a ligand and retain its source
map, or explicitly select its complete stored component in the original complex.
Explicit template completion can add missing covalent edges as described below.
Dative relationships, component-cut bonds and unexpected source edges remain
outside the supported repair boundary.

(Tutorial_Selected_Chemical_Template)=
## Updating a selected component

Pass `selection` and optionally `syntax` to both assessment and application when
the source contains other components. Numeric selections are deduplicated;
strings use topological selections in the requested chemical state. The map's
second column still uses **full source indices**, not indices in an extracted
ligand. Every template atom and exactly the selected source atoms must be mapped.
Nested selections, mismatched coverage and stored relationships crossing the
selection are rejected or remain explicitly unassessed before any application.
Coordinate-dependent selections are outside this coordinate-independent operation.

Only selected atom assignments and internal bond fields can be filled. Unrelated
atoms and relationships, other states, original atom order/IDs and all structures
remain unchanged. A proper subset retains the source state's global connectivity
completeness, including `partial` or `unavailable`. The detached report records
`source.atom_indices`, original completeness, `coverage.scope`, boundary evidence
and result completeness. The default requires the same stored internal atom pairs.
Explicit `complete_from_template` can add missing selected covalent edges in an
incomplete state, including links between its fragments. Component indices can be
renumbered; IDs, names and types are preserved for unchanged atom sets. Merged or
split selected components lose labels that no longer describe the same atom set.
If unrelated stored component membership disagrees with its connectivity, the
assessment remains `unassessed` rather than reconciling it during scoped completion.
Scoped template evidence does not become a new native
per-component completeness store. H5MSM persists the updated assignments and
global status, while this preparation report remains historical evidence of the
selected operation.

Changing chemistry conservatively invalidates named interaction coverage on the
returned copy. Repeating an unchanged application retains coverage. Applying
chemistry to a ligand does not make the complete raw complex recognizable; the
unprepared receptor and other components still need their own assessments.
An extraction preserves its parent's conservative completeness flag. You can
explicitly reassess/apply the same exhaustive template to the extracted component
to justify its whole-input connectivity coverage. See the
{ref}`full-complex recipe <cookbook-component-chemical-transfer>` for map composition.

`template_provenance` must be JSON compatible and declare nonempty `identity`,
`version`, `source_uri`, `checksum` and `hydrogen_policy` strings. Supply the
identity and checksum of the actual template you used. These values record your
declaration; MolSysMT does not authenticate the template or verify the checksum.

| Hydrogen policy | Required interpretation |
| --- | --- |
| `explicit_atoms` | Both stored virtual H-count fields are zero; observed H atoms participate in the map. |
| `stored_counts` | The template explicitly declares virtual/implicit H counts over its existing atoms. No H atoms or coordinates are generated. |

A hydrogen-complete template cannot map onto a heavy-only source. Choose an
explicitly prepared heavy-only template with `stored_counts` if that is the
chemical state you intend to transfer. Counts do not supply donor–H geometry.

(Tutorial_Context_Chemical_Template)=
## Assigning with declared context

A polymer selection can have bonds to the rest of its chain. Supply a complete,
explicitly prepared reference for that polymer and two disjoint maps to
`assess_chemical_template()` and `apply_chemical_template()`:

- `atom_correspondence` maps every selected source atom to its reference atom.
- `context_atom_correspondence` maps external reference/source atoms. It must
  cover every selected atom's neighbors on both sides and every reference atom
  needed by an incident bond's stereochemistry. Additional declared context is
  allowed; unmapped reference atoms remain outside the assessment.

Both maps use full input atom indices, with template indices in the first column
and source indices in the second. They must be bijective and disjoint in both
axes. Passing `None` keeps the existing exhaustive closed-component behavior.
An empty `int64` array of shape `(0, 2)` explicitly enables context mode; missing
required neighbors still fail. No correspondence is inferred from counts or IDs.

For example, inspect an internal residue of an explicitly declared glycine trimer:

```python
import numpy as np
import molsysmt as msm

definition = msm.physchem.get_peptide_chemical_template(
    ['GLY', 'GLY', 'GLY'], 'ammonium', 'carboxylate')
molsys = definition['template']
selected = msm.select(molsys, selection='group_index == 1')
outside = np.setdiff1d(np.arange(msm.get(molsys, n_atoms=True)), selected)
result = msm.physchem.apply_chemical_template(
    molsys, template=definition['template'], selection=selected,
    atom_correspondence=np.column_stack((selected, selected)),
    context_atom_correspondence=np.column_stack((outside, outside)),
    template_provenance=definition['template_provenance'])
assert result['report']['coverage']['scope'] == 'selected_with_context'
```

This prepared toy checks a correspondence; it does not create missing chemistry.
The selected N retains the reference's internal peptide inventory, rather
than receiving a newly invented amino-terminal charge/H count. Arbitrary or
disconnected atom selections can use the same contract. Whole-residue selection
is the appropriate scope when interpreting a residue's complete chemistry.

Only selected atom fields and all incident bond fields, including boundary
bonds, can be filled. Outside atom assignments and outside-only bonds remain
unchanged. Context elements/isotopes and existing chemical assignments must agree
with the declared reference; missing outside assignments are not filled. The
existing incident graph must match exactly. This first context route accepts
only `connectivity_policy='require_same_graph'`: no absent bond, unsupported link,
cut terminus or protonation state is inferred. Unknown context, explicit conflicts
or missing stereo references prevent application transactionally.

Successful reports use rule version 5 and retain both maps, boundary source bond
indices, unmapped template atom indices and the justification for the selected
incident graph. Global connectivity completeness is preserved, even when context
mode covers the whole input. Historical reports persist in ChemicalStates/H5MSM
with their original domains. This is scoped template evidence, not a new live
coverage store or a whole-polymer readiness certificate. Full-graph recognizers
still reject a partial unprepared receptor before filtering participants.

The {ref}`observed receptor recipe <cookbook-polymer-context-template>` tests
1QKU ligand shells with 12/19/23 residues. Its nine missing heavy atoms remain
outside the scope, and the complete receptor remains partial.

An extracted fragment can have open covalent boundaries. Keep the parent
atom correspondence and the boundary-bond records with the fragment. RDKit
sanitation can perceive radicals at the cut endpoints. Conversion to
`rdkit.Mol` raises `NotCompatibleConversionError` when that perception changes
an explicitly declared radical electron count. Use the native fragment and
its recorded boundary for inspection in the parent context.

(Tutorial_Normalize_Aromatic_Bond_Orders)=
## Normalizing declared aromatic bond orders

Use `msm.physchem.normalize_aromatic_bond_orders(molsys)` when already declared
aromatic bonds carry integer single/double orders and your chosen template uses
fractional orders. This experimental representation operation returns a copy in
`molecular_system` and a detached `report`. It replaces integer orders only on
bonds marked `is_aromatic=True`, setting their fractional order to 1.5. Unknown
aromatic flags remain unknown; it does not perceive aromaticity or certify valence.

```python
import molsysmt as msm
molsys = msm.physchem.get_peptide_chemical_template(
    ['PHE'], 'ammonium', 'carboxylate')['template']
normalization = msm.physchem.normalize_aromatic_bond_orders(molsys)
assert normalization['report']['status'] == 'unchanged'
assert normalization['report']['bonded_atom_pairs'].shape == (6, 2)
assert normalization['molecular_system'].chemical_states.get_preparation_history()[-1][
    'report']['schema'] == 'molsysmt.aromatic_bond_normalization@1'
```

Native systems, topologies and chemical-state domains do not require RDKit.
Other forms must supply the stored declarations through their existing adapters.
Choose a state index or the resolved reference; coordinates do not select states
in this operation. Nonselected states and the source remain unchanged. A known
nonaromatic endpoint, unsupported bond stereo, noncovalent aromatic relationship,
invalid endpoints or incompatible orders cause an error before mutation.

The report keeps source bond indices/pairs, original orders, changed indices,
unknown aromatic flags and producer version. Bond orders are dimensionless.
Normalization retains coordinates and units, atom identity, all atom assignments
and connectivity completeness. Changed chemistry invalidates named interactions
on the returned copy. Repeating it on a canonical representation makes no changes.
H5MSM and ChemicalStatesDict retain an independent copy of the report in the
selected state's history, including unchanged repetitions. The original encoding,
bond indices and producer version remain those of that operation. Later extraction
does not make these historical indices valid for the current bond table.
Guanidinium/carboxylate resonance and unknown chemistry
require separate decisions; template assessment still rejects known conflicts.

(Tutorial_Get_Peptide_Chemical_Template)=
## Constructing a peptide template

`msm.physchem.get_peptide_chemical_template()` constructs one linear peptide's
graph from bundled, versioned fragments. You supply ordered amino-acid states
and both terminal choices. It returns a coordinate-free native template,
`template_provenance` and a construction report. No source atoms are matched,
no coordinates generated, and no chemical state chosen from pH or a residue alias.

```python
import molsysmt as msm

peptide_definition = msm.physchem.get_peptide_chemical_template(
    ['GLY', 'GLY'], n_terminal_state='ammonium',
    c_terminal_state='carboxylate')
assert peptide_definition['template'].get_n_atoms() == 9
assert peptide_definition['report']['n_stored_hydrogens'] == 8
assert peptide_definition['report']['n_indexed_hydrogens'] == 0
```

This declares C4H8N2O3 with charged termini. The eight H are counts on its nine
heavy atoms. Both free carboxyl states include OXT. If your input lacks a
required atom, repair the inventory before an exhaustive transfer.

Supported exact, case-sensitive states are:

| Residue family | Explicit state names |
| --- | --- |
| Histidine | HID (ND1 H), HIE (NE2 H), HIP (both H, charge +1). HIS is ambiguous and rejected. |
| Aspartate / glutamate | ASP / GLU (carboxylate, −1), ASH / GLH (carboxylic acid, neutral). |
| Lysine | LYS (ammonium, +1), LYN (amine, neutral). |
| Cysteine | CYS (thiol), CYM (thiolate, −1), CYX (declared disulfide). |
| Arginine | ARG (guanidinium, +1). |
| Other supported states | ALA, ASN, GLN, GLY, ILE, LEU, MET, PHE, PRO, SER, THR, TRP, TYR and VAL. |

Choose each end independently, even for one amino acid. Use `ammonium` or
`amine` for a free N terminus. Proline has one fewer nitrogen-bound H.
`ACE` adds a separate acetyl group and uses the residue's amide inventory.
At the C terminus, choose `carboxylate` or `carboxylic_acid` for a free end.
`NME` adds an N-methylamide and `NHE` adds a primary amide. Both replace
OXT with a C–N link. Only the reference factory accepts `NHE` here.
{ref}`Native cap placement <Tutorial_Add_missing_terminal_cappings>` supports
ACE and NME. Supply exact labels and keep caps out of `residue_names`.

| `hydrogen_policy` | Atoms in the ACE–ALA–NME template | Indexed H | H stored on heavy atoms |
| --- | ---: | ---: | ---: |
| `stored_counts` (default) | 10 | 0 | 12 |
| `explicit_caps` | 17 | 7 | 5 |
| `explicit_atoms` | 22 | 12 | 0 |

Match the H inventory of the system that will receive the assignments.
For example, native cap placement on a heavy-atom peptide adds indexed
cap H. Choose `explicit_caps` for that case. It requires at least one cap.

```python
import molsysmt as msm

definition = msm.physchem.get_peptide_chemical_template(
    ["ALA"], "ACE", "NME", hydrogen_policy="explicit_caps")
report = definition["report"]
assert report["residue_group_indices"].tolist() == [1]
assert report["cap_bond_pairs"].shape == (2, 2)
assert report["n_indexed_hydrogens"] == 7
```

For caps or indexed H, rule 2 records the input residue positions as
`residue_group_indices` on the template axis. ACE occupies group 0.
`cap_bond_pairs` lists the cap links in chain order with carbonyl C first
and amide N second. `peptide_bond_pairs` lists only residue-to-residue
links. Each `template_provenance["terminal_caps"]` entry maps the upstream
names, in source order, to native names and template indices. A stored
H has index `None`. Use an independent correspondence to the observed atoms.
The {ref}`recipe <Cookbook_Applying_Chemical_Templates>` shows how to
apply these links without changing the rest of a peptide.

The provenance field `peptide_hydrogen_policy` gives the exact choice for
rule 2. The generic transfer field `hydrogen_policy` is `stored_counts`
whenever counts are permitted, including on a peptide with indexed cap H.
Free ends with the default policy retain rule 1 and its original graph hash.
With Recorda installed, pass `return_recorda=True` and unpack
`definition, operation`. The entry
`operation.operations[0]["outputs"]["peptide_template"]` records the
terminal choices, H inventory, cap links, source and graph hashes and
checks left open. The full declaration stays with the reference.

For disulfides, declare pairs of **template group indices**, starting at zero:

```python
disulfide_definition = msm.physchem.get_peptide_chemical_template(
    ['CYX', 'GLY', 'CYX'], n_terminal_state='ammonium',
    c_terminal_state='carboxylate', disulfide_group_pairs=[[0, 2]])
assert disulfide_definition['report']['disulfide_bond_pairs'].shape == (1, 2)
```

With an additional ACE the same pair would be `[[1, 3]]`. Pair every CYX
exactly once. CYS and CYM do not declare disulfides. Pair order is normalized for a
deterministic result. The report gives actual template atom pairs for peptide and
disulfide links, with empty int64 arrays of shape `(0, 2)` when appropriate.

The factory uses a pinned Meeko data snapshot and native assembly; neither Meeko
nor RDKit is needed at runtime. Snapshot identity/hash, the curated fragment hash,
offline curation software and the requested assembly are retained separately.
`checksum` hashes the declared assembled graph definition, not an H5MSM file.
The copied/derived source data retain their separate upstream license under
`molsysmt/data/databases/peptide_templates/`. Backbone amide/carboxyl conjugation
is declared during assembly; other assignments use the curated fragment model.

**Absolute atom configurations are optional.** By default the historical
reference makes no declaration. To list the supported positions, pass
`stereocenters=[]`. For a known reference supply triples on the synthetic
group axis, for example `stereocenters=[(1, "CA", "S"), (1, "CB", "R")]`
for a declared Thr after ACE. The third field is an absolute CIP label.
The accepted sites are CA except Gly and CB of Ile or Thr. This rule 3
profile stores `unspecified` at all other atoms. An unassigned potential
centre still prevents strict stereochemical correspondence. The definition
hash incorporates the full site inventory and declarations. A supplied
label does not verify geometry, peptide cis/trans or L/D identity.
Conflicting source assignments are rejected. Modified residues, other caps, cyclic backbones, arbitrary
crosslinks and multiple chains are outside this factory's current scope.

Supply `peptide_definition['template']` and its `template_provenance` to the
existing assessment/application tools, together with your independently accepted
exhaustive map. Their source remains form agnostic. Counts alone still cannot
supply donor-H geometry; use the separately chosen fixed-state H operation after
chemical preparation and pose validation.

Successful factory construction credits MolSysMT as executed software and the
reference snapshot as data in an optional Ackredit scope. RDKit's offline curation
version is provenance, not an executed runtime credit. The template's state retains
an independent construction report including its complete template_provenance;
H5MSM and ChemicalStatesDict preserve it. The declaration also retains the version
of MolSysMT that assembled the reference, separately from the version that applies
it later. Synthetic template indices remain distinct from observed source indices.
Application records the supplied declaration but does not automatically import
reference history. Explicitly archive selected reference records with
`destination.chemical_states.append_preparation_history(records)` when required.

## Preparing an independent example

This small methanol control uses optional RDKit **only to construct the prepared
template**. Its atom order is C, O, three carbon H atoms, then the oxygen H atom.
The source below independently declares those atoms and edges without chemical
orders. You can instead load a prepared native template supplied by another tool.

```python
import numpy as np
import molsysmt as msm
from rdkit import Chem, rdBase

template = Chem.AddHs(Chem.MolFromSmiles('CO'))
builder = msm.MolSysBuilder()
for index, element in enumerate(['C', 'O', 'H', 'H', 'H', 'H']):
    builder.add_atom(atom_id=str(index), atom_name=f'{element}{index}',
                     atom_type=element)
for first, second in [(0, 1), (0, 2), (0, 3), (0, 4), (1, 5)]:
    builder.add_bond(first, second)
builder.set_coordinates(msm.pyunitwizard.quantity(
    np.arange(36, dtype=float).reshape(2, 6, 3) / 10, 'angstrom'))
molsys = builder.build()
correspondence = np.column_stack((np.arange(6), np.arange(6)))
provenance = dict(
    identity='methanol illustrative RDKit template', version=rdBase.rdkitVersion,
    source_uri='smiles:CO', checksum='caller-declared illustrative fixture',
    hydrogen_policy='explicit_atoms')
assessment = msm.physchem.assess_chemical_template(
    molsys, template=template, atom_correspondence=correspondence,
    template_provenance=provenance)
assert assessment['status'] == 'compatible'
```

The illustrative coordinates are a preservation control, not an optimized
conformer or a docking pose. The assessment does not inspect coordinates.

## Completing a declared graph

Choose `connectivity_policy='complete_from_template'` explicitly when the source
has missing edges and declares incomplete or unknown connectivity. The template
must still declare a complete connected covalent graph over **all mapped atoms**.
The source may contain disconnected fragments of that graph. A source claiming
complete connectivity cannot have its missing edges silently reconciled.

For example, remove the oxygen–hydrogen bond from the independent source above:

```python
molsys_fragmented = molsys.copy()
molsys_fragmented.chemical_states.remove_bonds([4])
completion = msm.physchem.assess_chemical_template(
    molsys_fragmented, template=template, atom_correspondence=correspondence,
    template_provenance=provenance, connectivity_policy='complete_from_template')
assert completion['status'] == 'compatible'
assert len(completion['added_bonds']) == 1
assert completion['added_bonds'][0]['atom1_index'] == 1
assert completion['added_bonds'][0]['atom2_index'] == 5
completed = msm.physchem.apply_chemical_template(
    molsys_fragmented, template=template, atom_correspondence=correspondence,
    template_provenance=provenance, connectivity_policy='complete_from_template')
assert completed['molecular_system'].get_n_atoms() == 6
assert msm.get(completed['molecular_system'], n_bonds=True) == 5
```

The operation adds declared edges, not atoms or coordinates. It retains existing
edge evidence and records new edges as `user_defined`, backed by your detached
template declaration. Known chemical conflicts still fail before application.
The same boundary can transfer a caller-prepared peptide or disulfide link; it
does not choose terminal/protonation states or supply curated polymer templates.

New edges can reorder the canonical bond table. In an applied report,
`source_bond_correspondence` is an integer array `(n_original_bonds, 2)` mapping
old to final bond indices. Each `added_bonds` record contains the original
`template_bond_index`, mapped atom pair, chemical fields and final `bond_index`.
After adding edges, the selected state's components are rebuilt: component
indices can change. Whole-input completion regenerates IDs; selected-component
completion retains IDs for unchanged atom sets. Names/types are retained only
for unchanged atom sets and remain missing for merged or split components. Stable
atom order, group/molecule inventory and other states remain unchanged. Retain
the map when referring to original bond indices after this operation.

## Applying and inspecting the result

```python
original_coordinates = msm.pyunitwizard.get_value(
    molsys.structures.coordinates, to_unit='nm').copy()
result = msm.physchem.apply_chemical_template(
    molsys, template=template, atom_correspondence=correspondence,
    template_provenance=provenance)
prepared = result['molecular_system']
assert prepared is not molsys
assert result['report']['status'] == 'applied'
np.testing.assert_array_equal(
    msm.pyunitwizard.get_value(prepared.structures.coordinates, to_unit='nm'),
    original_coordinates)
sites = msm.interactions.hbonds.get_hbond_sites(prepared)
assert sites['donor_hydrogen_pairs'].tolist() == [[1, 5]]
assert sites['acceptor_atom_indices'].tolist() == [1]
```

The source and template remain unchanged. The result preserves source atom
order, string IDs, membership, all coordinate structures, units, box and structure/state
associations. Only absent supported chemical fields in the chosen state are
filled. Existing mechanical parameters are copied, without reparameterization.

If chemistry or its completeness declaration changes, every named interaction
analysis on the returned copy loses its observations and evaluated-structure coverage.
The names remain available for recalculation. The original system's analyses
remain intact. `report['invalidated_analysis_names']` identifies the affected
analyses. An identical application with no chemical changes preserves analyses.

## Choosing states and interpreting failures

Choose source and template states independently with `chemical_state=index` and
`template_chemical_state=index`. The default `'reference'` uses each input's
resolved reference; `None` has the same meaning. Ambiguous references are
`unassessed`, and invalid explicit indices raise. `'structure'` is unavailable:
this operation selects chemical states independently of structures. Unselected states
and existing structure-to-state associations remain unchanged.

The assessment uses schema `molsysmt.chemical_template@1`:

| Status | Meaning |
| --- | --- |
| `compatible` | All supported correspondence checks passed and required template fields are declared. |
| `conflict` | An explicit assignment, graph or element correspondence conflicts. |
| `unassessed` | Required information, supported scope or representation normalization is unavailable. |
| `applied` | Application completed on an independent system. |

Malformed maps or provenance raise argument diagnostics. An unresolved assessment
is inspectable; application raises `msm.StructuralInconsistencyError` with the
detached assessment in `error.report`. Inspect indexed `issues` and their
`reason_code`, `side`, `field` and `diagnostic_code`. Failure changes neither input.

Missing assignments are distinguished from declared single bonds or neutral
charges. Existing explicit values cannot be overwritten. Differing aromatic/
Kekule encodings and stereo-reference encodings requiring normalization stay
unassessed; equality of chemical states is not guessed. Supported stereo-reference
atoms are remapped with the orientation of each stored bond endpoint.

## Retaining provenance and saving chemistry

The report retains the exact detached map, original state indices, assigned and
preserved fields, graph/completeness justification, template declaration and
producer version. Formal charge uses elementary charge units. Stored inferred
edge evidence remains inferred after assignment; it does not become an explicit
bond declaration. `unassessed_checks` records limits including valence, environmental
protonation, stereogenicity, conformer quality and force-field/docking readiness.

Each successful application also attaches an independent copy of the report to
the selected state. Use `molsys.chemical_states.get_preparation_history()` (or
pass `chemical_state=index`) to obtain a tuple of historical records. Each
record declares `index_scope='operation'`, the original output atom/bond counts
and state index, and the complete provider report under `report`. Assessment
and failed application do not append records. A successful repetition appends
another operation, including when no chemical field changed.

Public H5MSM 0.5 conversion and `ChemicalStatesDict` preserve this history,
including typed NumPy maps, units, template declarations and original producer
versions. Reading does not repeat preparation or credit another calculation.
The returned tuple and nested values are independent copies: editing them or
the separately returned `report` cannot change stored evidence.

**History retains the indices of the original operation.** Copying, extraction,
reordering, merging and later edits do not rewrite those maps or certify the
current chemistry. After extraction, the historical output count may differ
from the current count. Retain your extraction/reinsertion maps separately; do
not address the current system directly with an index from an old report.
Merge concatenates source histories in input order, preserving each record's
original domain. Fixed-state H generation and terminal attachment also attach
their reports automatically, with original source structure counts and evaluated
structure indices. When reinserting H generated on an isolated component, use
`destination.chemical_states.append_preparation_history(records)` to archive
selected producer records explicitly. Import retains original domains and append
order; it does not align axes, apply chemistry or validate authenticity.
Aromatic normalization attaches its original-order report to the returned copy;
peptide-template creation attaches its construction report and declaration to
the reference template. Their original operation domains remain intact, including
when reference records are explicitly archived in a destination.
`MolSysDict` 0.1 cannot store history and rejects its loss;
use H5MSM or `ChemicalStatesDict`. The reports are not directly JSON serializable.

After preparing components separately, you can use `msm.merge()` to construct a
new analysis system. Its atom indices differ from the original complex; retain
the extraction maps and mark generated atoms as having no deposited source index.
Full-graph recognizers can then examine the included declared chemistry before
filtering an interface. The {ref}`prepared-interface recipe
<cookbook-prepared-interface>` demonstrates named interactions and H5MSM
roundtrips. This does not extend the exhaustive template-map contract to partial
assignment on an arbitrary complex, certify excluded chemistry or refine H
geometry in the environment.

Successful application returns portable executed-MolSysMT attribution and credits
it inside an optional Ackredit scope. Assessment and failed application do not
credit completed preparation. Loading chemistry or inspecting a saved report
does not repeat the calculation. Optional Ackredit absence/failure cannot change
the scientific result. Template declarations and software credit have distinct
roles; template correctness is the responsibility of its selected provider.

:::{seealso}
:class: dropdown

- {ref}`Tutorial_Chemical_Readiness` for stored-field inspection.
- {ref}`Cookbook_Applying_Chemical_Templates` for the workflow and save boundary.
- {ref}`Tutorial_Get_CIP_stereochemistry` for explicit stereochemical analysis.
:::
