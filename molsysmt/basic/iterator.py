from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.query_readers import (
    reader_scope,
    trajectory_readers,
    with_query_readers,
)
from molsysmt._private.smonitor import NotWithThisFormError
from molsysmt.form._inventory_iterator import _INVENTORY_DIGEST


class Iterator:
    """
    Iterating over topological or structural attributes of a molecular system.

    This class provides a unified interface to iterate over selected attributes of a molecular
    system — either topological (e.g., `atom_name`, `group_index`) or structural (e.g., `coordinates`,
    `box`, `time`). Iteration proceeds over elements (atoms, groups, molecules, etc.) or over
    structures depending on the requested attributes. When no attributes are requested, each
    iteration yields a molecular system with updated structural data (trajectory-like behavior).

    Parameters
    ----------
    (see __init__)

    Attributes
    ----------
    molecular_system : molecular system
        Molecular system from which attribute values are extracted.
    element : {'atom', 'group', 'bond', 'component', 'molecule', 'chain', 'entity', 'system'}
        Hierarchical level over which iteration is performed.
    indices : int, list, tuple or numpy.ndarray
        Element indices used for iteration (as resolved from `selection`).
    structure_indices : int, list, tuple or numpy.ndarray
        Structure indices used when iterating over structural attributes.
    start, stop, step, chunk : int
        Control parameters defining the iteration window and stride.
    iterator_index : int
        Current iteration position.
    arguments : list of str
        Attribute names returned on each iteration.

    Notes
    -----
    - Supported molecular-system forms are summarized in :ref:`Introduction_Forms`.
    - MolSys inventory queries use the reference chemical state for component
      fields. Request component labels on atoms, groups, molecules, entities,
      chains or components. The inventory cursor keeps the selected values
      as they were at opening.
    - Request fields on a MolSysBuilder to read its current domains without
      finalizing the system. An iterator returning whole molecular systems
      builds a MolSys once before taking structure blocks.
    - An iterator over a PDB or AlphaFold DB identifier retrieves one entry
      and materializes its aligned models as a native MolSys. Inventory and
      structure chunks use this snapshot for the lifetime of the iterator.
      For UniProt, FASTA and PIR, select a group, molecule, chain or entity
      axis and request inventory fields explicitly. An accession supplies
      one sequence record per cursor. Atom, bond, component and structure
      requests are rejected before retrieving a UniProt record.
    - Biopython Seq and SeqRecord group iterators snapshot the selected
      positions and available letters. Original case, order and repetitions
      survive. A known length permits index traversal even if the letters
      are undefined. A record without a sequence has no group axis.
    - PRMTOP files and OpenMM AmberPrmtopFile objects supply one native
      inventory snapshot per cursor. A declared molecule partition applies
      before selection. Supply a matching trajectory for coordinates.
    - On MDTraj PDB and GRO readers, atom and group queries snapshot
      the selected inventory. PDB also supplies chain and bond rows.
      The GRO cursor keeps its position. Use a separate iterator for
      coordinate blocks.
    - For an MDTraj HDF5 path or handle with a matching embedded topology,
      inventory iteration snapshots selected rows before yielding blocks.
      A path closes its internal reader before the first block. A borrowed
      handle keeps its position. Use a separate iterator for coordinates.
    - On H5MSM input, inventory iteration keeps the selected fields in
      memory and applies the traversal window to the selected rows. The
      iterator leaves a borrowed legacy handler open. Use a separate
      iterator to stream coordinates in structure chunks.
    - FASTA and PIR inventory iteration retains source labels and record
      positions. The cursor reads the file once at construction and slices
      the selected values in memory. Empty records have no group rows but
      remain on each record axis. Coordinate iteration is unavailable.
    - NetworkX atom and bond rows follow node and edge order respectively.
      Request ``bonded_atom_pairs`` on the bond axis for one pair per row.
    - MDAnalysis inventory rows include the retained bonds and components
      when the source supplies a graph. An AtomGroup uses its local atom
      positions, including repeated occurrences. Coordinate and velocity
      chunks keep that order. Structure indices count positions in the
      selected sequence and structure IDs are the integer reader frames.
      The Universe reader returns to its previous frame after each chunk.
      Whole MolSys chunks use the distinct retained atoms in parent order.
    - RDKit inventory follows atom positions. Select conformers by
      position even when conformer IDs repeat. Request coordinates for
      repeated atom positions. Each ``output_form="rdkit.Mol"`` block owns an
      independent graph and preserves conformer IDs.
    - On a legacy H5MSM 0.3 or 0.4 path or handler, use
      ``occupancy=True`` to read stored primary occupancy in the same
      batches as coordinates. An absent series returns None.
    - Explicit structural fields on an OpenMM Context, Modeller or Simulation come
      from a snapshot taken when the iterator opens. Repeating structure
      zero selects that same instant. Opening a new iterator observes
      subsequent edits. Use a separate iterator for Simulation or Modeller
      inventory rows. PDBFixer also supports component rows. A bare
      OpenMM Topology supports inventory rows. Read its single periodic
      cell with ``msm.get``.
    - ParmEd Structure and GromacsTopologyFile provide inventory rows,
      including retained bonds and components. Select ``bonded_atom_pairs``
      on the bond axis. For geometry, each block keeps the requested
      positions and repetitions. A shared cell and the per-atom B factors
      are broadcast over the selected structures. Use ``box=True`` for
      a cell without coordinates.
    - Both MDTraj forms support inventory rows, including component membership
      and bond pairs on the bond axis. Trajectories also support ordered
      structural blocks. Coordinate queries retain repeated atom positions.
      For ``output_form="mdtraj.Trajectory"`` each block is converted
      independently with unique atoms in source order. Positions come
      from ``structure_index``. MDTraj has no separate structure IDs.
    - For XYZ quantities and MolSysMT XYZ or XYZNPY files, request
      ``coordinates=True`` to retain atom order and repeated positions.
      Each chunk has shape (n_structures, n_atoms, 3). With native
      output the conversion order applies. ASCII readers index line
      offsets and XYZNPY readers map the numeric array. Keep the input
      unchanged for the lifetime of the cursor.
    - A GRO file or native GRO handler supplies a resident snapshot of
      the first entry. Repeating structure zero repeats that entry.
      Inventory and coordinate rows selected by index require no bonds.
    - An AMBER INPCRD path or OpenMM AmberInpcrdFile supplies one structure.
      Repeat position zero to repeat that record. Positions and available
      velocities use the selected atoms. A path is opened once per cursor.
    - An OpenMM GromacsGroFile can hold multiple structures. Coordinate
      blocks retain each requested structure position and its matching
      box. On this reader and on an OpenMM CharmmCrdFile, request
      ``element="group", atom_index=True`` for source atom positions
      per group. Group membership is an inventory query even on a
      system with coordinates.
    - A local PDB file, gzip PDB file or native PDB handler supplies
      one in-memory snapshot of all aligned models per cursor. Chunking
      limits the returned rows. Index-based inventory and coordinate
      queries need no bond inference. Caller-owned handlers stay open.
    - A parsed Bio.PDB structure or a CHARMM coordinate card alone
      supplies inventory and coordinates. A cursor over bond or
      component rows needs an additional source of connectivity.
    - Native YAML files and their dictionaries are decoded into a private
      in-memory snapshot when the cursor opens. Later source edits apply to
      the next cursor. The complete YAML document resides in memory even
      when a chunk contains a single structure.
      Dictionary results are separate objects for each chunk.
    - When only shared index/count fields are requested from forms without a
      structure axis, iteration follows the existing inventory route.
    - ChemicalStates and ChemicalStatesDict supply resident atom, bond and
      component rows from the reference state. MolSys also exposes bond rows.
      Use ``element='bond', bonded_atom_pairs=True`` for one pair per bond,
      or ``element='atom', bonded_atoms=True`` for one neighbor list per atom.
      Use :func:`molsysmt.basic.get` for a union or an explicit state.
    - Selection strings must follow one of the syntaxes described in
      :ref:`Introduction_Selection`.
    - This class implements the Python iterator protocol:
      `__iter__()` returns `self`, and `__next__()` returns the next item or raises `StopIteration`.
    - If no attributes are requested, the iterator returns a molecular system per iteration
      with updated structural attributes.
    - Native MolSys and Structures outputs are independent selected chunks, assembled
      through conversion with aligned state associations, observations and analysis maps.
      Keeping an earlier chunk does not make it change on the next iteration. Native
      conversion reads only the selected structure scope; retaining every chunk can
      still materialize the full trajectory. Remaining output forms use their existing
      reusable-container behavior. Request coordinates/time explicitly for a
      geometry-only loop that avoids converting stable domains per chunk.

    See Also
    --------
    :func:`molsysmt.basic.select` :
        Select elements from a molecular system.
    :func:`molsysmt.basic.get` :
        Retrieve values of attributes from a molecular system.

    Examples
    --------
    >>> import molsysmt as msm
    >>> from molsysmt import systems
    >>> molsys = systems['chicken villin HP35']['1vii.bcif.gz']
    >>> it1 = msm.Iterator(molsys, element='group', selection='molecule_type=="peptide"',
    ...                    start=10, stop=20, step=2, group_index=True, group_name=True)
    >>> for group_index, group_name in it1:
    ...     pass # replace with desired operations
    >>> molsys = systems['pentalanine']['traj_pentalanine.h5']
    >>> it2 = msm.Iterator(molsys, selection='group_index==3 and atom_name=="CA"',
    ...                    structure_indices=[100, 110, 120],
    ...                    time=True, coordinates=True)
    >>> for time, coordinates in it2:
    ...     pass # replace with desired operations

    .. admonition:: Tutorial with more examples

       See the following tutorial for a practical demonstration of how to use this class,
       along with additional examples:
       :ref:`Tutorial_Iterator`.

    .. versionadded:: 1.0.0
    """

    @signal(tags=["api", "iterator"])
    @with_query_readers
    @arg_digest(**_INVENTORY_DIGEST)
    def __init__(
        self,
        molecular_system,
        element="atom",
        selection="all",
        structure_indices=None,
        start=0,
        stop=None,
        step=1,
        chunk=1,
        syntax="MolSysMT",
        output_type="values",
        output_form="molsysmt.MolSys",
        skip_digestion=False,
        **kwargs,
    ):
        """
        Initializing an iterator over attributes of a molecular system.

        Parameters
        ----------
        molecular_system : molecular system
            Input system in any of the :ref:`supported forms <Introduction_Forms>`.
        element : {'atom', 'group', 'bond', 'component', 'molecule', 'chain', 'entity', 'system'}, default 'atom'
            Hierarchical level guiding selection and topological iteration.
        selection : int, index, tuple, list, numpy.ndarray or str, default 'all'
            Elements to iterate over. Indices or a selection string (see :ref:`Introduction_Selection`).
        structure_indices : int, list, tuple, numpy.ndarray or 'all', optional
            Structure indices (0-based) used if **all** requested attributes are structural.
        start, stop, step, chunk : int, default (0, None, 1, 1)
            Iteration control parameters:
            - `start`: starting position
            - `stop`: final exclusive position (``None`` means until the end)
            - `step`: stride between positions
            - `chunk`: number of positions advanced per yielded item
        syntax : str, default 'MolSysMT'
            Selection syntax used when `selection` is a string. See :ref:`Introduction_Selection`.
        output_type : {'values', 'dictionary'}, default 'values'
            Format of the returned item when attributes are requested:
            - `'values'`: list of attribute values in order (or a single value if only one attribute)
            - `'dictionary'`: mapping `{attribute_names: keys}`
        output_form : str, default 'molsysmt.MolSys'
            Form of the yielded molecular system when no attributes are requested.
        **kwargs : {str: bool}
            Attributes to extract (e.g., `time=True`, `coordinates=True`). Keys must be valid
            attribute names; only those with `True` are included.

        Raises
        ------
        NotSupportedFormError
            If the input system has an unsupported form.
        ArgumentError
            If any input argument is invalid or inconsistent, including an
            out-of-range structure index.
        """

        from molsysmt._private.variables import is_all
        from molsysmt.attribute import is_structural_attribute
        from molsysmt.form import _dict_modules
        from molsysmt.form._declarative import iteration_source

        from . import convert, get_form, select, where_is_attribute

        self.molecular_system = molecular_system
        molecular_system = self._source = iteration_source(
            molecular_system,
            element=element,
            attributes=tuple(name for name, enabled in kwargs.items() if enabled),
            selection=selection,
            structure_indices=structure_indices,
        )
        self.element = element
        self.indices = select(
            molecular_system, element=element, selection=selection, syntax=syntax
        )
        from ._index_validation import validate_structure_indices

        self.structure_indices = validate_structure_indices(
            molecular_system, structure_indices, "molsysmt.Iterator"
        )
        if self.structure_indices is not None and not is_all(self.structure_indices):
            from molsysmt._private.sequence_conversion import SEQUENCES

            form = get_form(molecular_system)
            if isinstance(form, str) and (
                form in SEQUENCES
                or form in {"molsysmt.ChemicalStates", "molsysmt.ChemicalStatesDict"}
            ):
                raise NotWithThisFormError(
                    form=form,
                    requested_attribute="structure_indices",
                    caller="molsysmt.Iterator",
                )
        self.start = start
        self.stop = stop
        self.step = step
        self.chunk = chunk
        self.iterator_index = 0

        self.arguments = []

        self._iterators = []
        self._output_dictionary = {}
        self._output_type = output_type
        self._output_form = output_form
        self._output_molecular_system = None
        self._converted_indices = None

        for ii, key in enumerate(kwargs.keys()):
            if kwargs[key]:
                self.arguments.append(key)

        explicitly_requested = len(self.arguments) > 0

        if not explicitly_requested:
            self.arguments = ["structure_id", "time", "coordinates", "box"]
            # Fixed-length trajectories need a fresh conversion for the last,
            # possibly shorter block. Native chunks also carry selected domains.
            if self._output_form not in {
                "molsysmt.MolSys",
                "molsysmt.Structures",
                "mdtraj.Trajectory",
                "rdkit.Mol",
            }:
                self._output_molecular_system = convert(
                    self._source,
                    selection=selection,
                    structure_indices=[0],
                    to_form=self._output_form,
                )

        aux_items_forms = {}
        aux_items_arguments = {}
        unavailable_arguments = []

        for argument in self.arguments:
            item, form = where_is_attribute(self._source, argument)
            if item is None:
                # No item of the molecular system carries this attribute.
                unavailable_arguments.append(argument)
            elif id(item) in aux_items_arguments:
                aux_items_arguments[id(item)].append(argument)
            else:
                aux_items_forms[id(item)] = (item, form)
                aux_items_arguments[id(item)] = [argument]

        if unavailable_arguments:
            if explicitly_requested:
                # The user named these attributes, so silently dropping them would return
                # fewer values than requested, or none at all.
                raise NotWithThisFormError(
                    caller="molsysmt.Iterator",
                    form=get_form(self.molecular_system),
                    requested_attribute=unavailable_arguments[0],
                    message=(
                        "The molecular system has no item providing "
                        f"{unavailable_arguments}. Request only attributes the system "
                        "carries, or add an item that provides them."
                    ),
                )
            # The four structural series are defaults rather than a user request: iterate
            # over the ones the system actually has.
            for argument in unavailable_arguments:
                self.arguments.remove(argument)

        if len(self.arguments) == 0:
            raise NotWithThisFormError(
                caller="molsysmt.Iterator",
                form=get_form(self.molecular_system),
                requested_attribute="coordinates",
                message=(
                    "The molecular system carries none of the structural attributes "
                    "'structure_id', 'time', 'coordinates' or 'box', so there is "
                    "nothing to iterate over."
                ),
            )

        self._output_dictionary = {ii: None for ii in self.arguments}

        if not explicitly_requested and self._output_molecular_system is None:
            from molsysmt._private.indices import indices_iterator

            from . import get

            axis_stop = self.stop
            if axis_stop is None and (
                self.structure_indices is None or is_all(self.structure_indices)
            ):
                axis_stop = get(self._source, n_structures=True)
            self._trajectory_readers = trajectory_readers()
            self._converted_indices = indices_iterator(
                indices=self.structure_indices,
                start=self.start,
                stop=axis_stop,
                step=self.step,
                chunk=self.chunk,
            )
            return

        if self._output_molecular_system is not None:
            # The placeholder conversion may have produced structural series the system
            # cannot iterate over -- a converted coordinate-only form still gets a generated
            # 'structure_id'. Left in place they would keep the structure axis pinned to the
            # placeholder's single structure while the iterated series carry a whole chunk.
            absent = [
                name
                for name in ("structure_id", "time", "coordinates", "box")
                if name not in self.arguments
            ]
            if absent:
                # Imported under another name: `set` is also a builtin used below.
                from . import set as set_attributes

                set_attributes(
                    self._output_molecular_system, **{name: None for name in absent}
                )

        runs_in_structures = False
        if all([is_structural_attribute(ii) for ii in self.arguments]):
            runs_in_structures = True

        # On a parent axis, atom positions and counts describe membership
        # even when the same form also supplies a coordinate trajectory.
        if runs_in_structures:
            parent_rows = self.element in {
                "group",
                "component",
                "molecule",
                "chain",
                "entity",
            } and all(name in {"atom_index", "n_atoms"} for name in self.arguments)
            if parent_rows or not any(
                _dict_modules[form].attributes.get("n_structures", False)
                for _, form in aux_items_forms.values()
            ):
                runs_in_structures = False

        # No structure-axis check belongs here: `where_is_attribute` resolves a structural
        # attribute only to items spanning the structure axis of the system, so every
        # iterator built below covers the same axis and advancing them in lockstep is
        # correct by construction.

        for key, (item, form) in aux_items_forms.items():
            tmp_arguments = {ii: True for ii in aux_items_arguments[key]}
            if self.arguments == ["atom_index"] and self.element == "atom":
                from molsysmt._private.indices import indices_iterator

                positions = indices_iterator(
                    indices=self.indices,
                    start=start,
                    stop=stop,
                    step=step,
                    chunk=max(1, chunk),
                )
                self._iterators.append(
                    ({"atom_index": list(block)} for block in positions)
                )
                continue
            name = "StructuresIterator" if runs_in_structures else "TopologyIterator"
            factory = getattr(_dict_modules[form], name, None)
            if factory is None:
                from molsysmt._private.smonitor import NotImplementedIteratorError

                raise NotImplementedIteratorError(form=form, caller="molsysmt.Iterator")

            if runs_in_structures:
                tmp_iterator = factory(
                    item,
                    atom_indices=self.indices,
                    start=self.start,
                    stop=self.stop,
                    step=self.step,
                    chunk=self.chunk,
                    structure_indices=self.structure_indices,
                    output_type="dictionary",
                    **tmp_arguments,
                )
            else:
                tmp_iterator = factory(
                    item,
                    element=self.element,
                    indices=self.indices,
                    start=self.start,
                    stop=self.stop,
                    step=self.step,
                    chunk=self.chunk,
                    output_type="dictionary",
                    **tmp_arguments,
                )

            self._iterators.append(tmp_iterator)

        del (aux_items_forms, aux_items_arguments)

    def __iter__(self):
        """
        Returning the iterator object.

        This method returns `self` to enable usage in `for` loops and other iteration
        contexts.

        Returns
        -------
        molsysmt.basic.Iterator
            The iterator instance itself.
        """

        return self

    def __next__(self):
        """
        Producing the next item in the iteration.

        If attributes were requested in `**kwargs`, this method returns either a tuple of
        values (`output_type='values'`) or a dictionary of `{attribute_name: value}`
        (`output_type='dictionary'`). If no attributes were requested, it returns a
        molecular system in `output_form` whose structural data (`structure_id`, `time`,
        `coordinates`, `box`) are updated to the current iteration.

        Returns
        -------
        Any
            Tuple, single value, dictionary, or a molecular system depending on the
            initialization parameters (see above).

        Raises
        ------
        StopIteration
            When no further items are available.
        """

        if self._converted_indices is not None:
            from . import convert
            from . import set as set_attributes

            structure_indices = next(self._converted_indices)
            # Selected conversion already coordinates geometry, state associations,
            # other observables and named-analysis remapping on the same axes.
            with reader_scope(self._trajectory_readers):
                output = convert(
                    self._source,
                    selection=self.indices,
                    structure_indices=structure_indices,
                    to_form=self._output_form,
                )
            if self._output_form in {"mdtraj.Trajectory", "rdkit.Mol"}:
                return output
            absent = {
                name: None
                for name in ("structure_id", "time", "coordinates", "box")
                if name not in self.arguments
            }
            if absent:
                set_attributes(output, **absent)
            return output

        for iterator in self._iterators:
            self._output_dictionary.update(iterator.__next__())

        if self._output_molecular_system is None:
            if self._output_type == "values":
                output = list(self._output_dictionary.values())
                if len(output) == 1:
                    output = output[0]
            elif self._output_type == "dictionary":
                output = self._output_dictionary.copy()
            return output
        else:
            from . import set

            set(self._output_molecular_system, **self._output_dictionary)
            return self._output_molecular_system
