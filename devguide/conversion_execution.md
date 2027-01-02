# Conversion execution coverage

This operational guide accompanies uibcdf/molsysmt#181. Reachability evidence,
conversion fidelity and scientific accuracy are distinct claims.

## Comparing conversion and access coverage

On 2 January the `resident-files-v56` inventory assigns 590 of 608
directions. The [AtomGroup adapter](../molsysmt/form/MDAnalysis_AtomGroup/to_mdtraj_Trajectory.py)
uses the same parent selection and segment transfer as the Universe
adapter. The [resident graph checks](../tests/conversion_truth/test_declared_native_edges.py)
exercise the adapter and public dispatch. The 18 unassigned routes
remain unchanged.

The preceding `resident-files-v55` inventory assigned 589 of 607
directions. The [MDTraj GRO reader](../tests/form/file_gro/test_provider_selection_contract.py)
now exports its topology directly. Out of 229 external nonidentity
directions, 172 have a native alternative. For 165 the direct route and
both native legs have assigned cases. These counts reflect the declared
graph. Check the actual retention of inventory on each leg before using
an alternative. The [GRO reader now carries both domains](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#mdtraj-reader-projections-on-2-january-2027)
into MolSys, with a partial provider graph and one retained atom axis.

After the [MDTraj reader inventory checks](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#pdb-and-gro-provider-inventories),
`python -B devtools/scripts/audit_form_attributes.py --consolidation`
counts 4,101 read declarations on 99 forms. Of these, 2,432 are direct,
181 derived and 1,488 through conversion alone. None is unreachable.
There are 273 partial field declarations and 45 unadvertised getter
candidates. The six new atom-position declarations are partial because
these sources supply no parent inventory. The three new structure-position
declarations cover their entire catalogued scope.
The twenty new partial declarations cover reader-level fields with
limited hierarchy. There are 543 setter candidates and 60 inventory and 64 structure
iterator candidates. The new PDB and GRO routes join the two
inventory routes for a
[borrowed MDTraj HDF5 reader and its file path](../tests/form/mdtraj_HDF5TrajectoryFile/test_iterator_contract.py).
These counts describe available paths. A numerical
or identity check still needs an independent reference.

The following comparison retains its original revision.

At [67cffcc13](https://git.uibcdf.org/MolI/molsysmt/commit/67cffcc13029a7bbff6b7d5ce56d109525c67303)
the combined report for `resident-files-v54` lists 584 assigned directions
of 602. Of the 228 external nonidentity directions, 166 have a native
alternative and 159 have assigned cases for the direct route and both
native legs. The [unassigned directions](#uniprot-and-alphafold-identifiers-on-28-december-2026)
remain 15 PyTraj, two CuPy and the tested AlphaFold DB FASTA refusal.
Keep PyTraj deferred. Resume CuPy with a compatible provider and device.

The 99 forms have 4,005 read declarations, including 1,479 through a
conversion alone and 245 with partial element coverage. There are 541
candidate setters, 55 inventory cursors and 60 structure cursors. For the
91 forms with all outgoing directions assigned, the counts are 3,611
declarations, 203 partial, 333 setters, 50 inventory and 55 structure
cursors. These are static routes. See the [execution controls](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#resident-mdtraj-and-system-queries-on-29-december-2026).

Of the remaining system-level gaps, [XYZ](../tests/form/XYZ/test_public_coordinate_delivery.py)
requires an explicit atom query. CuPy and PyTraj lack a local provider.
The [entry readers](../molsysmt/form/_structure_entry.py) declare the
catalogue field but report partial charges absent for PDB and AlphaFold IDs.
The other gaps concern individual element levels. A coordinate-only record
does not define groups or chains. An isolated topology cannot assign
chemical components. Keep the [level review](forms_and_conversions.md#four-checks-per-form)
under #29 for documented levels with missing evidence.

### Previous inventory

The [29 December ParmEd check](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#parmed-access-on-29-december-2026)
used `resident-files-v54`. Across 99 forms, 584 of 602 directions
had assigned cases. The 91 forms with every outgoing direction assigned
still accounted for 3,611 read declarations, 333 candidate setters and
50 inventory and 53 structure iterator candidates. Each needs its own
access checks. The [18 remaining directions](#uniprot-and-alphafold-identifiers-on-28-december-2026)
include the AlphaFold DB to FASTA refusal.

### Earlier comparison

At [c27b7b47d](https://git.uibcdf.org/MolI/molsysmt/commit/c27b7b47d6e70fef70ad120257cedf7c3fded863)
on 27 December 2026, joining the execution plan to the fidelity audit by
ordered source and target gave the following counts.

| Direct directions | Exhaustive Tier 1 preflight | Scoped Tier 1 preflight | Outside the Tier 1 pair audit | Total |
| --- | ---: | ---: | ---: | ---: |
| Assigned to the execution profile | 63 | 343 | 105 | 511 |
| Outside the execution profile | 0 | 66 | 23 | 89 |

All outgoing directions of 81 of the 99 forms were already assigned.
Those 81 accounted for 3,082 attribute declarations, 313 candidate
setters on declared attributes and 21 inventory and 33 structure iterator
candidates. Reviewing only the 18 remaining sources misses these operations.
The counts describe registrations and planned checks. Use the
[four controls](forms_and_conversions.md#four-checks-per-form) and dated
results to establish which operations work on a given input.

### Reproducing the combined inventory

Run from the repository root after changing the execution profile or an adapter.

```bash
python devtools/scripts/audit_form_attributes.py --consolidation
python devtools/scripts/audit_form_attributes.py --consolidation --form string:pdb_id
python devtools/scripts/audit_form_attributes.py --consolidation --json
```

The first command summarizes all forms. The second includes the selected
source's registered targets, read counts, individual setter candidates,
cursor owners and native paths. Repeat `--form` for additional sources.
The last includes all source and route rows. For getter paths by element,
run `python devtools/scripts/audit_form_attributes.py --form string:pdb_id`.

The [report](../devtools/scripts/audit_form_attributes.py) checks the
[execution plan](../devtools/scripts/audit_conversion_execution.py)
against the live graph before joining it to [Tier 1 preflight](../devtools/scripts/audit_conversion_fidelity.py)
by ordered pair. Assigned means covered by the smoke plan. Outside Tier 1
means the pair is outside that audit. Neither says how a conversion ran.
`access_all_outgoing_assigned` covers forms with at least one outgoing
direction and none unassigned. A read declaration can be reachable at
one element level and missing at another. The `partial_levels` count
overlaps the read path counts.

For [external nonidentity pairs](../devtools/scripts/audit_native_conversion_routes.py),
`native_paths` lists the intermediate domains with both legs registered.
The empty object means no path through the domains checked. Null marks
an identity or a pair with a native endpoint. The source filter applies
after finding paths in the full graph. Each direction counts once,
including when several domains connect it. For
`direct_and_both_legs_assigned`, the direct case and both legs through
one common domain must all appear in the plan. See the
[regression cases](../devtools/tests/test_form_consolidation.py).

Use the [decision criteria](pending_proposals/release_1_0_execution_plan.md#deciding-between-a-direct-and-a-native-route)
and [first comparison](release_1_0_status.md#consolidation-on-28-december-2026)
to turn a candidate into a tested decision. The inventory reads metadata
and leaves runtime dispatch unchanged.

## AMBER molecule ownership on 28 December 2026

[File and in-memory controls](../tests/form/file_prmtop/test_molecule_partition.py)
check the native projection, getter, edit refusal and inventory cursor.
Use `file:prmtop → openmm.AmberPrmtopFile → molsysmt.MolSys` as the
shared path. The native Topology projection uses the same construction.
Going through the standalone OpenMM Topology first loses
`ATOMS_PER_MOLECULE`. A generic chain or component grouping cannot
recover every such partition. The [original input](archive/resolved_bugs/amber_molecule_partition.md)
also checks a separate DCD on the unchanged atom axis.

## Biopython sequences on 28 December 2026

The [position controls](../tests/form/biopython_Seq/test_position_contract.py)
exercise the three declared attributes on both forms. Case-sensitive
name selection, position order, repeated positions, empty records and
partially defined sequences use the same group axis. Keep in-memory
record metadata and the direct sequence routes. A protein-only native
projection would require an alphabet decision and does not preserve
arbitrary letters or annotations. No converter pair was added or removed.
The [publication tests](../tests/form/biopython_Seq/test_sequence_publication.py)
also exercise failed writes after a header and check the original bytes.

```bash
python -B -m pytest --receptor=llm -q tests/form/biopython_Seq \
    tests/conversion_truth/test_declared_sequence_edges.py tests/form/file_prmtop
```

## FASTA and PIR files on 28 December 2026

[Profile v54](https://git.uibcdf.org/MolI/molsysmt/commit/8d5aaaf1d3a57db299f110a1b88394382501f858)
adds the PIR routes to Topology and MolSys. The
[sequence controls](../tests/conversion_truth/test_declared_sequence_edges.py)
exercise the registered directions through the adapters and the public API.
Direct extraction of sequences keeps record boundaries. Projection through
a native inventory and then to a single string can concatenate records.
Keep the direct routes for independent sequences and raw record metadata.

| Profile v54 | Exhaustive Tier 1 preflight | Scoped Tier 1 preflight | Outside Tier 1 | Total |
| --- | ---: | ---: | ---: | ---: |
| Assigned | 63 | 407 | 114 | 584 |
| Unassigned | 0 | 2 | 16 | 18 |

Of 228 external nonidentity pairs, 166 have a native route. The profile
assigns the direct route and both native steps for 159 pairs. Equivalence
still requires comparisons on the same inputs. The 18 unassigned directions
cover two CuPy, 15 PyTraj and one AlphaFold FASTA export. The last has a
tested refusal and an [independent proposal](pending_proposals/define_model_aware_alphafold_sequence_and_fasta_export.md).

Across 99 forms the combined audit counts 3,981 declared reads, including
1,457 through a conversion alone and 302 with partial element coverage.
It finds 541 candidate setters, 40 inventory and 49 structure cursors.
The 91 forms with every outgoing direction assigned still account for
3,587 reads, 333 setter candidates and 36 and 45 cursors respectively.
Sequence files have a meaningful inventory without atoms. The
[occurrence tests](../tests/form/test_sequence_file_inventory.py) exercise
89 getters per form, including an empty middle record, repeated labels,
ordered selections, read-only ownership and iterator chunks.

```bash
python -m pytest --receptor=llm -q -m "not network" \
  tests/form/file_fasta tests/form/file_pir tests/form/test_sequence_file_inventory.py \
  tests/form/string_uniprot_id tests/conversion_truth/test_declared_sequence_edges.py
python devtools/scripts/audit_conversion_execution.py
python devtools/scripts/audit_form_attributes.py --consolidation
```

### Cost of reading selected positions

Local measurements used Ixtlilton, Linux x86-64, Xeon E5-2630 v4,
Python 3.14.10, Biopython 1.88 and NumPy 2.5.5 with one thread. Write
two records with the same ID, different descriptions and the sequence
`AEQVKSCILGHNMPDFTYRW` repeated 2,500 times per record. Use the P1
record type for PIR. Warm each public call once and take the median of
five blocks of two calls. The three-position query was
`msm.get(path, element="group", selection=[99999, 0, 99999], group_name=True, chain_index=True, entity_id=True)`.
It returned TRP, ALA, TRP and chain indices 1, 0, 1 with three identical
source IDs. Timings are milliseconds per call.

| Query on 100,000 positions | FASTA | PIR |
| --- | ---: | ---: |
| Count groups and chains | 1.961 | 2.038 |
| Three group indices and names | 2.420 | 2.506 |
| Names, chain indices and entity IDs | 2.717 | 2.801 |

An intermediate implementation expanded all group names before the last
query and took 35.501 and 34.447 ms. Expanding only selected positions
removes that cost. Both versions still read the complete sequences.
Small files incurred overhead relative to `4cf46dee6`. With 12 repeats
per record and selection `[479, 0, 479]`, the group index and name query
went from 0.869 to 1.180 ms for FASTA
and from 0.930 to 1.206 ms for PIR. Counts went from 0.563 to 0.760 and
0.602 to 0.800 ms. These are medians of nine blocks of five calls.

## UniProt and AlphaFold identifiers on 28 December 2026

At [21b75e1fe](https://git.uibcdf.org/MolI/molsysmt/commit/21b75e1fef31d2ddece9346ad4d1681064e13849), `resident-files-v53` adds the three
[UniProt](../tests/form/string_uniprot_id/test_offline_access.py) directions
and 15 [AlphaFold](../tests/form/string_alphafold_id/test_offline_access.py)
directions. Each ran through the registered adapter and `msm.convert`.
The [AlphaFold FASTA refusal](../tests/form/string_alphafold_id/test_fasta_refusal.py)
remains outside the successful cases. Together with two CuPy and 15 PyTraj
directions it accounts for all 18 unassigned routes.

| Profile v53 | Exhaustive Tier 1 preflight | Scoped Tier 1 preflight | Outside Tier 1 | Total |
| --- | ---: | ---: | ---: | ---: |
| Assigned | 63 | 407 | 112 | 582 |
| Unassigned | 0 | 2 | 16 | 18 |

| Static access counts | All 99 forms | 91 forms with all outgoing directions assigned |
| --- | ---: | ---: |
| Declared reads | 3,969 | 3,575 |
| Reads relying on conversion alone | 1,457 | 1,337 |
| Reads with partial element coverage | 290 | 248 |
| Candidate setters on declared attributes | 541 | 333 |
| Inventory and structure iterator candidates | 38 and 49 | 34 and 45 |

The static partial-level count includes 21 UniProt fields on an inventory
without atoms. Compare the 89 supported getters with a local FASTA topology
and check missing atomic and structural data separately. For AlphaFold the
357 getter checks use the same native reference as PDB. The fixture relabels
the 1VII entry and block for a two-fragment response. This checks transport,
order, labels and numeric values. It supplies no biological evidence for
a predicted structure. At 596 atoms, disabling bond inference leaves 565
bonds instead of 602. The two policy outcomes agree on the grouped query,
MDTraj and OpenMM topology routes.

Of the 228 direct external nonidentity directions, 163 have a registered
native alternative. For 156, cases now cover both native steps and the
direct route. Retain original downloads and descriptor sequence reads.
They preserve different source evidence from serialization of the
projected structure. Reuse the native projections for structure exports.

```bash
python -m pytest --receptor=llm -q -m "not network" \
  tests/form/string_uniprot_id tests/form/string_alphafold_id \
  tests/form/string_pdb_id tests/form/test_remote_file_publication.py \
  tests/form/test_generated_writer_lifecycle.py
python devtools/scripts/audit_form_attributes.py --consolidation \
  --form string:uniprot_id --form string:alphafold_id
```

### P52270 offline comparison

Use the Sabueso capture at `sabueso/local_data/validation/prediction-confidence-164-20261211`
under the [shared data root](shared_development_data.md). Verify these files
before replay.

| File | SHA-256 |
| --- | --- |
| `AF-P52270-F1-prediction-api.json` | `f4a42682a479b14597601351fa5cec6402ee8287c7edb86f30f1100deb193917` |
| `AF-P52270-F1-model_v6.cif` | `5f33a9bc769eed6f07d4e775431d714137fbc7f5a0d1bfcf1609c79683d66c41` |

Replay the original JSON for the sequence. For the separate structure test,
remove only `bcifUrl` from the first descriptor in memory and encode the
result with `json.dumps(rows).encode()`. The capture has the advertised
CIF file. It lacks the binary file. The resulting metadata SHA-256 is
`afb058f123122f575dcddd7afe84e1168bd2863aa63c0587bac87023c439a960`.
At the two URL boundaries in the [test fixture](../tests/form/string_alphafold_id/test_offline_access.py),
return the metadata for the P52270 prediction URL and the original CIF
for `cifUrl`. Reject any other request. Keep the files unchanged.

The 251 descriptor positions agreed with the projected sequence on
this input. Reading the original CIF path and the versioned identifier
gave identical atom and group tables, coordinates, occupancies and B
factors for 1,925 atoms in 251 groups. The recorded CIF digest matched.
Selection `[0, 2, 9, 25, 130, 221, 900, 1900]` reopened through H5MSM
with IDs `1, 3, 10, 26, 131, 222, 901, 1901` and exact coordinates.
For that selection, direct export and export via MolSys gave identical
PDB text after normalizing the time of day on the creation remark.
A delayed repeat confirmed that only this field changed. Both routes agreed on atom labels, group and chain labels,
bond pairs and coordinates in MDTraj Trajectory and OpenMM Modeller.
Against the native coordinates, the largest absolute differences were
`5.48e-8` nm or less in MDTraj and zero in OpenMM. This replay did not
contact the service or test its current catalogue.

### Cost of selected entry exports

At [21b75e1fe](https://git.uibcdf.org/MolI/molsysmt/commit/21b75e1fef31d2ddece9346ad4d1681064e13849),
validating explicit atom positions built a full system before the adapter
built it again. [4a8ce995b](https://git.uibcdf.org/MolI/molsysmt/commit/4a8ce995b596d83519f724790ffe2350295168d2)
validates the same bounds from the parsed atom sites when one row is
one retained atom. Fall back to the resolved inventory for multiple
models or alternate sites. The [guards](../tests/form/string_alphafold_id/test_offline_access.py)
also check that invalid positions fail before molecular reconstruction,
both with and without bond inference.

[Individual samples and environment](../devtools/data/entry_selection_20261228.json)
cover the P52270 selection above on Ixtlilton, Linux and Python 3.14.10.
Each export includes both offline URL reads and the selected projection.
The via-MolSys route first retrieves the full system on each call. Run
each revision in its own interpreter on logical CPU 3, with the same
Rust extension, bundled data and single-thread settings. Warm each
route once and alternate their order for five rounds. Collect garbage
before starting each timer. Measure peak Python allocations on a
separate call. Neither metric includes network latency.

| Target | Direct before (ms) | Direct after (ms) | Via MolSys after (ms) | Direct peak before and after (bytes) |
| --- | ---: | ---: | ---: | ---: |
| MDTraj Trajectory | 675.985 | 396.600 | 394.726 | 4,885,195 and 4,460,186 |
| OpenMM Modeller | 672.494 | 401.614 | 391.896 | 4,884,811 and 4,463,676 |
| PDB text | 673.492 | 398.135 | 394.168 | 4,885,585 and 4,460,293 |

Times are medians on a shared node. The direct adapters now cost about
as much as the explicit composition in this example. Keep the single
native projection and thin exports. These results do not establish
throughput on ensembles, remote retrieval time or process memory bounds.

## PDB identifiers on 28 December 2026

At [9afc44f83](https://git.uibcdf.org/MolI/molsysmt/commit/9afc44f83a14af046634ff54330c38f307bb8f3f),
`resident-files-v52` assigns 564 of 600 directions. Of these, 63 have
exhaustive Tier 1 preflight, 390 have scoped preflight and 111 fall
outside that audit. All 19 directions from `string:pdb_id` ran against
[local response bytes](../tests/form/string_pdb_id/test_offline_access.py)
through the registered adapter and public API. Eighteen have scoped
preflight. Eight of 15 external nonidentity directions have a native
alternative with both legs assigned. The network service was outside
the replay.

| Access inventory | All 99 forms | 90 forms with every outgoing direction assigned |
| --- | ---: | ---: |
| Declared reads | 3,945 | 3,554 |
| Reads relying on conversion alone | 1,457 | 1,337 |
| Reads with partial element coverage | 269 | 227 |
| Candidate setters on declared attributes | 541 | 333 |
| Inventory and structure iterator candidates | 36 and 48 | 33 and 45 |

Across all forms, 148 of the 228 external nonidentity directions have
cases for the direct direction and both legs of a native alternative.
For the PDB identifier, 64 of 70 declared reads have direct routes,
five are derived and velocities rely on conversion. Partial charge has
limited element coverage. The [access contract](forms_and_conversions.md#pdb-entry-identifiers)
distinguishes declarations from supplied observations.

```bash
python -m pytest --receptor=llm -q -m "not network" \
  tests/form/string_pdb_id tests/basic/test_get_attributes.py \
  tests/form/mmcif_PdbxContainers_DataContainer/test_connectivity_policy.py
```

**Follow-up in [cc1c53172](https://git.uibcdf.org/MolI/molsysmt/commit/cc1c53172c6858bb7f345376b4ecc55f3d6fb509).**
With a selected atom inventory and repeated models, 1L2Y exposed an
obsolete refusal in the public H5MSM writer. The registered adapter
already used the projected native chains. Both routes now preserve the
same selected labels, coordinates, occupancy, B factors and assembly
scope. The [two-chain cases](../tests/form/file_h5msm/test_validated_bioassembly.py)
exercise H5MSM 0.5, 0.6 and 1.0, including chain 1 becoming chain 0 and
discarding an operation that requires a missing chain. The structures-only
[refusal](../tests/form/file_h5msm/test_structures_v05_probe.py)
remains in place. No schema change is required.

### PDB topology route measurements

Compare [764046b68](https://git.uibcdf.org/MolI/molsysmt/commit/764046b687c9ae7124a448ce241abd938f4fb54b)
and 9afc44f83 in separate Python processes with the same installed
providers and native extension. Use the bundled `1vii.bcif.gz` with
SHA-256 `f83178c87d20d4cc97058b0d06a2c6f30578d57053c5762b300f6ffa49994ac8`.
Replace `molsysmt._private.download.urlopen` locally with a fresh
`BytesIO` over those bytes for each request to the expected URL.
With [the measurement helper](../devtools/scripts/audit_native_conversion_routes.py),
call `msm.convert("pdb_id:1VII", to_form=target, selection=selection)`
once to warm up, five times for the median and once separately for
the peak traced by `tracemalloc`. Selected positions were `[0, 1, 3, 8]`.

| Target and selection | Previous median (ms) | New median (ms) | Previous Python peak (bytes) | New Python peak (bytes) |
| --- | ---: | ---: | ---: | ---: |
| OpenMM Topology, all | 421.842 | 106.583 | 1,827,744 | 1,589,834 |
| OpenMM Topology, selected | 195.881 | 175.209 | 1,646,285 | 1,570,106 |
| MDTraj Topology, all | 447.999 | 84.094 | 1,576,610 | 1,578,586 |
| MDTraj Topology, selected | 519.932 | 174.948 | 1,646,271 | 1,575,642 |

Keep the shared native projection for these two routes. It restored
`H1` and preserved IDs `1, 2, 4, 9` instead of renumbering the selected
OpenMM atoms. Both selected routes used one request, down from two.
Full requests stayed at one. The updated 596-atom projection delivered
602 bonds by default and 565 with inference disabled. MDTraj serials
use native string labels. The label comparison normalized serials to
strings. These Linux/Python 3.14.10 measurements used a shared host.
They exclude network latency and native allocations. The full MDTraj
case used slightly more traced memory.

## GRO access on 27 December 2026

After [the GRO change](https://git.uibcdf.org/MolI/molsysmt/commit/a55951533de1b6beeec86fb2fad91ad1e18c829c)
the execution profile still covers 545 of 600 directions. The 89 sources
with every direction assigned account for 3,484 of 3,942 declared reads,
333 of 541 candidate setters, 32 of 35 inventory and 44 of 47 structure
iterator candidates. The file adapter declares 38 attributes and the native
handler declares 62. Public cursors reuse resident conversion. Review
[the tested scope](release_1_0_status.md#gro-lipid-membership-on-27-december-2026)
before interpreting the declaration counts.

## Graphics projections on 27 December 2026

Profile `resident-files-v51` at [9ec48d0db](https://git.uibcdf.org/MolI/molsysmt/commit/9ec48d0db56aaeae9e05b797fad0a3055505c85f)
adds MolSys to both graphics forms, Topology and Structures to ViewerJSON,
and each graphics form to itself and MolSys. The
[eight directions](../tests/form/molsysmt_ViewerJSON/test_graphics_routes.py)
ran through the registered converter and `msm.convert`. All eight have
scoped preflight. See the [graphics contract](forms_and_conversions.md#resident-graphics-forms)
and [execution record](release_1_0_status.md#graphics-and-ccd-checks-on-27-december-2026).

| Direction | Exhaustive Tier 1 | Scoped Tier 1 | Outside Tier 1 | Total |
| --- | ---: | ---: | ---: | ---: |
| Assigned | 63 | 372 | 110 | 545 |
| Still unassigned | 0 | 37 | 18 | 55 |

Of 99 forms, 89 have all outgoing directions assigned. Those 89 account
for 3,468 of 3,926 read declarations, 333 of 541 candidate setters,
30 of 33 inventory iterator candidates and 42 of 45 structure iterator
candidates. These figures measure the plan. Use the dated runs for
evidence of actual execution and individual access checks.

## Native XYZ projections on 27 December 2026

Profile `resident-files-v50` at [dd3534bc2](https://git.uibcdf.org/MolI/molsysmt/commit/dd3534bc2274e57ff013c2acfc03024d66f0ac66)
adds native MolSys and Structures to `XYZ`. The
[two-route tests](../tests/form/molsysmt_Structures/test_xyz_export.py)
cover the [projection contract](forms_and_conversions.md#xyz-coordinate-edits).
See the [execution record](release_1_0_status.md#native-xyz-projections-on-27-december-2026)
for separate reads, edits and test selections.

| Direction | Exhaustive Tier 1 | Scoped Tier 1 | Outside Tier 1 | Total |
| --- | ---: | ---: | ---: | ---: |
| Assigned | 63 | 364 | 110 | 537 |
| Still unassigned | 0 | 45 | 18 | 63 |

Both new checks are scoped. Both sources still have unassigned exports,
so the access inventory and the 86 fully assigned sources below are
unchanged. Replaying the plan audit alone measures assignments.

## PDB poses on 27 December 2026

Profile `resident-files-v49` at [86db4b548](https://git.uibcdf.org/MolI/molsysmt/commit/86db4b548c708495f884760d743d8e27b3d6c10d)
adds PDB text to OpenMM PDBFile and PDBFixer and native MolSys to PDBFixer.
The [projection and access controls](../tests/form/string_pdb_text/test_pose_exports.py)
exercise all three routes directly and through public dispatch. Compare
the [pose contract](forms_and_conversions.md#reading-pdb-poses-and-editing-pdbfixer)
and the [receiving record](release_1_0_status.md#pdb-poses-and-access-on-27-december-2026).

| Direction | Exhaustive Tier 1 | Scoped Tier 1 | Outside Tier 1 | Total |
| --- | ---: | ---: | ---: | ---: |
| Assigned | 63 | 362 | 110 | 535 |
| Still unassigned | 0 | 47 | 18 | 65 |

The 99 forms declare 3,866 attributes. The inventory finds 535 candidate
setters, 31 inventory iterators and 43 structure iterators. The 86 sources
with all outgoing directions assigned still account for 3,295 declarations,
318 candidate setters and 28 inventory and 39 structure iterator candidates.
Each operation needs its own behavior check. The three new directions have
scoped preflight. The number with exhaustive Tier 1 evidence stays at 63.

## OpenMM construction on 27 December 2026

Profile `resident-files-v48` assigns 532 of 600 directions. The
[constructor tests](../tests/form/openmm_Topology/test_engine_construction.py)
add MolSys and OpenMM Topology to System, Context and Simulation. See
the [access rules](forms_and_conversions.md#constructing-openmm-models-and-reading-a-live-pose)
and the [execution record](release_1_0_status.md#openmm-construction-and-access-on-27-december-2026).
The six new directions have scoped checks, including explicit losses
and strict refusals. They do not qualify for exhaustive preflight.

| Direction | Exhaustive Tier 1 | Scoped Tier 1 | Outside Tier 1 | Total |
| --- | ---: | ---: | ---: | ---: |
| Assigned | 63 | 359 | 110 | 532 |
| Still unassigned | 0 | 50 | 18 | 68 |

The 99 forms have 3,858 declared attributes, 533 candidate setters on
declared attributes and 28 inventory and 40 structure iterator candidates.
Of those forms, 85 have all outgoing directions assigned. They account
for 3,234 declarations, 316 candidate setters and 25 inventory and 36
structure iterator candidates. Use the four checks per form to verify
each candidate on the relevant instances.

## OpenMM System execution on 27 December 2026

Profile `resident-files-v47` adds both outgoing directions of
`openmm.System`. The [particle tests](../tests/form/openmm_System/test_system_snapshot.py)
cover the registered and public routes with independent XML comparisons,
a nonorthogonal box, a known bond energy and an unbound integrator
reused after a rejected request. The [access contract](forms_and_conversions.md#static-openmm-particle-models)
sets the limits of the particle and structure axes.

The profile assigns 526 of 600 directions. Among these 526, 63 have
exhaustive Tier 1 preflights, 353 have scoped Tier 1 checks and 110 fall
outside that pair audit. The other 74 comprise 56 scoped pairs and 18
outside the audit. The 84 sources with all directions assigned account
for 3,179 declarations, 313 candidate setters and 23 inventory and 35
structure iterator candidates. The totals across all 99 forms are unchanged.

## Parsed PDB and mmCIF execution on 27 December 2026

Profile `resident-files-v46` adds three Bio.PDB input directions, the
reverse native system export and nine DataContainer directions. The
[Bio.PDB models](../tests/form/biopython_PDBStructure/test_model_axes.py)
and [parsed mmCIF routes](../tests/form/mmcif_PdbxContainers_DataContainer/test_resident_routes.py)
exercise the registered converter and public dispatcher independently.
Use the [access controls](forms_and_conversions.md#querying-parsed-molecular-structures)
to check how those inputs behave between conversions.

The comparison above now gives the following counts.

| Direct directions | Exhaustive Tier 1 preflight | Scoped Tier 1 preflight | Outside the Tier 1 pair audit | Total |
| --- | ---: | ---: | ---: | ---: |
| Assigned to the execution profile | 63 | 351 | 110 | 524 |
| Outside the execution profile | 0 | 58 | 18 | 76 |

Across 99 forms, the census identifies 3,858 declarations, 531 candidate
setters and 27 inventory and 39 structure iterator candidates. The 83
forms with all outgoing directions assigned still account for 3,176
declarations, 313 candidate setters and 23 inventory and 35 structure
iterator candidates. These need separate behavioral checks. Neither the
profile nor the static census measures lossless conversion.

## Parsed GROMACS execution on 27 December 2026

Profile `resident-files-v45` selects **511 of 600** directions.
The [reader tests](../tests/form/parmed_GromacsTopologyFile/test_resident_readers.py)
add eight routes with separate direct and public calls. The
[ParmEd reverse projection](../tests/form/parmed_Structure/test_gromacs_projection.py)
adds one more. All registered outputs of both parsed readers and
`parmed.Structure` now have assigned execution checks. Of the 89 remaining
directions, 15 touch PyTraj. The Tier 1 fidelity audit still reports
**63 of 472** exhaustive preflights. Exercise and preflight are separate.

```bash
python -m pytest --receptor=llm tests/form/parmed_GromacsTopologyFile tests/form/parmed_Structure/test_gromacs_projection.py
```

See [the checkpoint](release_1_0_status.md#parsed-gromacs-topologies-on-27-december-2026)
for reproducible comparisons. Next take the three `biopython.PDBStructure`
and nine `mmcif.PdbxContainers.DataContainer` outputs together.

## TOP and MDCRD execution on 27 December 2026

Profile `resident-files-v44` selects **502 of 600** registered directions.
[Eight additions](release_1_0_status.md#gromacs-top-and-amber-mdcrd-on-27-december-2026)
have separate adapter and public tests. Four are existing file routes
and four involve explicit MDCRD layouts. The graph grew by four. Only
the two PDB to PyTraj directions remain outside the plan among file
sources. Across all sources, 15 of the 98 remaining directions touch
PyTraj. The parsed-reader follow-up is recorded above.

```bash
python -m pytest --receptor=llm tests/form/file_top tests/form/file_mdcrd tests/form/parmed_GromacsTopologyFile
```

The Tier 1 audit classifies **63 of 472** direct directions as having
exhaustive preflight, including the four MDCRD binding and value routes.
The other 409 have narrower checks. An audited layout cannot establish
that the caller chose the correct topology or box convention.

## Graph and CHARMM execution on 27 December 2026

Profile `resident-files-v42` selects 494 of 596 directions. The 102
remaining directions include six file-source routes. One is the
`file:mdcrd` identity, three start at `file:top` and two go from PDB
to deferred PyTraj targets. The separate Tier 1 fidelity audit marks
59 of 468 directions exhaustive. The [audit tests](../tests/_private/test_conversion_fidelity_audit.py)
check the specific promoted coordinate and text projections while
preserving the narrower scopes of the other reviewed routes.

The [receipt](release_1_0_status.md#graphs-and-charmm-cards-on-27-december-2026)
maps the 18 directions in this block to actual passing nodes. Four
NetworkX tests exercise both direct and public calls. The seven RDKit
outputs, five card file outputs and OpenMM card to MolSys each have
separate direct and public tests. The parsed card identity has an
independent copy and reuse control. The PSF/CRD pair is a multi-input
operation outside the single-source graph.

```bash
python -m pytest --receptor=llm tests/form/networkx_Graph/test_resident_access.py tests/form/rdkit_Mol/test_resident_access.py tests/conversion_truth/test_declared_small_molecule_edges.py
python -m pytest --receptor=llm tests/form/file_crd/test_card_access.py tests/basic/convert/mult_to_one/test_charmm_psf_crd.py tests/conversion_truth/test_deferred_route_requirements.py::test_charmm_crd_ownership
```

## Resident MDTraj execution on 26 December 2026

The [execution receipt](release_1_0_status.md#openmm-forces-and-resident-mdtraj-on-26-december-2026)
contains the selected tests, versions and `resident-routes.json`. This
selection exercises all 23 currently supported targets from the two
resident forms, including the two sequence strings from Topology, the
five sequence and PDBFixer targets from Trajectory, PDB and XTC output.
Both PyTraj targets remain outside the profile. Rerun from the checkout
with the optional providers listed in the receipt.

```bash
python -m pytest --receptor=llm tests/conversion_truth/test_declared_{native,pdb,sequence,trajectory}_edges.py tests/conversion_truth/test_resident_sequence_and_pose_exports.py -k 'mdtraj or reversed_pentamer or native_hub_preserves or single_pose'
python -m pytest --receptor=llm tests/form/mdtraj_Topology/test_inventory_values.py tests/form/mdtraj_Trajectory/test_resident_access.py tests/_private/test_indices.py
```

## Coordinate execution on 26 December 2026

Profile `resident-files-v40` selects 484 directions from 595 registrations,
leaving 111 outside the plan. The removed trajectory form accounts for
three historical directions. The [coordinate module](../tests/conversion_truth/test_declared_coordinate_edges.py)
adds 11 direct and public pairs of checks. Ten directions ran on CPU.
The CuPy target requires its provider and an available device. Review
[access and ordering](forms_and_conversions.md#coordinate-streams-and-the-two-particle-trajectory)
alongside the execution checks.

```bash
python -m pytest --receptor=llm tests/conversion_truth/test_declared_coordinate_edges.py tests/form/test_coordinate_access.py tests/form/file_h5msm/test_lj_trajectory.py tests/form/molsysmt_StructuresDict/test_shared_box.py
```

## Inventory and execution

The declared graph comes from each form adapter's `_convert_to` mapping.
Discovery temporarily enables all capabilities and restores the caller's policy;
installed optional providers must not silently change the declared inventory.

```bash
# Check the plan against the graph; does not execute converters
python devtools/scripts/audit_conversion_execution.py --json

# Run the original six execution modules. Other fixtures are listed below.
python -m pytest tests/conversion_truth/test_declared_native_edges.py tests/conversion_truth/test_declared_h5msm_edges.py tests/conversion_truth/test_declared_pdb_edges.py tests/conversion_truth/test_declared_docking_edges.py tests/conversion_truth/test_declared_gro_edges.py tests/conversion_truth/test_declared_trajectory_edges.py --receptor=llm -n 12

# Run the PSF fixtures and check the graph partition
python -m pytest tests/form/file_psf tests/conversion_truth/test_declared_native_edges.py --receptor=llm

# Exercise the inventory's adversarial controls
python -m pytest devtools/tests/test_audit_conversion_execution.py --receptor=llm
```

`devtools/data/conversion_execution_baseline.json` defines the live
profile. The earlier `resident-files-v11` covered thirteen native
containers and dictionary forms, four
resident MDTraj/OpenMM forms, H5MSM disk/handler forms, PDB file/text/handler
forms, SDF/PDBQT file/text forms, `molsysmt.PDBQTFileHandler` and
`MDAnalysis.Universe`, `MDAnalysis.AtomGroup`, `MDAnalysis.Topology` and
`parmed.Structure`, GRO disk/native handlers and the resident OpenMM/MDTraj GRO readers, DCD/XTC paths and their open MDTraj readers.
The measured 2026-10-27 profile selects
206 of 606 declared edges; 400 remain explicit coverage debt. Earlier native,
engine, H5MSM, PDB and docking-format subsets remain covered.
Every currently declared direct edge between its source/target forms becomes a
parametrized case. A small fresh four-atom, two-structure system supplies each
input; domain fixtures include mechanics parameters and a nonempty interaction
analysis. External water fixtures are built with their providers' own topology
APIs and literal coordinates. Dictionary fixture preparation is not an independent
fidelity oracle. Topology-only sources receive explicit coordinate quantities for
coordinate-bearing targets; a topology alone is not treated as a trajectory.

Each case calls the declared converter with normal argument digestion, then
calls public `convert` with a separately prepared source. Both must return the
declared target form. No runtime exceptions are converted into skips or accepted
failures. Two adversarial controls prove that a broken callable or wrong output
form fails this check. Existing fidelity suites add their separate assertions.

## PSF execution

Profile `resident-files-v33` adds ten
[direct and public checks](../tests/form/file_psf/test_contract.py).
They cover five routes from a PSF file, three from the OpenMM reader
and two writers using a typed MolSys or ParmEd Structure. The
[resident module](../tests/conversion_truth/test_declared_native_edges.py)
already exercises the parsed reader to MolSys. The two retired writers
from bare topologies have no working charge or type columns. The
[preflight](forms_and_conversions.md#writing-parmed-files) identifies
both missing inputs. Use the current JSON inventory for graph counts.

## H5MSM schema and resource boundaries

`test_declared_native_edges.py` executes the resident subset;
`test_declared_h5msm_edges.py` executes every selected edge involving a disk
path or `H5MSMFileHandler`, with fresh temporary sources and destinations. Both
modules derive their cases from the same declared graph and profile. The graph
remains version-agnostic; the fixtures and assertions state their version scope.

The existing low-level legacy adapters read/write 0.4, while public `convert`
writes 0.5 and materializes modular input through the versioned reader before
resident dispatch. File output tests assert 0.4 for raw legacy adapter calls and
0.5 for the public route. This is execution evidence for different supported
paths, not codec parity. No assertion certifies that every registered low-level
adapter directly reads 0.5. The handler supports only 0.3/0.4 and rejects 0.5;
changing that capability is outside this profile.

Handler sources use context managers. New handler results are closed separately;
alias results are closed once by their source owner. Cases assert closed HDF5
identifiers. Setup writes a small 0.4 fixture with the existing legacy adapter;
it is not an independent expected-data oracle.

Additional public 0.5 controls cover a complete system and topology-only,
structures-only, chemical-states-only and interactions-only files. They check
stored domain presence, explicit nm coordinate/box values, named analyses,
parallel occurrence indices, source-axis maps and empty/unevaluated coverage.
A nonconsecutive/repeated structure selection plus atom selection checks geometry
and analysis remapping together. These bounded value assertions supplement the
weaker per-edge smoke promise; they do not certify every format field. A negative
control proves that rejecting 0.5 as a legacy handler does not first materialize
the resident domains.

## PDB execution and serialization

`test_declared_pdb_edges.py` owns every profiled edge involving `file:pdb`,
`string:pdb_text` or `molsysmt.PDBFileHandler`; the resident module excludes them.
The literal PDB witness contains two distinguishable water structures, explicit
CONECT records and angstrom positions, without a network lookup or generated
expected data. Native output fixtures carry topology and coordinates; topology-only
sources receive full-source coordinate quantities and optional cells. Files go to
fresh pytest directories. New handler results are closed separately, while aliased
results remain owned by the input context; source and result buffers are checked.

The per-edge promise remains completion and output form. Mirrored regressions add
byte-preserving copies, matched names/positions after nonconsecutive atom selection,
source owner retention, equivalent nm/angstrom inputs and native multi-structure PDB
output. Text-to-MDTraj scratch paths must disappear after success, reader exceptions
and interruptions, without mutating the input text. These controls do not certify all
PDB fields or make optional OpenMM inference independent of that provider.

## SDF and PDBQT witnesses

`test_declared_docking_edges.py` owns every selected edge involving `file:sdf`,
`file:pdbqt` or `string:pdbqt_text`. Its 19 edges use four SDF variants
(V2000, V3000, a legacy blank version and declared zero valence) or two PDBQT
variants (rigid/ligand). Each of the 48 cases exercises both direct
and public conversion with fresh local inputs and destinations. The five test
modules form a disjoint partition of the selected graph; a guard checks that
nothing selected is omitted or counted twice.

The literal source records are shared with the existing format-contract suites.
Native SDF sources are loaded from the labelled-formate witness, which provides
a complete graph and explicit formal charges, isotopes and radicals. PDBQT native
sources are loaded from explicit AutoDock4 records with nonconsecutive serial IDs,
partial charges and types. A ligand's tree is retrieved separately and supplied
to the native writer; `discard_torsion_tree=True` is explicit when projecting the
complete ligand into MolSys. No typing, preparation or graph completion is inferred.
Native source preparation is not an independent writer oracle.
The valence witness checks explicit virtual-H counts and disabled implicit-H
permission. The expanded format suite separately checks original Vina files,
positive virtual counts, H5MSM persistence and independent reference readers.

Value checks compare literal atom types, SDF isotope/charge/bond assignments,
PDBQT serial strings, partial charges and types, explicit nm positions and exact
identity-file bytes. Wholly unknown PDBQT formal charges remain absent (`get`
returns `None`), not zero or a populated chemical assignment. Rereading generated
files is a bounded round-trip control; existing RDKit/MDAnalysis comparisons and
real-file suites supply their separate reference evidence.

A separate fresh-interpreter guard executes every witness while rejecting actual
module creation for RDKit, MDAnalysis, MDTraj, OpenMM and Vina. Availability-only
queries remain allowed, and both recorded attempts and loaded modules are checked.
It exposed uibcdf/molsysmt#426: declared text used to reach unrelated SMILES
heuristics. Generic registry-confirmed prefix dispatch repairs that path. The
subsequent SDF grammar expansion is tracked separately within uibcdf/molsysmt#215.

## MDAnalysis Universe execution

Seven selected edges use `MDAnalysis.Universe`: its identity, PDB, MDTraj,
MolSys, Topology and Structures outputs, plus the PDB-to-Universe route.
The resident and PDB executors retain their disjoint ownership. Fresh water
universes have three atoms, two distinguishable structures, explicit topology,
charges and cells. Provider-native coordinates use angstroms and box angles use
degrees. These literal inputs do not certify that all attributes survive every
output format. Missing MDAnalysis produces a setup skip; an actual converter
failure remains a failure.

Execution exposed uibcdf/molsysmt#432. The public PDB writer option `multiframe`
now receives boolean validation before side effects. Direct selected-structure
calls pass validated index arrays to MDAnalysis as lists. Separate guards check
both direct/public rejection, unchanged existing destinations, PDB MODEL/atom
record counts and the literal coordinates of the selected structure.

## Coverage debt

The `resident-files-v8` extension covers the four AtomGroup outputs (identity,
Universe, MolSys and Topology), the two MDAnalysis.Topology outputs (identity and
native Topology), and PDB-to-MDAnalysis.Topology. Fresh AtomGroup inputs contain
only two reordered atoms of a three-atom Universe, so even default conversions
cannot accidentally rely on group positions equalling parent indices.

Separate mirrored contracts exercise local selections in both orders through
direct and public calls. They check source labels, retained bonds, native string
IDs, nm coordinates, explicit structure ordering and unchanged source coordinates
and trajectory cursor. MDAnalysis outputs preserve requested atom order; native
extraction uses ascending source atom order. A topology-only conversion has no
structure axis. The PDB executor additionally checks literal atom/group labels
and CONECT bonds in the resulting MDAnalysis topology. These controls qualify
these witnesses, not arbitrary chemical metadata or all MDAnalysis readers.

Edges outside the profile are explicitly listed by source and target, with a
reason, in `accepted_unexecuted_edges`. They are coverage debt, not demonstrated
impossible routes, and existing adapter tests may exercise some of them.
The audit rejects an unaccounted edge and stale debt. New edges within the
profile become cases automatically. Extending a profile requires a real source
fixture and removal of the corresponding debt; do not regenerate the baseline
to absorb a failure. The audit reports planned cases, never successful execution.

Further profiles need file/string fixtures, other external objects and
separately marked network cases. Optional dependencies should produce clear
skips only when genuinely unavailable; a provider-complete qualification must
report those skips explicitly. The thirteen-form native subset needs no external provider; the expanded cases
skip only when MDTraj/OpenMM/MDAnalysis is genuinely unavailable during setup. Conversion
exceptions are never interpreted as optional-provider skips.
Neither a green inventory nor this bounded profile establishes that every
conversion in MolSysMT executes. See [form adapter testing](testing_form_adapters.md)
for value, unit, hierarchy and loss checks.


## PDBQT resident handler extension — 2026-10-23

The `resident-files-v7` profile adds nine declared routes: file/text-to-handler
and the handler's seven direct outputs, including its identity. All nine belong
to the docking executor, with rigid/ligand witnesses, direct/public calls,
independently owned resource cleanup and the fresh-interpreter optional-engine
creation guard. The graph grows by nine executed edges; the 456 unexecuted
edges are unchanged rather than being regenerated to absorb new debt.

These witnesses qualify bounded conversions and source-value contracts. The
separate handler/iterator guard covers homogeneous structure ensembles,
selected blocks and metadata-only reads. The handler retains resident source
text; execution coverage does not certify disk streaming or large-file memory
performance. Remaining scalability work is uibcdf/molsysmt#434.


## ParmEd execution extension — 2026-10-26

The `resident-files-v9` profile adds fifteen routes involving `parmed.Structure`.
Fresh provider-native water structures contain explicit bonds, charges, two
distinguishable coordinate structures and distinct orthorhombic cells in angstroms.
The resident executor owns thirteen routes and the PDB executor owns the two
file routes. The graph is unchanged; only the fifteen newly executed routes
leave the debt inventory. Missing required providers produce setup skips;
conversion exceptions remain failures.

Execution found three broken bridges under uibcdf/molsysmt#463 and incorrect
atom/cell selection correspondence under uibcdf/molsysmt#464. The independent
four-atom, three-structure bridge guard checks both direct and public calls, nm
and angstrom standard-unit policies, source atom ordering, explicit structure
ordering, native string IDs and mechanical charges. It covers distinct cells,
a shared cell, nonperiodic data and cell-only queries without coordinates.
MDTraj topology input remains coordinate-free; its trajectory output to ParmEd
retains selected coordinates and available cells. OpenMM Modeller represents
only the first selected structure and its corresponding cell.

These are route-execution and bounded value contracts. In particular, the
existing native MolSys-to-ParmEd adapter still projects through topology; this
profile does not certify its coordinate or mechanical-parameter transfer.
Full directional field auditing remains under uibcdf/molsysmt#120. No arbitrary
force-field transfer, trajectory-time transfer to ParmEd or release qualification
is established by the executable profile.

## GRO execution and selected-value extension — 2026-10-26

The `resident-files-v10` profile adds 22 already declared routes involving
`file:gro`, `molsysmt.GROFileHandler`, `mdtraj.GroTrajectoryFile` and
`openmm.GromacsGroFile`. No production graph edge is added. The dedicated
`test_declared_gro_edges.py` executor owns these routes and the partition guard
checks it alongside the four existing executors. Fresh literal records, explicit
output files, independent result closure and caller-owned source handles make
execution evidence independent of downloads or existing generated structures.

Initial execution exposes uibcdf/molsysmt#476; the native/OpenMM bridges and
complete-handler copies now execute. Separate literal-value guards expose
wrong OpenMM atom-axis correspondence and consumed MDTraj reader positions,
repaired under uibcdf/molsysmt#477. The guards assert nm coordinates, distinct
triclinic row-vector boxes, ps times when provided, source labels, sorted native
MolSys atom extraction versus requested Structures order, repeated/reordered
structures and unchanged source files/provider positions under nm/pm policies.
MDTraj readers already advanced one structure retain their unread source.
Failure/interruption controls assert actual independent-reader closure.

The native GRO handler remains a resident single-entry reader. Its identity
copy owns an independent parsed entry/buffer. A copied MDTraj reader instead
starts at the beginning of the same backing file with independent mutable
topology; it does not clone its source cursor or disk bytes. Attribute reads
use independent read cursors with shared read-only topology, avoiding a graph
copy for each query. Atom counts use provider metadata without reading a
trajectory. Handler subset/file-output modes remain explicitly unsupported.
These are bounded execution and value contracts, not full GRO dialect coverage,
large-trajectory memory measurements or chemical-preparation qualification.


## DCD/XTC coordinate execution extension — 2026-10-27

`resident-files-v11` adds twelve declared edges without changing the production
graph. `test_declared_trajectory_edges.py` owns paths and open-reader coordinate
conversions, H5MSM outputs, whole-file copies and the MDTraj trajectory XTC writer.
The partition guard requires each selected edge to belong to exactly one executor.

Provider-written literal coordinates/cells supply an independent value oracle,
not a MolSysMT round trip. DCD writes enter MDTraj in angstroms/degrees; XTC
writes enter it in nm/ps. Queries and conversions preserve caller reader position.
Separate value checks exercise reversed numeric atom lists, nonconsecutive and
repeated structure lists, triclinic cells and a non-default application length
unit. These raw coordinate adapters preserve requested atom-list order; this
neither changes resident-native subset policy nor replaces permute_atoms.
DCD provides positional structure labels here; XTC retains its stored step labels
as structure IDs, distinct from the positional structure selection. DCD time
conventions and variant/header preservation are not independently qualified.

File identity conversions and extraction now share the established byte-copy
ownership helper. With all atoms/structures, omitted destinations produce
session-owned copies; explicit destinations are caller-owned and reject source
aliases. copy_if_all=False returns the input only without an explicit destination.
Subset DCD/XTC file serialization is explicitly unsupported and rejects before
any destination write; selected native/H5MSM output remains available. The old
DCD writer did not safely implement ordered subsets, and XTC raised an unbounded
NotImplementedError. No replacement trajectory writer, reader-clone API, schema,
backend or dependency floor is added. These repairs are tracked by #502.

The four remaining declared reader-construction/identity edges are still explicit
debt. DCD's old identity function can alias the input despite copy_if_all=True;
XTC reader cloning raises NotImplementedMethodError. This profile does not count
those functions as successful copies or claim they are implemented. A future
reader-copy decision needs an explicit backing-file/lifetime contract.
