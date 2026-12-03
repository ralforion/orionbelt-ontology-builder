# SPDX-FileCopyrightText: RALFORION d.o.o.
#
# SPDX-License-Identifier: BUSL-1.1

"""Tests for SKOS vocabulary operations."""

import pytest
from rdflib.namespace import RDF, SKOS

from ontology_manager import OntologyManager


@pytest.fixture
def om():
    return OntologyManager(base_uri="http://test.org/ont#")


class TestConceptScheme:
    def test_add_scheme(self, om):
        om.add_concept_scheme("Animals", label="Animal Taxonomy")
        schemes = om.get_concept_schemes()
        assert len(schemes) == 1
        assert schemes[0]["name"] == "Animals"
        assert schemes[0]["label"] == "Animal Taxonomy"

    def test_delete_scheme(self, om):
        om.add_concept_scheme("ToDelete")
        om.add_concept("C1", scheme="ToDelete", pref_label="C1")
        om.delete_concept_scheme("ToDelete")
        assert om.get_concept_schemes() == []

    def test_concept_count(self, skos_om):
        schemes = skos_om.get_concept_schemes()
        assert schemes[0]["concept_count"] == 3


class TestConcept:
    def test_add_concept_basic(self, om):
        om.add_concept("Thing", pref_label="A Thing")
        concepts = om.get_concepts()
        assert len(concepts) == 1
        assert concepts[0]["name"] == "Thing"
        assert concepts[0]["prefLabel"] == "A Thing"

    def test_add_concept_with_scheme_and_broader(self, skos_om):
        concepts = skos_om.get_concepts()
        dog = next(c for c in concepts if c["name"] == "Dog")
        assert "Animal" in dog["broader"]
        assert "MyScheme" in dog["schemes"]

    def test_inverse_narrower_auto_added(self, skos_om):
        concepts = skos_om.get_concepts()
        animal = next(c for c in concepts if c["name"] == "Animal")
        assert "Dog" in animal["narrower"]
        assert "Cat" in animal["narrower"]

    def test_concept_with_language(self, om):
        om.add_concept("Hund", pref_label="Hund", lang="de")
        concepts = om.get_concepts()
        assert concepts[0]["prefLabel"] == "Hund"

    def test_filter_by_scheme(self, skos_om):
        skos_om.add_concept_scheme("OtherScheme")
        skos_om.add_concept("Fish", scheme="OtherScheme", pref_label="Fish")
        my_concepts = skos_om.get_concepts(scheme="MyScheme")
        names = [c["name"] for c in my_concepts]
        assert "Fish" not in names
        assert "Dog" in names

    def test_delete_concept(self, skos_om):
        skos_om.delete_concept("Dog")
        concepts = skos_om.get_concepts()
        names = [c["name"] for c in concepts]
        assert "Dog" not in names
        # Animal should no longer list Dog as narrower
        animal = next(c for c in concepts if c["name"] == "Animal")
        assert "Dog" not in animal["narrower"]


class TestConceptRelation:
    def test_add_related(self, skos_om):
        skos_om.add_concept_relation("Dog", "related", "Cat")
        concepts = skos_om.get_concepts()
        dog = next(c for c in concepts if c["name"] == "Dog")
        cat = next(c for c in concepts if c["name"] == "Cat")
        assert "Cat" in dog["related"]
        assert "Dog" in cat["related"]  # symmetric

    def test_add_broader(self, om):
        om.add_concept("A")
        om.add_concept("B")
        om.add_concept_relation("B", "broader", "A")
        concepts = om.get_concepts()
        b = next(c for c in concepts if c["name"] == "B")
        a = next(c for c in concepts if c["name"] == "A")
        assert "A" in b["broader"]
        assert "B" in a["narrower"]  # inverse

    def test_unknown_relation_raises(self, om):
        om.add_concept("X")
        om.add_concept("Y")
        with pytest.raises(ValueError, match="Unknown SKOS relation"):
            om.add_concept_relation("X", "invalidRel", "Y")


class TestConceptHierarchy:
    def test_hierarchy_structure(self, skos_om):
        h = skos_om.get_concept_hierarchy()
        assert "Dog" in h["Animal"]
        assert "Cat" in h["Animal"]
        assert h["Dog"] == []

    def test_hierarchy_filtered_by_scheme(self, skos_om):
        skos_om.add_concept_scheme("Other")
        skos_om.add_concept("Fish", scheme="Other", pref_label="Fish")
        h = skos_om.get_concept_hierarchy(scheme="MyScheme")
        assert "Fish" not in h


