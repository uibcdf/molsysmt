(user-foundations-support-selection-syntaxes)=
# Selection Syntaxes

MolSysMT provides a native declarative selection engine and selected interoperability with third-party selection syntaxes. Support is directional: parsing a query string for atom selection and translating atom indices into external selection strings are separate capabilities.

---

## Supported Syntaxes and Shortcuts

| Syntax | Selection Input | Translation Output | Scope |
| :--- | :---: | :---: | :--- |
| **`MolSysMT`** (native) | Yes | Yes | Any supported molecular-system form. Output uses the requested element axis. |
| **`MDTraj`** | Yes | Yes | Inputs convertible to `mdtraj.Topology`. Output uses atom, residue or chain positions. |
| **`MDAnalysis`** | Yes | Yes | Inputs convertible to `MDAnalysis.Universe`. Output uses atom positions. |
| **`VMD`** | Yes | Yes | Atom-index lists and ranges, exact names and Boolean expressions. Output uses atom positions. |

Input query interpretation is selected via `syntax=...`; output translation is requested via `to_syntax=...`. A syntax supported in one direction is not implicitly supported in the other. Users can inspect the active runtime matrix via `msm.supported.syntaxes()`.

The native **`MolSysMT`** syntax supports topological attributes (including `atom_name`, `atom_type`, `group_name`, `group_id`, `chain_id`, `molecule_type`, `entity_type`), logical operators (`and`, `or`, `not`), and grouping parenthetical expressions.

IDs are labels. In equality and membership tests against an ID, a whole
number stands for its decimal spelling. The expressions `group_id == 106`,
`group_id in [106]` and `group_id in ["106"]` select the same label.
Write `group_id in ["0106", "106A"]` to match a leading zero or an insertion
code exactly. A numeric range such as `group_id < 110` compares integer
values when every present label permits it. Mixed labels trigger a warning
and string ordering. Use `group_index` for zero-based positions.

Built-in selection shortcuts (such as `"backbone"`, `"heavy atoms"`, `"solvent"`, `"hydrogens"`) are configured dynamically through `msm.configure.selection_shortcuts`.

## Reusing a resolved selection

`to_syntax` first resolves the query on the input system. The returned
expression names positions in that inventory. Use it on a receiver with the
same positions and ordering. Apply an atom correspondence map before exporting
to a receiver with reordered atoms. An expression describes a set, so reading
it back can sort the indices and discard repetitions. Keep the numerical result
when you need the original order or repetitions.

With `to_syntax="MolSysMT"`, read the expression using the same `element`.
For components and bonds, use the same resolved chemical state. With
`to_syntax="MDAnalysis"` or `to_syntax="VMD"`, groups and chains are projected
to their source atom positions. A selected group or chain without atoms raises
an error. `to_syntax="MDTraj"` uses positions on the receiving topology's
atom, residue or chain axis. For parent selections, this requires matching
parent axes as well as atom order.

