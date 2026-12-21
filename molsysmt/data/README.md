# Sample Package Data

This directory contains sample additional data you may want to include with your package.
This is a place where non-code related additional information (such as data files, molecular structures,  etc.) can 
go that you want to ship alongside your code.

Please note that it is not recommended to place large files in your git directory. If your project requires files larger
than a few megabytes in size it is recommended to host these files elsewhere. This is especially true for binary files
as the `git` structure is unable to correctly take updates to these files and will store a complete copy of every version
in your `git` history which can quickly add up. As a note most `git` hosting services like GitHub have a 1 GB per repository
cap.

## Including package data

Modify your package's `setup.py` file and the `setup()` command. Include the 
[`package_data`](http://setuptools.readthedocs.io/en/latest/setuptools.html#basic-use) keyword and point it at the 
correct files.

## Manifest

* Data1
* Data2
* ...

## 187L GROMACS demo

`molsysmt.systems["187L GROMACS"]` contains a compiled TPR, a
self-contained TOP, and two short trajectories in the same particle order.
The trajectories contain the same three sampled structures with coordinates,
periodic boxes, steps and times. The TRR uses double precision. The XTC
uses a coordinate grid of 0.001 nm.

The [generation recipe](_make/gromacs_187l.py) reconstructs the pinned
BindingMT 187L control, relaxes it with a fixed minimization budget and
runs 20 CPU integration steps. The purpose is to demonstrate file
interoperability and ordered selections. The [receipt](gromacs/187l.json)
records the settings, source and output digests and actual structures.
Use the [TPR walkthrough](../../docs/content/user/tools/form/file/file_tpr.md)
to open the trajectories with their topology.

