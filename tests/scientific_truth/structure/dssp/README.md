# Independent DSSP reference

The three text files contain raw GROMACS DSSP output generated on
26 December 2026 using double precision, commit
`05a553da8ab70cec2657bb669adbc3927ba42d64`. The unpatched HDF5 build in
MolI/gromacs-integration had executable SHA-256
`d6d64a53c5359d2f89e255b292d3a1c3eeed8d3cebd57256abd3d9ef7e6f8428`.
Use an empty working directory and the original files under
`molsysmt/data/pdb` in the MolSysMT checkout. The test verifies both the
projected inputs and expected assignments by SHA-256 after LF normalization.

```bash
grep -v '^CRYST1' "$pdb/1l2y.pdb" > 1l2y.pdb
awk '/^ATOM  / && substr($0,22,1)=="B" {print} END {print "END"}' "$pdb/1tcd.pdb" > 1tcd.pdb
awk '/^ATOM  / && substr($0,22,1)=="A" {print} END {print "END"}' "$pdb/181l.pdb" > 181l.pdb
for code in 1l2y 1tcd 181l
do
    "$gmx" dssp -s "$code.pdb" -f "$code.pdb" -o "$code.dat" \
        -sel 'group Protein' -hmode dssp -hbond energy -nopolypro -normpbc
    cmp "$code.dat" "$reference/$code.txt"
done
```

Each column corresponds to a protein group in source order. Each row
represents one structure. The NMR source has a dummy unit cell. Removing
that record and isolating protein chains from the two crystals excludes
periodic images, solvent and interchain contacts from this test. The
command uses DSSP hydrogen placement and energy-based hydrogen bonds.
An earlier attempt using `-nopbc` with the original 1L2Y file exited with
signal 11 on this development build. No data from that attempt are used.

GROMACS marks coil with a tilde and MDTraj with a space. Simplification
maps H/G/I to H, E/B to E, and T/S/coil to C. None of these controls
establishes a convention for missing backbone atoms, nonprotein groups,
chain breaks or polyproline helices. No production dependency is added.