The VMD subset runs without VMD installed. The standalone range query
`index 1 4 to 6` selects atom
positions 1, 4, 5 and 6 when they exist. `all` and `none` select the full and
empty atom sets. Expressions can also use exact `name` and `resname`
predicates and Boolean operations. Unsupported VMD predicates such as `within`
raise an argument error. See the [VMD keyword reference](https://www.ks.uiuc.edu/Research/vmd/current/ug/node90.html).

## Translating a rule between syntaxes

Use {func}`molsysmt.basic.select` with `syntax` and `to_syntax` and omit the
molecular system to translate the rule. The source and destination can each be
MolSysMT, MDTraj, MDAnalysis or VMD. `atom_name`/`name`, `group_name`/`resname`
and `atom_index`/`index` are supported as literal equalities or membership lists.
Use uppercase ASCII labels
containing at least one letter. For MDTraj inputs, quote labels that begin with
a digit or contain underscores. `and`, `or`, `not` and parentheses retain the
source grouping, including MDAnalysis's left-to-right Boolean precedence.

Literal positions keep their positional meaning. Predicates with wildcards,
regular expressions, ranges, geometry, chemistry-specific shortcuts and
provider-specific numbering produce an explicit error in expression translation.
See {ref}`Tutorial_Translate_Selection` for reusable examples.

## Empty connectivity selections

Selectors also have an explicit element axis. Integer atom indices do not become
group indices merely because an operation acts on whole groups. For example,
mutation resolves the atom selection first and enables its containing groups;
dictionary mutation keys separately declare group indices, IDs or names. See
{ref}`Tutorial_Mutate` for partial selections and empty/disjoint requests.

In MolSysMT syntax, a valid `bonded to` operand with no matching atoms returns
an empty selection; `not bonded to` that operand retains the left selection.
An empty match is valid even inside a larger logical expression. Missing or
ambiguous chemistry continues to raise its documented diagnostic. See
{ref}`Tutorial_Select` for connectivity selection examples.

## MDTraj parser compatibility

An empty atom, group or chain selection translates to a valid MDTraj expression
that matches zero atoms. Output expressions describe the resolved indices on the
target inventory from which those indices were obtained.

MDTraj input selection uses its installed PyParsing provider. PyParsing 3.3.3
regresses symbolic `<=` and `>=` comparisons; MolSysMT's optional `soft` extra
and maintained development/test environments exclude that exact version.
MDTraj 1.11.2 also excludes it in its public dependency metadata, but requires
Python 3.12 or later. MolSysMT therefore keeps older MDTraj available on Python
3.11 and constrains the transitive parser rather than raising MDTraj's floor.

For an existing Conda environment containing the incompatible parser, resolve
the dependency explicitly:

```bash
mamba install -c conda-forge 'pyparsing!=3.3.3'
```

With MDTraj 1.11.1, twelve symbolic/alias comparisons were verified using
PyParsing 3.2.5, 3.3.0, 3.3.1 and 3.3.2 on Linux/Python 3.14.7. Future parser
releases still require normal compatibility checks. The explicit `le` and `ge`
aliases work in the observed 3.3.3 pair, but MolSysMT does not rewrite queries,
patch the provider or silently change syntax. Provider parsing failures retain
their cause in the public `ArgumentError`.

See [MDTraj #2190](https://github.com/mdtraj/mdtraj/issues/2190),
[PyParsing #672](https://github.com/pyparsing/pyparsing/issues/672) and
[MolSysMT #484](https://github.com/uibcdf/molsysmt/issues/484).

## MDAnalysis structure scope

For an MDAnalysis query, pass `structure_indices=[i]` to use the coordinates and
cell of structure position `i`. Distances in the expression use angstroms. The
provider uses periodic geometry for supported predicates when a cell is present.
MolSysMT restores the original cursor of a supplied Universe after evaluation,
including on error. The default `structure_indices="all"` uses the active
provider structure for MDAnalysis syntax. An explicit list may contain several
positions if they all produce the same atom indices. For different per-structure
results, call once per position.

## Missing hierarchy

MDTraj requires a target residue and chain for each atom. When native groups or
chains are absent, conversion supplies external-only UNL groups and a fallback
chain, preserving source atom correspondence and available charges/bonds. Known
molecules share a placeholder within each chain; atoms with no known molecule
get separate placeholders. Existing group rows retain their target order. A
partially assigned group uses its one known chain; multiple known chains in one
group fail explicitly. No groups, chains or chemical assignments are added to
the native source.

MDTraj `resid`, `chainid`, `protein` and related predicates use the external
target metadata, including placeholders. Missing biological identity is not
inferred; UNL placeholders do not count as proteins or water. Returned atom
indices remain aligned with the source used for selection. See
{ref}`Cookbook_Group_Free_Hierarchy` for executable source-preservation examples.


## Rule Languages

A function's built-in chemical rules and the user's query language are separate
contracts. The classic hydrogen-bond donor/acceptor readers evaluate their
built-in rules in MolSysMT syntax. Their `syntax` argument governs your selection
and custom inclusion/exclusion expressions, including supported MDTraj inputs.
An unsupported or malformed query raises rather than being silently translated
or retried in another language. Input rule lists remain unchanged. See
{ref}`Tutorial_Get_donor_atoms` and {ref}`Tutorial_Get_acceptor_atoms`.
