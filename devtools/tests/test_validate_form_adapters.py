from types import SimpleNamespace

from devtools.scripts import validate_form_adapters as validator


def _module(
    *, getters=(), topological_pipe=None, structural_pipe=None, converters=None
):
    module = SimpleNamespace(
        piped_topological_attribute=topological_pipe,
        piped_structural_attribute=structural_pipe,
        _convert_to=converters or {},
        attributes={"atom_name": True},
    )
    for getter_name in getters:
        setattr(module, getter_name, lambda item: item)
    return module


TOPOLOGICAL_ATTRIBUTE = {
    "get_from": ["atom"],
    "topological": True,
    "structural": False,
}

DUAL_SCOPE_ATTRIBUTE = {
    "get_from": ["atom"],
    "topological": True,
    "structural": True,
}


def test_adapter_discovery_only_ignores_retired_bytecode(tmp_path):
    for name in ("retired", "live", "incomplete", "unexpected"):
        cache = tmp_path / name / "__pycache__"
        cache.mkdir(parents=True)
        (cache / "__init__.cpython-314.pyc").touch()
    (tmp_path / "live" / "__init__.py").touch()
    (tmp_path / "incomplete" / "attributes.py").touch()
    (tmp_path / "unexpected" / "__pycache__" / "source.py").touch()
    (tmp_path / "empty").mkdir()
    (tmp_path / "__pycache__").mkdir()
    assert validator._adapter_directories(tmp_path) == [
        "empty",
        "incomplete",
        "live",
        "unexpected",
    ]


def test_attribute_delivery_accepts_a_catalog_compatible_direct_getter():
    modules = {
        "source": _module(getters=("get_atom_name_from_atom",)),
    }

    assert validator._attribute_is_deliverable(
        "source",
        "atom_name",
        modules,
        {"atom_name": TOPOLOGICAL_ATTRIBUTE},
    )


def test_attribute_delivery_follows_a_lazy_converter_pipe():
    modules = {
        "source": _module(
            topological_pipe="target",
            converters={"target": "to_target"},
        ),
        "target": _module(getters=("get_atom_name_from_atom",)),
    }

    assert validator._attribute_is_deliverable(
        "source",
        "atom_name",
        modules,
        {"atom_name": TOPOLOGICAL_ATTRIBUTE},
    )


def test_dual_scope_attribute_uses_the_topological_pipe_like_get():
    source = _module(
        topological_pipe="target",
        converters={"target": "to_target"},
    )
    target = _module(getters=("get_atom_index_from_atom",))
    source.attributes = {"atom_index": True}
    target.attributes = {"atom_index": True}
    modules = {"source": source, "target": target}

    assert validator._attribute_is_deliverable(
        "source",
        "atom_index",
        modules,
        {"atom_index": DUAL_SCOPE_ATTRIBUTE},
    )


def test_attribute_delivery_rejects_a_pipe_without_a_converter():
    modules = {
        "source": _module(topological_pipe="target"),
        "target": _module(getters=("get_atom_name_from_atom",)),
    }

    assert not validator._attribute_is_deliverable(
        "source",
        "atom_name",
        modules,
        {"atom_name": TOPOLOGICAL_ATTRIBUTE},
    )


def test_attribute_delivery_accepts_a_registered_derivation():
    module = _module()
    module.attributes.update({"box": True, "box_lengths": True})
    module.get_box_from_system = lambda item: item
    modules = {"source": module}
    catalog = {
        "box_lengths": {
            "get_from": ["system"],
            "topological": False,
            "structural": True,
        }
    }

    assert validator._attribute_is_deliverable(
        "source",
        "box_lengths",
        modules,
        catalog,
    )


def test_delivery_baseline_comparison_is_a_monotonic_ratchet(monkeypatch):
    monkeypatch.setattr(
        validator,
        "_load_attribute_delivery_baseline",
        lambda: {"source": {"old_debt", "resolved_debt"}},
    )

    new, resolved = validator._compare_delivery_with_baseline(
        {"source": ["old_debt", "new_debt"]}
    )

    assert new == {"source": ["new_debt"]}
    assert resolved == {"source": ["resolved_debt"]}


def test_tier_1_delivery_debt_is_never_accepted():
    violations = {
        "contractual": ["atom_name"],
        "best_effort": ["group_name"],
    }
    tiers = {"contractual": 1, "best_effort": 2}

    assert validator._tier_1_delivery_violations(violations, tiers) == {
        "contractual": ["atom_name"]
    }


def test_registered_forms_have_no_unreachable_attribute_declarations():
    """Inspecting actual registrations, without accepting debt through a baseline."""
    from molsysmt.form import _dict_modules

    modules = {name: _dict_modules[name] for name in _dict_modules}
    assert validator._audit_attribute_delivery(modules) == {}


