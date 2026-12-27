from molsysmt._private.smonitor import NotImplementedIteratorError


class StructuresIterator:
    def __init__(
        self,
        molecular_system,
        atom_indices="all",
        start=0,
        interval=1,
        stop=None,
        chunk=1,
        structure_indices=None,
        skip_digestion=False,
        **kwargs,
    ):
        pass

    def __iter__(self):
        return self

    def __next__(self):
        raise NotImplementedIteratorError(form="openmm.System")


class TopologyIterator:
    def __init__(self, molecular_system, **kwargs):
        pass

    def __iter__(self):
        return self

    def __next__(self):
        raise NotImplementedIteratorError(form="openmm.System")
