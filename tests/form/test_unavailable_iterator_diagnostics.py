"""Exercise every reviewed unavailable iterator branch without loading molecular data."""

import importlib
import inspect

import pytest

from molsysmt._private.smonitor import NotImplementedIteratorError

# Reviewed refusal branches, not a discovery glob that could silently lose cases.
ROUTES = [
    (
        "molsysmt.form.MDAnalysis_topology_PDBParser.iterators",
        "TopologyIterator",
        "__next__",
        "MDAnalysis.topology.PDBParser",
    ),
    ("molsysmt.form.XYZ.iterators", "TopologyIterator", "__next__", "XYZ"),
    (
        "molsysmt.form.biopython_Seq.iterators",
        "TopologyIterator",
        "__init__",
        "biopython.Seq",
    ),
    (
        "molsysmt.form.biopython_Seq.iterators",
        "TopologyIterator",
        "__next__",
        "biopython.Seq",
    ),
    (
        "molsysmt.form.biopython_SeqRecord.iterators",
        "TopologyIterator",
        "__init__",
        "biopython.SeqRecord",
    ),
    (
        "molsysmt.form.biopython_SeqRecord.iterators",
        "TopologyIterator",
        "__next__",
        "biopython.SeqRecord",
    ),
    (
        "molsysmt.form.file_fasta.iterators",
        "StructuresIterator",
        "__next__",
        "file:fasta",
    ),
    (
        "molsysmt.form.file_fasta.iterators",
        "TopologyIterator",
        "__next__",
        "file:fasta",
    ),
    ("molsysmt.form.file_gro.iterators", "StructuresIterator", "__next__", "file:gro"),
    ("molsysmt.form.file_gro.iterators", "TopologyIterator", "__next__", "file:gro"),
    (
        "molsysmt.form.file_h5msm.iterators",
        "TopologyIterator",
        "__next__",
        "file:h5msm",
    ),
    (
        "molsysmt.form.file_inpcrd.iterators",
        "StructuresIterator",
        "__next__",
        "file:inpcrd",
    ),
    (
        "molsysmt.form.file_mdcrd.iterators",
        "StructuresIterator",
        "__next__",
        "file:mdcrd",
    ),
    (
        "molsysmt.form.file_mol2.iterators",
        "StructuresIterator",
        "__next__",
        "file:mol2",
    ),
    ("molsysmt.form.file_mol2.iterators", "TopologyIterator", "__next__", "file:mol2"),
    ("molsysmt.form.file_pdb.iterators", "StructuresIterator", "__next__", "file:pdb"),
    ("molsysmt.form.file_pdb.iterators", "TopologyIterator", "__next__", "file:pdb"),
    ("molsysmt.form.file_pir.iterators", "StructuresIterator", "__next__", "file:pir"),
    ("molsysmt.form.file_pir.iterators", "TopologyIterator", "__next__", "file:pir"),
    (
        "molsysmt.form.file_prmtop.iterators",
        "StructuresIterator",
        "__next__",
        "file:prmtop",
    ),
    (
        "molsysmt.form.file_prmtop.iterators",
        "TopologyIterator",
        "__next__",
        "file:prmtop",
    ),
    ("molsysmt.form.file_psf.iterators", "TopologyIterator", "__init__", "file:psf"),
    ("molsysmt.form.file_psf.iterators", "TopologyIterator", "__next__", "file:psf"),
    ("molsysmt.form.file_smi.iterators", "StructuresIterator", "__next__", "file:smi"),
    ("molsysmt.form.file_smi.iterators", "TopologyIterator", "__next__", "file:smi"),
    (
        "molsysmt.form.iterators",
        "StructuresIterator",
        "__next__",
        "unregistered iterator template",
    ),
    (
        "molsysmt.form.iterators",
        "TopologyIterator",
        "__next__",
        "unregistered iterator template",
    ),
    (
        "molsysmt.form.mdtraj_AmberRestartFile.iterators",
        "StructuresIterator",
        "__next__",
        "mdtraj.AmberRestartFile",
    ),
    (
        "molsysmt.form.mdtraj_GroTrajectoryFile.iterators",
        "StructuresIterator",
        "__next__",
        "mdtraj.GroTrajectoryFile",
    ),
    (
        "molsysmt.form.mdtraj_PDBTrajectoryFile.iterators",
        "StructuresIterator",
        "__next__",
        "mdtraj.PDBTrajectoryFile",
    ),
    (
        "molsysmt.form.mdtraj_Topology.iterators",
        "StructuresIterator",
        "__next__",
        "mdtraj.Topology",
    ),
    (
        "molsysmt.form.molsysmt_GROFileHandler.iterators",
        "StructuresIterator",
        "__next__",
        "molsysmt.GROFileHandler",
    ),
    (
        "molsysmt.form.molsysmt_GROFileHandler.iterators",
        "TopologyIterator",
        "__next__",
        "molsysmt.GROFileHandler",
    ),
    (
        "molsysmt.form.molsysmt_H5MSMFileHandler.iterators",
        "TopologyIterator",
        "__next__",
        "molsysmt.H5MSMFileHandler",
    ),
    (
        "molsysmt.form.molsysmt_PDBFileHandler.iterators",
        "StructuresIterator",
        "__next__",
        "molsysmt.PDBFileHandler",
    ),
    (
        "molsysmt.form.molsysmt_PDBFileHandler.iterators",
        "TopologyIterator",
        "__next__",
        "molsysmt.PDBFileHandler",
    ),
    (
        "molsysmt.form.openff_Molecule.iterators",
        "StructuresIterator",
        "__next__",
        "openff.Molecule",
    ),
    (
        "molsysmt.form.openff_Molecule.iterators",
        "TopologyIterator",
        "__next__",
        "openff.Molecule",
    ),
    (
        "molsysmt.form.openff_Topology.iterators",
        "StructuresIterator",
        "__next__",
        "openff.Topology",
    ),
    (
        "molsysmt.form.openff_Topology.iterators",
        "TopologyIterator",
        "__next__",
        "openff.Topology",
    ),
    (
        "molsysmt.form.openmm_AmberInpcrdFile.iterators",
        "StructuresIterator",
        "__next__",
        "openmm.AmberInpcrdFile",
    ),
    (
        "molsysmt.form.openmm_AmberPrmtopFile.iterators",
        "TopologyIterator",
        "__next__",
        "openmm.AmberPrmtopFile",
    ),
    (
        "molsysmt.form.openmm_CharmmPsfFile.iterators",
        "StructuresIterator",
        "__init__",
        "openmm.CharmmPsfFile",
    ),
    (
        "molsysmt.form.openmm_CharmmPsfFile.iterators",
        "StructuresIterator",
        "__next__",
        "openmm.CharmmPsfFile",
    ),
    (
        "molsysmt.form.openmm_CharmmPsfFile.iterators",
        "TopologyIterator",
        "__init__",
        "openmm.CharmmPsfFile",
    ),
    (
        "molsysmt.form.openmm_CharmmPsfFile.iterators",
        "TopologyIterator",
        "__next__",
        "openmm.CharmmPsfFile",
    ),
    (
        "molsysmt.form.openmm_Context.iterators",
        "TopologyIterator",
        "__next__",
        "openmm.Context",
    ),
    (
        "molsysmt.form.openmm_GromacsGroFile.iterators",
        "StructuresIterator",
        "__next__",
        "openmm.GromacsGroFile",
    ),
    (
        "molsysmt.form.openmm_GromacsGroFile.iterators",
        "TopologyIterator",
        "__next__",
        "openmm.GromacsGroFile",
    ),
    (
        "molsysmt.form.openmm_Modeller.iterators",
        "StructuresIterator",
        "__next__",
        "openmm.Modeller",
    ),
    (
        "molsysmt.form.openmm_Modeller.iterators",
        "TopologyIterator",
        "__next__",
        "openmm.Modeller",
    ),
    (
        "molsysmt.form.openmm_State.iterators",
        "TopologyIterator",
        "__next__",
        "openmm.State",
    ),
    (
        "molsysmt.form.openmm_System.iterators",
        "StructuresIterator",
        "__next__",
        "openmm.System",
    ),
    (
        "molsysmt.form.openmm_System.iterators",
        "TopologyIterator",
        "__next__",
        "openmm.System",
    ),
    (
        "molsysmt.form.parmed_Structure.iterators",
        "StructuresIterator",
        "__next__",
        "parmed.Structure",
    ),
    (
        "molsysmt.form.parmed_Structure.iterators",
        "TopologyIterator",
        "__next__",
        "parmed.Structure",
    ),
    (
        "molsysmt.form.pytraj_Topology.iterators",
        "StructuresIterator",
        "__next__",
        "pytraj.Topology",
    ),
    (
        "molsysmt.form.pytraj_Topology.iterators",
        "TopologyIterator",
        "__next__",
        "pytraj.Topology",
    ),
    (
        "molsysmt.form.pytraj_Trajectory.iterators",
        "StructuresIterator",
        "__next__",
        "pytraj.Trajectory",
    ),
    (
        "molsysmt.form.pytraj_Trajectory.iterators",
        "TopologyIterator",
        "__next__",
        "pytraj.Trajectory",
    ),
    (
        "molsysmt.form.string_alphafold_id.iterators",
        "StructuresIterator",
        "__next__",
        "string:alphafold_id",
    ),
    (
        "molsysmt.form.string_alphafold_id.iterators",
        "TopologyIterator",
        "__next__",
        "string:alphafold_id",
    ),
    (
        "molsysmt.form.string_amino_acids_1.iterators",
        "TopologyIterator",
        "__next__",
        "string:amino_acids_1",
    ),
    (
        "molsysmt.form.string_amino_acids_3.iterators",
        "TopologyIterator",
        "__next__",
        "string:amino_acids_3",
    ),
    (
        "molsysmt.form.string_pdb_id.iterators",
        "StructuresIterator",
        "__next__",
        "string:pdb_id",
    ),
    (
        "molsysmt.form.string_pdb_id.iterators",
        "TopologyIterator",
        "__next__",
        "string:pdb_id",
    ),
    (
        "molsysmt.form.string_smiles.iterators",
        "StructuresIterator",
        "__next__",
        "string:smiles",
    ),
    (
        "molsysmt.form.string_smiles.iterators",
        "TopologyIterator",
        "__next__",
        "string:smiles",
    ),
    (
        "molsysmt.form.string_uniprot_id.iterators",
        "TopologyIterator",
        "__next__",
        "string:uniprot_id",
    ),
]


@pytest.mark.parametrize("module_name,class_name,method_name,form", ROUTES)
def test_unavailable_iterator_reports_the_form(
    module_name, class_name, method_name, form
):
    module = importlib.import_module(module_name)
    iterator_type = getattr(module, class_name)
    # Isolate the already reviewed unconditional refusal. No engine, file or
    # scientific computation is involved; normalization is not being tested.
    method = inspect.unwrap(getattr(iterator_type, method_name))
    instance = object.__new__(iterator_type)
    with pytest.raises(NotImplementedIteratorError) as caught:
        if method_name == "__init__":
            method(instance, molecular_system=object())
        else:
            method(instance)
    assert form in str(caught.value)