def test_missing_element_metadata_cannot_certify_an_attribute():
    source = _module(getters=("get_atom_name_from_atom",))
    catalog = {"atom_name": dict(TOPOLOGICAL_ATTRIBUTE, get_from=[])}
    assert not validator._attribute_is_deliverable(
        "source", "atom_name", {"source": source}, catalog
    )


def test_route_inventory_preserves_element_and_stops_cycles():
    from devtools.scripts.audit_form_attributes import describe, summarize

    source = _module(
        getters=("get_atom_name_from_atom", "get_atom_type_from_atom"),
        topological_pipe="target",
        converters={"target": "to_target"},
    )
    target = _module(
        getters=("get_atom_name_from_group",),
        topological_pipe="source",
        converters={"source": "to_source"},
    )
    source.attributes.update({"box": True, "box_lengths": True})
    source.get_box_from_system = lambda item: item
    structural = dict(
        TOPOLOGICAL_ATTRIBUTE, topological=False, structural=True, get_from=["system"]
    )
    catalog = {
        "atom_name": dict(TOPOLOGICAL_ATTRIBUTE, get_from=["atom", "group", "chain"]),
        "atom_type": TOPOLOGICAL_ATTRIBUTE,
        "box": structural,
        "box_lengths": structural,
    }
    detail = describe("source", {"source": source, "target": target}, catalog)
    assert detail["declared"]["atom_name"] == {
        "atom": ("source", "getter"),
        "group": ("source", "target", "getter"),
        "chain": None,
    }
    assert detail["unadvertised_getters"] == {"atom_type": ["atom"]}
    assert summarize(detail) == dict(
        form="source",
        declared=3,
        direct=2,
        derived=1,
        pipe_only=0,
        unreachable=0,
        partial_levels=1,
        unadvertised_getters=1,
    )


def test_access_inventory_distinguishes_delegation_and_refusal():
    from devtools.scripts.audit_form_attributes import describe_access
    from molsysmt.attribute import attributes
    from molsysmt.form import _dict_modules

    def inspect_form(form):
        return describe_access(form, _dict_modules, attributes)

    document = inspect_form("file:molsys_yaml")
    assert "molsysmt.MolSys" in document["conversion_targets"]
    assert document["get"]["declared"] and document["get"]["unreachable"] == 0
    assert not document["set"]["methods"]
    assert document["iterator"] == {
        "owner": "molsysmt.MolSys",
        "inventory": "candidate",
        "structures": "candidate",
    }
    typed = inspect_form("molsysmt.MolSysDict")
    assert typed["set"]["owner"] == "molsysmt.MolSys"
    assert (
        typed["set"]["methods"]["set_formal_charge_to_atom"]["implementation"]
        == "candidate"
    )
    assert not typed["set"]["methods"]["set_partial_charge_to_atom"]["declared"]
    assert inspect_form("file:topology_yaml")["iterator"]["structures"] == "missing"
    for name in ("file:h5msm", "molsysmt.H5MSMFileHandler"):
        assert inspect_form(name)["iterator"] == {
            "owner": name,
            "inventory": "candidate",
            "structures": "candidate",
        }
    assert inspect_form("openmm.State")["iterator"]["inventory"] == "refusal"
    for name in (
        "molsysmt.ChemicalStates",
        "molsysmt.ChemicalStatesDict",
        "string:uniprot_id",
    ):
        assert inspect_form(name)["iterator"] == {
            "owner": name,
            "inventory": "candidate",
            "structures": "missing",
        }
    assert (
        inspect_form("openmm.State")["set"]["methods"]["set_coordinates_to_atom"][
            "implementation"
        ]
        == "refusal"
    )


def test_access_inventory_flags_empty_methods_and_refusing_iterators():
    from devtools.scripts.audit_form_attributes import _implementation, _iterator_route

    class NoCursor:
        def __init__(self, item):
            self.item = item

        def __next__(self):
            raise NotImplementedError

    def placeholder(item, value):
        """Without a write this setter cannot be counted as an implementation."""
        pass

    assert _implementation(placeholder) == "empty"
    assert _iterator_route(NoCursor) == "refusal"


def test_published_setters_have_no_empty_bodies():
    """An advertised hook must at least act or issue a diagnostic."""
    from devtools.scripts.audit_form_attributes import describe_access
    from molsysmt import configure
    from molsysmt.attribute import attributes
    from molsysmt.form import _dict_modules

    with configure.context(show_all_capabilities=True):
        empty = [
            (form, name)
            for form in _dict_modules
            for name, details in describe_access(form, _dict_modules, attributes)[
                "set"
            ]["methods"].items()
            if details["implementation"] == "empty"
        ]
    assert empty == []
