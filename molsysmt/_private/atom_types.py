"""Sharing explicit chemical atom types between queries and native readers."""

import numpy as np

# Genuine chemical elements only. Dummy particles and force-field labels have
# distinct semantics, even when other MolSysMT tables assign them a mass.
ATOMIC_NUMBER_TO_SYMBOL = (
    None,
    *(
        "H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni "
        "Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I "
        "Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir "
        "Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md "
        "No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og".split()
    ),
)
CHEMICAL_ATOM_TYPES = frozenset(ATOMIC_NUMBER_TO_SYMBOL[1:])


def normalize_atom_type(atom_type, isotope=None):
    """Return one canonical element and nullable mass number without guessing."""

    if not isinstance(atom_type, str):
        raise ValueError("An atom_type must be a chemical element symbol string.")
    if isotope is not None:
        if (
            not isinstance(isotope, (int, np.integer))
            or isinstance(isotope, (bool, np.bool_))
            or not 1 <= int(isotope) <= 65535
        ):
            raise ValueError(
                "An isotope must be a positive integer mass number up to 65535."
            )
        isotope = int(isotope)
    if atom_type in {"D", "T"}:
        implied = 2 if atom_type == "D" else 3
        if isotope is not None and isotope != implied:
            raise ValueError(
                f"Atom type {atom_type!r} conflicts with isotope {isotope}."
            )
        return "H", implied
    if atom_type not in CHEMICAL_ATOM_TYPES:
        raise ValueError(f"Unsupported chemical atom_type {atom_type!r}.")
    return atom_type, isotope


# Match the lowercase GAFF vocabulary supported by MDTraj's MOL2 reader.
# A lowercase ca denotes carbon in a GAFF inventory. Ca remains calcium.
_GAFF_ELEMENTS = {
    token: symbol
    for symbol, tokens in {
        "Br": "br",
        "Cl": "cl",
        "F": "f",
        "I": "i",
        "C": "c c1 c2 c3 ca cc cd ce cf cg ch cp cq cu cv cx cy cz",
        "N": "n n1 n2 n3 n4 na nb nc nd ne nf nh no",
        "H": "h1 h2 h3 h4 h5 ha hc hn ho hp hs hw hx",
        "O": "o oh os ow",
        "P": "p2 p3 p4 p5 pb px py",
        "S": "s s2 s4 s6 sh ss sx sy",
    }.items()
    for token in tokens.split()
}


def _element_label(atom_type):
    """Project dotted Tripos types to an explicit element without using atom names."""
    if not isinstance(atom_type, str):
        return atom_type
    prefix, separator, suffix = atom_type.partition(".")
    if separator and suffix and prefix in CHEMICAL_ATOM_TYPES:
        return prefix
    return atom_type


def element_labels(atom_types):
    """Resolve selected element symbols, Tripos types or a complete lowercase GAFF inventory."""
    labels = list(atom_types)
    if all(label in _GAFF_ELEMENTS for label in labels):
        return [_GAFF_ELEMENTS[label] for label in labels]
    return [_element_label(label) for label in labels]
