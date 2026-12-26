---
summary: Review the Collantes ECI electric-charge and aggregation contract.
issue: uibcdf/molsysmt#475
status: open
opened: 2026-10-26
closed:
severity: medium
verification: reproduced
area: [physchem, units]
guard:
normative:
blocked_by: []
supersedes: []
---

# Review the Collantes ECI electric-charge and aggregation contract

## What

The original article identifies ECI as an electronic charge index for side-chain
QSAR. MolSysMT exposes it through get_charge(definition='collantes'), wraps it
using the shared elementary-charge unit and sums group scores for higher axes.
The accessible primary abstract does not establish that physical dimension or
an additive net-charge interpretation. This is a suspected semantic mismatch,
not a proven incorrect numerical entry or established alternative unit.

## How

The original abstract is indexed at [PMID 7629809](https://pubmed.ncbi.nlm.nih.gov/7629809/).
The [publisher record](https://doi.org/10.1021/jm00014a022) identifies the 1995
Collantes/Dunn article. Full definition, formula and table remain to be read.
The report was discovered while reviewing ISA under uibcdf/molsysmt#473.

The public call on pentalanine produces five ALA scores of 0.05 in elementary
charge, whereas the physical_pH7 definition is a separate group reference:

```python
import molsysmt as msm
molsys = msm.convert(
    msm.systems['pentalanine']['traj_pentalanine.h5msm'], structure_indices=[0])
score = msm.physchem.get_charge(
    molsys, selection='group_name=="ALA"', definition='collantes')
assert msm.pyunitwizard.get_value(score, to_unit='e').tolist() == [0.05] * 5
```

Executed on Linux/Python 3.14.7 at source 9d7d81d31. The unit wrapper and
higher-level sums are also directly inspected in get_charge.py and the shared
`units = 'e'` declaration in groups/charge.py. Different values between two
named definitions do not themselves prove that either implementation is wrong.

## Why

A QSAR score must not be interpreted as a force-field charge, assigned formal
charge or independently verified net molecular charge merely because the API
returns a quantity. A source-parity guard cannot establish physical meaning.

## Scope and acceptance

Read the original definition and formula, establish dimension and justified
aggregation, and check the original table. Decide whether a distinct public
ECI descriptor route or a qualified compatibility contract is appropriate.
Then align naming, docs, provenance, units and meaningful guards. Do not alter
physical_pH7 or OpenMM behavior, infer atom charges or guess a replacement unit
from the descriptor's name. Until that review, existing numerical behavior is
preserved and its semantic uncertainty is explicit. No new algorithm, optional
provider, scientific certification or dimensional correction is implemented.

## Scientific-evidence scope correction — 2026-10-26

The prior machine-readable registry classified the whole get_charge API as
validated, including a test described as independently transcribed original
Collantes values. That provenance is unsupported by the current primary-reference
review: the original table, dimension and aggregation have not been read and
verified. Matching the retained legacy numbers is not an independent oracle.

The registry now classifies get_charge as partial. Physical_pH7 Arg/Asp/Ala
reference checks and independently declared OpenMM parameters retain their
bounded evidence; the Collantes node is removed from the scientific inventory.
Its unchanged numeric/wrapper/sum assertions move to
`tests/physchem/test_collantes_legacy_contract.py`, explicitly as compatibility
regression. No values, units, sums, signatures or runtime dependency change.
The maintained scientific-validation contract and generated matrix carry this
boundary. This corrects the evidence claim, not the unresolved physical contract;
#475 remains open, and #473 still needs original ISA units and normalization.

The scoped registry/reference/legacy regression and changed get_charge doctest
selection passes 26 cases on Linux/Python 3.14.7 (two expected legacy-H5MSM
warnings). The numerical assertions were moved intact; no original paper access
is claimed. Commands, hashes and the remaining primary-reference requirement are
recorded in [the evidence-scope receipt](../../devtools/data/collantes_evidence_scope_20261026.json).

## Third-party implementation audit — 2026-10-26

At maintainer request, official AAindex1 and pinned modlAMP/Peptides R sources
were audited. The 566-record AAindex1 text has no identified Collantes/ISA/ECI
record under the searched authors, names, PMID and page number. modlAMP's
ISAECI table agrees with all twenty current ECI values, but attaches no physical
unit or independent net-charge interpretation. Its generic calculate_global
flattens and averages numeric scale entries; accepting arithmetic is not a
physical charge-additivity statement. Its GlobalDescriptor.calculate_charge
uses an independent pH/pKa method. Peptides R's reviewed R/manual text exposes
no identified Collantes table, and charge likewise uses pH and pKa.

This is compatibility evidence, not verification of e units or physically
justified aggregation. Existing ECI quantities/sums stay unchanged and this
issue remains open as the original-paper reminder. It is not replaced by ISA's
new provisional area-quantity convention. Exact sources, hashes and exclusions:
[the shared source audit](../../devtools/data/collantes_external_sources_20261026.json).

## Bounded public-claim review — 2026-11-08

The retained pre-1.0 convention is explicit in the maintained scientific
validation contract. Public get_charge introductions and Returns no longer
present ECI as certified physical charge or formal-charge assignment; the
validation index excludes ECI from its physical_pH7 reference row. The Tool
and Common Core retain the same qualification. ISA remains provisionally
typed by the earlier maintainer decision. Original values, units, wrappers
and aggregation are unchanged; original-paper verification is still pending.
This closes no primary-reference question and promotes no scientific evidence
classification. Scoped execution/documentation acceptance is recorded separately.

## Source of the historical tables

Diego added both 20-entry dictionaries on 3 June 2020 in `17faa5dad`.
The charge module already contained the pH 7 scale. That commit appended
Collantes ECI and created the surface-area module for ISA. The comments
identify Collantes and Dunn, journal, year, volume and pages. The commit
and the two original files give the article as their sole source citation.
[Original MolSysMT change](https://git.uibcdf.org/MolI/molsysmt/commit/17faa5dad9511bbfcfa1c19f9f8be5d87c0c6881)

The modlAMP revision dated 15 July 2019 already contained every one of
these 40 labeled values. The same MolSysMT commit also added all 20
McMeekin refractivity entries with the same values as modlAMP, including
the nine-decimal entries. Both bibliography strings in the MolSysMT
comments occur in modlAMP's descriptor documentation with the same
wording and punctuation through the page ranges. This combination makes
modlAMP a likely transcription source. A common intermediary could also
account for it. [2019 ISA/ECI table](https://github.com/alexarnimueller/modlAMP/blob/263b904754d7b7690abe571091fdf149463e8ba9/modlamp/core.py#L863) ·
[2019 refractivity table](https://github.com/alexarnimueller/modlAMP/blob/263b904754d7b7690abe571091fdf149463e8ba9/modlamp/core.py#L941) ·
[2019 source citations](https://github.com/alexarnimueller/modlAMP/blob/263b904754d7b7690abe571091fdf149463e8ba9/modlamp/descriptors.py#L721)

## Comparison with published application tables — 2026-12-02

At `809303713`, the public group-level `get_charge(definition="collantes")`
lookup matched 17 of 20 ECI entries in Table 1 of Marrero-Ponce et al.
(2015). The comparison used the residue labels in the authors' accepted
manuscript, PDF page 35. Its SHA-256 is
`453025309e521f97dd770cdcaaf28b182c2c43318d91f46496dfee8a6ae084ce`.
MolSysMT values below are the numbers returned in its historical
elementary-charge wrapper. [Table 1 in the institutional copy](https://nru.uncst.go.ug/server/api/core/bitstreams/259a5ab2-84d5-4741-9759-949926a3e99c/content#page=35)

| Group | MolSysMT ECI | Marrero-Ponce et al. ECI | Li et al. ECI |
| --- | ---: | ---: | ---: |
| ASN | 1.36 | 1.31 | 1.31 |
| GLN | 1.31 | 1.36 | 1.36 |
| LEU | 0.10 | 0.01 | 0.10 |

Li et al. (2008) tabulate ECI separately from their signed net charge
index and describe ECI using absolute atomic charge contributions. The
opposite ASN and GLN assignments cancel in a sum containing one of each,
so check each labeled group independently. The two application studies
also disagree on LEU. These are direct observations of the numbers used
in the later studies. The originating 1995 table, its charge convention
and any normalization still require inspection before changing public
results. [Li et al., Table 1, p. 489](https://www.sciengine.com/doi/pdf/fcca90b2e4f847b7a7f1cd638a0ad4ea#page=3) ·
[Original article](https://doi.org/10.1021/jm00014a022) ·
[Forgejo issue #62](https://git.uibcdf.org/MolI/molsysmt/issues/62)

## Descriptor interpretation and a third published table — 2026-12-22

Later publications describe ECI as a sum of the absolute values of side-chain
atomic charges. Li et al. distinguish this polarity proxy from their signed
net charge index. Sahoo et al. give the absolute-value formula and name
CNDO/2 for the atomic charge contributions. Adding the magnitudes discards
the signs required for net charge. For example, contributions of +0.3 and
−0.3 cancel in a signed sum and contribute 0.6 to an absolute sum. Across
groups, the public legacy calculation sums tabulated descriptor scores
and preserves its existing quantity wrapper. [Li et al., p. 489](https://www.sciengine.com/doi/pdf/fcca90b2e4f847b7a7f1cd638a0ad4ea#page=3) ·
[Sahoo et al., Equation 4](https://nopr.niscpr.res.in/bitstream/123456789/29459/2/IJCA%2053A%2810%29%201324-1331.pdf#page=4)

Table S1 in the Sahoo supplement matches 18 of the 20 ECI values returned
by the public group lookup. It reports ASN 1.31 and GLN 1.36
and agrees with Li et al. on LEU 0.10. The ASN/GLN discrepancy is therefore
visible in three later publications. Their sources may share a transcription
lineage. The supplement also differs for ASN, GLN and GLY on ISA beyond
the precision printed in the table. [Sahoo et al., supplementary Table S1](https://nopr.niscpr.res.in/handle/123456789/29459) ·
[Comparison receipt](../../devtools/data/collantes_secondary_table_62_20261222.json)

The ACS record still requires access to the full original article and OpenAlex
lists it as closed. The 1995 table and the exact unit or normalization
of its atomic contributions remain unverified. Treat the elementary-charge
wrapper as a compatibility convention. A sum of atomic-charge magnitudes
would inherit the unit of the inputs, while a score normalized by the
elementary charge would be dimensionless. The later tables alone leave
the convention unresolved. [ACS article record](https://doi.org/10.1021/jm00014a022) ·
[OpenAlex record](https://openalex.org/W1980497258)

## Provenance on 26 December 2026

[Regression cases](../../tests/physchem/test_reference_provenance.py)
separate the ECI compatibility wrapper, physical pH 7 reference and
OpenMM base charges in Recorda. The ECI receipt identifies aggregation,
selection and the disputed names present. The original values and wrapper
remain unchanged pending primary evidence in [#62](https://git.uibcdf.org/MolI/molsysmt/issues/62).
A supplied OpenMM system must expose one complete nonbonded force with
finite base charges on the requested particles. A missing or duplicate
force cannot establish a neutral total. Mechanical assignments and their
historical unit audit stay separate from this table.
