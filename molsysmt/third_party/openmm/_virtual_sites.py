"""Translate ordered virtual site rules on the OpenMM particle axis."""

from collections import defaultdict

from molsysmt import pyunitwizard as puw


def read_sites(system):
    """Group like rules by kind and parent count in first occurrence order."""
    import openmm as mm

    groups = defaultdict(lambda: defaultdict(list))
    for i in range(system.getNumParticles()):
        if not system.isVirtualSite(i):
            continue
        site = system.getVirtualSite(i)
        n = site.getNumParticles()
        if type(site) in (mm.TwoParticleAverageSite, mm.ThreeParticleAverageSite):
            group = groups["weighted_average", n]
            group["weights"].append([site.getWeight(j) for j in range(n)])
        elif type(site) is mm.OutOfPlaneSite:
            group = groups["out_of_plane", n]
            group["weights"].append([site.getWeight12(), site.getWeight13()])
            group["cross_weight"].append(site.getWeightCross())
        elif type(site) is mm.LocalCoordinatesSite:
            group = groups["local_coordinates", n]
            group["origin_weights"].append(site.getOriginWeights())
            group["x_weights"].append(site.getXWeights())
            group["y_weights"].append(site.getYWeights())
            group["local_position"].append(
                list(site.getLocalPosition().value_in_unit(mm.unit.nanometer))
            )
        else:
            raise ValueError(f"Cannot transfer {type(site).__name__} virtual sites.")
        group["site_indices"].append(i)
        group["parent_indices"].append([site.getParticle(j) for j in range(n)])

    tables = []
    for (kind, _), columns in groups.items():
        if kind == "out_of_plane":
            columns["cross_weight"] = puw.quantity(columns["cross_weight"], "1/nm")
        elif kind == "local_coordinates":
            columns["local_position"] = puw.quantity(columns["local_position"], "nm")
        tables.append(dict(kind=kind, **columns))
    return tables


def install_sites(system, groups):
    """Use validated particle indices and canonical OpenMM MD units."""
    import openmm as mm

    averages = {2: mm.TwoParticleAverageSite, 3: mm.ThreeParticleAverageSite}
    for group in groups:
        kind = group["kind"]
        for row, index in enumerate(group["site_indices"]):
            parents = group["parent_indices"][row].tolist()
            if kind == "weighted_average":
                site = averages[len(parents)](*parents, *group["weights"][row])
            elif kind == "out_of_plane":
                site = mm.OutOfPlaneSite(
                    *parents, *group["weights"][row], group["cross_weight"][row]
                )
            elif kind == "local_coordinates":
                site = mm.LocalCoordinatesSite(
                    parents,
                    group["origin_weights"][row].tolist(),
                    group["x_weights"][row].tolist(),
                    group["y_weights"][row].tolist(),
                    group["local_position"][row].tolist(),
                )
            else:
                raise ValueError(f"Cannot transfer {kind} virtual sites.")
            system.setVirtualSite(int(index), site)