class TestValidateSKOS:
    def test_missing_prefLabel(self, om):
        om.add_concept("NoLabel")
        issues = om.validate_skos()
        assert any(i["type"] == "missing_prefLabel" for i in issues)

    def test_no_scheme(self, om):
        om.add_concept_scheme("S")
        om.add_concept("Orphan", pref_label="Orphan")
        issues = om.validate_skos()
        assert any(i["type"] == "no_scheme" for i in issues)

    def test_duplicate_prefLabel_in_scheme(self, om):
        om.add_concept_scheme("S")
        om.add_concept("A", scheme="S", pref_label="Same")
        om.add_concept("B", scheme="S", pref_label="Same")
        issues = om.validate_skos()
        assert any(i["type"] == "duplicate_prefLabel" for i in issues)

    def test_broader_cycle(self, om):
        om.add_concept("X", pref_label="X")
        om.add_concept("Y", pref_label="Y", broader="X")
        # Write the closing edge straight into the graph rather than through
        # ``add_concept_relation``, which now refuses it. A cycle can still
        # reach the validator by import, which is what this covers.
        om.graph.add((om._uri("X"), SKOS.broader, om._uri("Y")))
        issues = om.validate_skos()
        assert any(i["type"] == "broader_cycle" for i in issues)

    def test_broader_cycle_refused_at_write_time(self, om):
        om.add_concept("X", pref_label="X")
        om.add_concept("Y", pref_label="Y", broader="X")
        with pytest.raises(ValueError, match="cycle"):
            om.add_concept_relation("X", "broader", "Y")

    def test_duplicate_pref_label_found_in_any_language(self, om):
        """Duplicates are compared per language tag.

        Flattening a multi-language concept to one value picks one language, so
        a clash in any other language went unreported.
        """
        om.add_concept_scheme("S")
        om.add_concept("A", scheme="S")
        om.add_concept("B", scheme="S")
        om.set_concept_label("A", "prefLabel", "Hund", lang="de")
        om.set_concept_label("A", "prefLabel", "Dog", lang="en")
        om.set_concept_label("B", "prefLabel", "Dog", lang="en")
        dupes = [i for i in om.validate_skos() if i["type"] == "duplicate_prefLabel"]
        assert len(dupes) == 1
        assert "@en" in dupes[0]["message"]

    def test_same_label_in_different_languages_is_not_a_duplicate(self, om):
        om.add_concept_scheme("S")
        om.add_concept("A", scheme="S")
        om.add_concept("B", scheme="S")
        om.set_concept_label("A", "prefLabel", "Dog", lang="en")
        om.set_concept_label("B", "prefLabel", "Dog", lang="de")
        assert not [i for i in om.validate_skos() if i["type"] == "duplicate_prefLabel"]

    def test_cycle_through_a_second_parent_is_found(self, om):
        """The detector used to follow ``broader[0]`` only.

        Survivable while a concept could have one parent; poly-hierarchy makes
        it reachable, and B being listed first hid the A -> C -> A loop.
        """
        for name in ("A", "B", "C"):
            om.add_concept(name)
        om.add_concept_relation("A", "broader", "B")
        om.add_concept_relation("A", "broader", "C")
        om.graph.add((om._uri("C"), SKOS.broader, om._uri("A")))
        cycles = [i for i in om.validate_skos() if i["type"] == "broader_cycle"]
        assert len(cycles) == 1
        assert "A -> C -> A" in cycles[0]["message"]

    def test_a_cycle_is_reported_once_not_once_per_member(self, om):
        for name in ("A", "B", "C"):
            om.add_concept(name)
        om.add_concept_relation("A", "broader", "B")
        om.add_concept_relation("B", "broader", "C")
        om.graph.add((om._uri("C"), SKOS.broader, om._uri("A")))
        assert len([i for i in om.validate_skos() if i["type"] == "broader_cycle"]) == 1

    def test_poly_hierarchy_without_a_cycle_is_clean(self, om):
        for name in ("Animal", "Pet", "Dog"):
            om.add_concept(name)
        om.add_concept_relation("Dog", "broader", "Animal")
        om.add_concept_relation("Dog", "broader", "Pet")
        assert not [i for i in om.validate_skos() if i["type"] == "broader_cycle"]

    def test_a_deep_chain_does_not_exhaust_the_stack(self, om):
        """Iterative, not recursive: an imported vocabulary can be deep.

        Written straight into the graph rather than through ``add_concept``,
        which checks the name against every existing entity and would make
        seeding this quadratic. Depth is past the default recursion limit,
        which is the whole point of the test.
        """
        depth = 1500
        for i in range(depth):
            om.graph.add((om._uri(f"c{i}"), RDF.type, SKOS.Concept))
            if i:
                om.graph.add((om._uri(f"c{i}"), SKOS.broader, om._uri(f"c{i - 1}")))
        assert not [i for i in om.validate_skos() if i["type"] == "broader_cycle"]

    def test_valid_skos_no_errors(self, skos_om):
        """The fixture is well-formed SKOS, so nothing is an error.

        It is not fully *documented* SKOS: its labels carry no language tag and
        its concepts have no definitions, which the convention and editorial
        tiers rightly mention. Turning those off is what "is this valid?" means.
        """
        issues = skos_om.validate_skos(check_editorial=False, check_conventions=False)
        assert issues == []

    def test_a_fully_documented_vocabulary_is_silent_at_every_tier(self):
        """The stronger guarantee: a vocabulary with nothing to say about it.

        Worth having as well as the error-only check above, because most of the
        new checks are advisory and a false positive in one of them would
        otherwise only show up as noise on a real vocabulary.
        """
        om = OntologyManager(base_uri="http://test.org/ont#")
        om.add_concept_scheme("Scheme", label="Scheme")
        om.add_concept("Animal", scheme="Scheme")
        om.set_concept_label("Animal", "prefLabel", "Animal", lang="en")
        om.set_concept_note("Animal", "definition", "A living organism", lang="en")
        om.set_top_concept("Animal", "Scheme")
        for name, label, text in (
            ("Dog", "Dog", "A domesticated canine"),
            ("Cat", "Cat", "A domesticated feline"),
        ):
            om.add_concept(name, scheme="Scheme", broader="Animal")
            om.set_concept_label(name, "prefLabel", label, lang="en")
            om.set_concept_note(name, "definition", text, lang="en")

        assert om.validate_skos() == []
