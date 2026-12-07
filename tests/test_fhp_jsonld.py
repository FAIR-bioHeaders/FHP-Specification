# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""The draft FHP JSON-LD context, vocabulary additions and round trip (issue #4).

FHP is a draft: runtime reader/writer support is coordinated with
FAIR-bioHeaders-Tools#58, and the context and terms are published through
FAIR-bioHeaders-Specification#107. The canonical JSON-LD here is loss-preserving
and distinct from the one-way schema.org export; it carries no export terms.

The reference writer and canonical reader are ``scripts/make_jsonld.py``. The
PyLD tests are skipped with a message when PyLD is not installed; nothing is
fetched from the network.
"""

import copy
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import make_jsonld  # noqa: E402

try:
    from pyld import jsonld as pyld
except ImportError:  # pragma: no cover - depends on the environment
    pyld = None

SDO = "http://schema.org/"
FHR = "https://w3id.org/fair-bioheaders/terms#"
XSD = "http://www.w3.org/2001/XMLSchema#"
DCT = "http://purl.org/dc/terms/"
FHP_CONTEXT = ROOT / "jsonld" / "fhp.context.jsonld"
FHP_TERMS = ROOT / "jsonld" / "fhp.terms.ttl"
FHP_TERMS_JSONLD = ROOT / "jsonld" / "fhp.terms.jsonld"
# The FHP contract line this tree serves, read from the pin rather than
# restated: provenance.json fhpContract (shared release, w3id, schemaVersion).
CONTRACT = json.loads((ROOT / "provenance.json").read_text(encoding="utf-8"))["fhpContract"]
# Scope name -> the fhp.json path whose object properties are the scope's keys.
NESTED = {
    "taxon": ("taxon",),
    "metadataAuthor": ("metadataAuthor", "[]"),
    "accessionID": ("accessionID",),
    "derivedFrom": ("derivedFrom", "[]"),
    "source": ("source", "[]"),
    "predictionSoftware": ("predictionSoftware", "[]"),
    "sequenceStats": ("sequenceStats",),
    "completeness": ("completeness",),
}
COUNTS = {"record": 25, "taxon": 2, "metadataAuthor": 3, "accessionID": 2, "derivedFrom": 5,
          "source": 7, "predictionSoftware": 4, "sequenceStats": 3, "completeness": 8}
# The FHP objects whose writer @type the tests expect (data-model section 5).
TYPES = {
    "record": {"Dataset"}, "taxon": {"Taxon"},
    "metadataAuthor": {"Person", "Organization", "Agent"}, "accessionID": {"PropertyValue"},
    "derivedFrom": {"DerivedFrom"}, "source": {"Source"},
    "predictionSoftware": {"SoftwareApplication"}, "sequenceStats": {"SequenceStats"},
    "completeness": {"Completeness"},
}
# The export terms are FHR-only: the FHP canonical context must not carry them.
EXPORT_TERMS = {"keywords", "url", "conformsTo"}
# The pinned released FHP 1.0 contract and shared vocabulary (see PROVENANCE.json).
RELEASE = ROOT / "tests" / "fixtures" / "fhp" / "v0.4.0"
RELEASE_SCHEMA = RELEASE / "fhp.json"
RELEASE_TERMS = RELEASE / "terms.ttl"
RELEASE_COMMIT = "84c2f90ab0e97c81d8afbf33eafe80ebade7a009"
RELEASE_TERMS_SHA256 = "0c641879818a1ce02ed10348b344cb11c37fd86c8a120a9f9bfe8e618d32042c"
# fhr: terms the pinned released vocabulary publishes. FHP reuses them and must
# never redefine them; nameType is new in v0.4 and absent from the local v0.3 FHR
# vocabulary, so it is listed here explicitly (a change is a visible review).
PUBLISHED_SHARED = {"Agent", "accessionID", "checksum", "commandLineOption", "metadataAuthor",
                    "nameType", "relatedLink", "schemaVersion", "seqcol_id", "voucherSpecimen"}
# The terms jsonld/fhp.terms.* defines: inherited core/family terms the published
# vocabulary does not include, plus FHP-owned additions.
FHP_ADDED = {
    "Completeness", "DerivedFrom", "SequenceStats", "Source",
    "assemblyAccession", "buscoVersion", "completeDuplicated", "completeness",
    "completeSingle", "derivedFrom", "fragmented", "geneCount", "geneticCode",
    "headerType", "isoformPolicy", "lineageDataset", "missing", "mode",
    "predictionProtocol", "predictionSoftware", "relationship", "release",
    "sequenceCount", "sequenceStats", "setIdentifier", "source", "sourceType",
    "total", "totalResidues",
}
# The FHP term IRIs that schema.org already covers; the rest are fhr: terms.
SDO_TERMS = {"schema": "schemaVersion", "proteome": "name", "taxon": "about",
             "version": "version", "dateCreated": "dateCreated", "scholarlyArticle": "citation",
             "documentation": "description", "identifier": "identifier", "funding": "funding",
             "reuseConditions": "license"}


def resolve(node, document):
    while isinstance(node, dict) and "$ref" in node:
        target = document
        for part in node["$ref"][2:].split("/"):
            target = target[part]
        node = {**target, **{k: v for k, v in node.items() if k != "$ref"}}
    return node


def object_properties(node, document):
    node = resolve(node, document)
    if "properties" in node:
        return list(node["properties"])
    if "items" in node:
        return object_properties(node["items"], document)
    for option in node.get("anyOf", []):
        names = object_properties(option, document)
        if names:
            return names
    return []


def expand(value, scope):
    if isinstance(value, dict):
        value = value["@id"]
    if value.startswith("@") or "://" in value:
        return value
    prefix, _, local = value.partition(":")
    return scope[prefix] + local


def equal(left, right):
    """Key order ignored; array order and JSON types kept (data-model section 8)."""
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(equal(left[k], right[k]) for k in left)
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(map(equal, left, right))
    return type(left) is type(right) and left == right


def examples():
    found = {}
    for stem in make_jsonld.FHP_EXAMPLES:
        json_path = ROOT / "examples" / "fhp" / f"{stem}.fhp.json"
        yaml_path = ROOT / "examples" / "fhp" / f"{stem}.fhp.yaml"
        found[stem] = (json.loads(json_path.read_text(encoding="utf-8")) if json_path.exists()
                       else yaml.safe_load(yaml_path.read_text(encoding="utf-8")))
    return found


def parent_accession_record():
    """A record whose derivedFrom items include a parent accessionID object.

    The first parent has an accession and the second omits it, so the tests cover
    both the nested PropertyValue class and an absent optional child.
    """
    record = copy.deepcopy(examples()["rich-mixed"])
    record["derivedFrom"] = [
        {
            "headerType": "FHP",
            "checksum": "DDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDD=",
            "relationship": "filteredFrom",
            "accessionID": {
                "name": "UP000005640",
                "url": "https://www.uniprot.org/proteomes/UP000005640",
            },
        },
        {
            "headerType": "FHR",
            "checksum": "DDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDD=",
            "relationship": "translatedFrom",
        },
    ]
    return record


def fhr_iris(node):
    """Every fhr: IRI used in a context document (CURIEs or full IRIs)."""
    found = set()
    if isinstance(node, dict):
        for key, value in node.items():
            found |= fhr_iris(value)
    elif isinstance(node, list):
        for value in node:
            found |= fhr_iris(value)
    elif isinstance(node, str):
        if node.startswith("fhr:"):
            found.add(FHR + node[4:])
        elif node.startswith(FHR) and node != FHR:
            found.add(node)
    return found


class ContextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads((ROOT / "fhp.json").read_text())
        cls.document = json.loads(FHP_CONTEXT.read_text(encoding="utf-8"))
        cls.root = cls.document["@context"]
        cls.scopes = {"record": cls.root}
        for name in NESTED:
            cls.scopes[name] = cls.root[name]["@context"][1]
        cls.keys = {"record": list(cls.schema["properties"])}
        for name, path in NESTED.items():
            cls.keys[name] = object_properties(cls.schema["properties"][path[0]], cls.schema)

    def test_generated_files_are_current(self):
        result = subprocess.run([sys.executable, str(ROOT / "scripts/make_jsonld.py"),
                                 "--check", "--fhp"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_fhp_examples_check_excludes_frozen_fhr_outputs(self):
        with mock.patch.object(make_jsonld, "check", return_value=0) as checked:
            self.assertEqual(make_jsonld.main(["--fhp", "--examples", "--check"]), 0)
        outputs = checked.call_args.args[0]
        self.assertTrue(outputs)
        self.assertTrue(all(path.is_relative_to(ROOT / "examples" / "fhp")
                            for path in outputs))

    def test_header_prefixes_and_no_export_terms(self):
        self.assertEqual(list(self.document), ["@context"])
        self.assertEqual(self.root["@version"], 1.1)
        self.assertIs(self.root["@protected"], True)
        self.assertEqual(self.root["sdo"], SDO)
        self.assertEqual(self.root["fhr"], FHR)
        self.assertEqual(self.root["xsd"], XSD)
        self.assertEqual(self.root["dct"], DCT)
        # The FHR export-context terms are root-level only; nested objects use
        # sdo:url legitimately (accessionID.url, source.url).
        self.assertFalse(EXPORT_TERMS & set(self.root))
        for name, scope in self.scopes.items():
            with self.subTest(scope=name):
                self.assertNotIn("@vocab", scope)
                self.assertNotIn("@base", scope)
                if name != "record":
                    self.assertNotIn("schema", scope)
        self.assertIsInstance(self.root["schema"], dict)  # A term, never a prefix.

    def test_every_fhp_key_is_a_term_in_its_scope(self):
        for name, count in COUNTS.items():
            with self.subTest(scope=name):
                self.assertEqual(len(self.keys[name]), count)
                for key in self.keys[name]:
                    self.assertIn(key, self.scopes[name])

    def test_terms_follow_fhp_json_order(self):
        for name, scope in self.scopes.items():
            with self.subTest(scope=name):
                terms = [key for key in scope if key in self.keys[name]]
                self.assertEqual(terms, self.keys[name])

    def test_only_documented_extra_terms(self):
        allowed = {"@version", "@protected", "sdo", "fhr", "xsd", "dct"}
        for name, scope in self.scopes.items():
            with self.subTest(scope=name):
                extra = set(scope) - set(self.keys[name]) - allowed
                expected = set(TYPES[name])
                if name == "record":
                    expected = expected | {"subjectOf"} | set().union(*TYPES.values())
                self.assertEqual(extra, expected)
                for term in TYPES[name]:
                    self.assertIsInstance(scope[term], str)

    def test_nested_scopes_reset_and_protect(self):
        for name in NESTED:
            with self.subTest(scope=name):
                value = self.root[name]["@context"]
                self.assertIsInstance(value, list)
                self.assertEqual(len(value), 2)
                self.assertIsNone(value[0])
                self.assertIs(value[1]["@protected"], True)
                self.assertEqual(value[1]["sdo"], SDO)
                self.assertEqual(value[1]["fhr"], FHR)
        author = self.root["metadataAuthor"]["@context"][1]
        self.assertEqual(author["nameType"], {"@id": "fhr:nameType"})
        self.assertEqual(expand(author["nameType"], author), FHR + "nameType")
        self.assertEqual(author["uri"], "@id")
        self.assertEqual(self.root["metadataAuthor"]["@container"], "@list")

    def test_injective_per_scope(self):
        for name, scope in self.scopes.items():
            with self.subTest(scope=name):
                seen = {}
                for key, value in scope.items():
                    if key.startswith("@") or key in {"sdo", "fhr", "xsd", "dct"}:
                        continue
                    iri = expand(value, {**self.root, **scope})
                    self.assertNotIn(iri, seen, f"{key} and {seen.get(iri)} share {iri}")
                    seen[iri] = key

    def test_shared_terms_keep_their_fhr_iri(self):
        """FHP reuses the shared vocabulary: the same slot name maps to the same IRI."""
        fhr_context = json.loads(
            (ROOT / "jsonld" / "fhr.context.jsonld").read_text(encoding="utf-8"))["@context"]
        for key in ("schemaVersion", "metadataAuthor", "accessionID", "relatedLink", "checksum",
                    "voucherSpecimen"):
            with self.subTest(key=key):
                self.assertEqual(expand(self.root[key], self.root),
                                 expand(fhr_context[key], fhr_context))
        # nameType is new in the released v0.4 vocabulary: the local v0.3 FHR
        # context does not have it, so check it against the pinned release IRI.
        author = self.root["metadataAuthor"]["@context"][1]
        self.assertEqual(expand(author["nameType"], author), FHR + "nameType")
        self.assertEqual(expand(self.scopes["taxon"]["uri"], self.scopes["taxon"]), "@id")
        self.assertEqual(expand(self.scopes["accessionID"]["name"], self.scopes["accessionID"]),
                         SDO + "name")

    def test_fhp_specific_terms_use_the_family_namespace(self):
        for key in ("proteome", "sourceType", "source", "derivedFrom", "geneticCode",
                    "isoformPolicy", "predictionSoftware", "predictionProtocol",
                    "sequenceStats", "completeness"):
            with self.subTest(key=key):
                iri = expand(self.root[key], self.root)
                if key == "proteome":
                    self.assertEqual(iri, SDO + "name")
                else:
                    self.assertEqual(iri, FHR + key)
        node_types = {"source": ("Source", FHR), "derivedFrom": ("DerivedFrom", FHR),
                      "predictionSoftware": ("SoftwareApplication", SDO),
                      "sequenceStats": ("SequenceStats", FHR),
                      "completeness": ("Completeness", FHR)}
        for name, (key, namespace) in node_types.items():
            with self.subTest(scope=name):
                self.assertEqual(expand(self.scopes[name][key], self.scopes[name]),
                                 namespace + key)

    def test_serialisation(self):
        text = FHP_CONTEXT.read_text(encoding="utf-8")
        self.assertEqual(text, json.dumps(self.document, indent=2) + "\n")


class VocabularyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from rdflib import Graph, Namespace
        cls.Graph = Graph
        cls.FHR = Namespace(FHR)
        cls.fhr_graph = Graph().parse(ROOT / "jsonld" / "terms.ttl", format="turtle")
        cls.fhp_graph = Graph().parse(FHP_TERMS, format="turtle")
        cls.document = json.loads(FHP_CONTEXT.read_text(encoding="utf-8"))
        cls.text = FHP_TERMS.read_text(encoding="utf-8")

    def defined(self, graph, kind):
        from rdflib.namespace import RDF, RDFS
        return {str(s)[len(FHR):] for s in graph.subjects(RDF.type, kind)
                if str(s).startswith(FHR)}

    def test_additions_are_exactly_the_fhp_terms(self):
        from rdflib.namespace import RDF, RDFS
        classes = self.defined(self.fhp_graph, RDFS.Class)
        properties = self.defined(self.fhp_graph, RDF.Property)
        self.assertEqual(classes | properties, FHP_ADDED)

    def test_additions_do_not_redefine_shared_terms(self):
        from rdflib.namespace import RDF, RDFS
        fhp = self.defined(self.fhp_graph, RDFS.Class) | self.defined(self.fhp_graph, RDF.Property)
        # Neither the local (v0.3) FHR vocabulary nor the pinned released
        # vocabulary is redefined here.
        local = self.defined(self.fhr_graph, RDFS.Class) | self.defined(self.fhr_graph, RDF.Property)
        self.assertEqual(local & fhp, set())
        self.assertEqual(PUBLISHED_SHARED & fhp, set())

    def test_every_fhr_iri_in_the_context_is_defined(self):
        used = fhr_iris(self.document)
        self.assertTrue(used)
        defined = {FHR + name for name in PUBLISHED_SHARED | FHP_ADDED}
        self.assertEqual(used - defined, set())

    def test_every_defined_term_is_used(self):
        used = {iri[len(FHR):] for iri in fhr_iris(self.document)}
        self.assertEqual(FHP_ADDED - used, set())

    def test_every_term_has_label_comment_and_definition(self):
        from rdflib import Literal, URIRef
        from rdflib.namespace import RDFS
        ontology = URIRef("https://w3id.org/fair-bioheaders/terms")
        for name in FHP_ADDED:
            term = self.FHR[name]
            with self.subTest(term=name):
                self.assertEqual(list(self.fhp_graph.objects(term, RDFS.label)),
                                 [Literal(name, lang="en")])
                comments = list(self.fhp_graph.objects(term, RDFS.comment))
                self.assertEqual(len(comments), 1)
                self.assertTrue(str(comments[0]).strip())
                self.assertEqual(list(self.fhp_graph.objects(term, RDFS.isDefinedBy)), [ontology])

    def test_jsonld_vocabulary_has_the_same_triples(self):
        from rdflib.compare import isomorphic
        other = self.Graph().parse(FHP_TERMS_JSONLD, format="json-ld")
        self.assertTrue(isomorphic(self.fhp_graph, other))

    def test_provenance_header(self):
        head = self.text.split("@prefix")[0]
        self.assertIn("Generated by scripts/make_jsonld.py", head)
        self.assertIn("do not edit", head)
        self.assertIn("FAIR-bioHeaders-Tools#58", head)
        self.assertIn("FAIR-bioHeaders-Specification#107", head)
        self.assertIn("Reused published vocabulary", head)
        self.assertIn("Inherited core terms", head)
        self.assertIn("Inherited family terms", head)
        self.assertIn("FHP-owned additions", head)
        for name in PUBLISHED_SHARED:
            self.assertIn(f"#   fhr:{name}\n", head)
        # Core terms are classified as core, not as FHP-owned.
        core = head.split("Inherited core terms")[1].split("Inherited family terms")[0]
        for name in ("DerivedFrom", "derivedFrom", "headerType", "relationship"):
            self.assertIn(f"#   fhr:{name}\n", core)

    def test_shared_vocabulary_is_pinned_to_the_release(self):
        head = self.text.split("@prefix")[0]
        self.assertEqual(make_jsonld.FHP_SHARED_RELEASE, "v0.4.0")
        self.assertEqual(make_jsonld.FHP_SHARED_COMMIT, RELEASE_COMMIT)
        self.assertEqual(make_jsonld.FHP_SHARED_TERMS_SHA256, RELEASE_TERMS_SHA256)
        for value in (make_jsonld.FHP_SHARED_COMMIT,
                      f"FAIR-bioHeaders-Specification {make_jsonld.FHP_SHARED_RELEASE}",
                      make_jsonld.FHP_SHARED_TERMS_URL,
                      make_jsonld.FHP_SHARED_RELEASE_URL):
            with self.subTest(value=value):
                self.assertIn(value, head)
        # A mutable branch or a template is not a pin.
        self.assertNotIn("FAIR-bioHeaders-Specification/main/jsonld/terms.ttl", head)
        self.assertNotIn("fhr/vX.Y.Z/jsonld/terms.ttl", head)

    def test_pinned_shared_vocabulary_matches_the_release_bytes(self):
        import hashlib
        from rdflib import Graph
        from rdflib.namespace import RDF, RDFS
        data = RELEASE_TERMS.read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), RELEASE_TERMS_SHA256)
        graph = Graph().parse(RELEASE_TERMS, format="turtle")
        defined = self.defined(graph, RDFS.Class) | self.defined(graph, RDF.Property)
        self.assertLessEqual(PUBLISHED_SHARED, defined)
        # Audit the reused meanings: nameType is published, Agent names it, and
        # schemaVersion is the MAJOR.MINOR contract string (not a number).
        agent = str(next(graph.objects(self.FHR.Agent, RDFS.comment)))
        self.assertIn("nameType", agent)
        version = str(next(graph.objects(self.FHR.schemaVersion, RDFS.comment)))
        self.assertIn("MAJOR.MINOR", version)
        self.assertTrue(list(graph.objects(self.FHR.nameType, RDFS.comment)))


class WriterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.examples = examples()
        cls.context = json.loads(FHP_CONTEXT.read_text())["@context"]

    def test_writer_steps(self):
        for name, record in self.examples.items():
            with self.subTest(record=name):
                document = make_jsonld.fhp_to_jsonld(record)
                self.assertEqual(list(document)[:2], ["@context", "@type"])
                self.assertEqual(document["@context"], self.context)
                self.assertEqual(document["@type"], "Dataset")
                self.assertEqual(list(document)[2:], list(record))
                for key, kind in make_jsonld.FHP_NODE_TYPES.items():
                    if isinstance(record.get(key), dict):
                        self.assertEqual(document[key]["@type"], kind)
                for key, kind in make_jsonld.FHP_LIST_TYPES.items():
                    for item in document.get(key, []):
                        if isinstance(item, dict):
                            self.assertEqual(item["@type"], kind)
                for item, written in zip(record.get("metadataAuthor", []),
                                         document.get("metadataAuthor", [])):
                    self.assertEqual(written["@type"], make_jsonld.author_type(item))

    def test_name_type_is_written_and_preserved(self):
        record = copy.deepcopy(self.examples["minimal-predicted"])
        record["metadataAuthor"] = [
            {"name": "A person (placeholder)", "nameType": "Personal"},
            {"name": "An organization (placeholder)", "nameType": "Organizational"},
            {"name": "Name only (placeholder)"},
        ]
        document = make_jsonld.fhp_to_jsonld(record)
        self.assertEqual([item["nameType"] for item in document["metadataAuthor"][:2]],
                         ["Personal", "Organizational"])
        self.assertEqual([item["@type"] for item in document["metadataAuthor"]],
                         ["Person", "Organization", "Agent"])
        back = make_jsonld.fhp_canonical_record(json.loads(json.dumps(document)))
        self.assertEqual([item.get("nameType") for item in back["metadataAuthor"]],
                         ["Personal", "Organizational", None])
        self.assertTrue(equal(back, record))

    def test_parent_accession_children_are_typed(self):
        record = parent_accession_record()
        document = make_jsonld.fhp_to_jsonld(record)
        parents = document["derivedFrom"]
        self.assertEqual([item["@type"] for item in parents],
                         ["DerivedFrom", "DerivedFrom"])
        self.assertEqual(parents[0]["accessionID"]["@type"], "PropertyValue")
        self.assertEqual(parents[0]["accessionID"]["name"], "UP000005640")
        self.assertEqual(parents[1]["@type"], "DerivedFrom")
        self.assertNotIn("accessionID", parents[1])
        self.assertEqual([item["accessionID"]["name"] for item in parents
                          if "accessionID" in item], ["UP000005640"])
        back = make_jsonld.fhp_canonical_record(json.loads(json.dumps(document)))
        self.assertTrue(equal(back, record))

    def test_canonical_round_trip(self):
        for name, record in self.examples.items():
            with self.subTest(record=name):
                document = json.loads(json.dumps(make_jsonld.fhp_to_jsonld(record)))
                self.assertTrue(equal(make_jsonld.fhp_canonical_record(document), record))

    def test_ordered_authors_and_nested_objects_are_preserved(self):
        record = copy.deepcopy(self.examples["rich-predicted"])
        record["metadataAuthor"] = [
            {"name": "First author (placeholder)"},
            {"name": "Second author (placeholder)", "uri": "https://orcid.org/0000-0002-1825-0097"},
            {"name": "Third author (placeholder)"},
        ]
        document = make_jsonld.fhp_to_jsonld(record)
        self.assertEqual([item["name"] for item in document["metadataAuthor"]],
                         [item["name"] for item in record["metadataAuthor"]])
        back = make_jsonld.fhp_canonical_record(json.loads(json.dumps(document)))
        self.assertEqual([item["name"] for item in back["metadataAuthor"]],
                         [item["name"] for item in record["metadataAuthor"]])
        self.assertTrue(equal(back, record))
        self.assertEqual([item["headerType"] for item in back["derivedFrom"]],
                         [item["headerType"] for item in record["derivedFrom"]])

    def test_scalar_types_are_preserved(self):
        record = self.examples["rich-predicted"]
        document = json.loads(json.dumps(make_jsonld.fhp_to_jsonld(record)))
        # The pinned FHP line (1.2 at shared v0.6.0): schemaVersion is a
        # string; counts and the genetic code stay integers (never strings).
        self.assertEqual(document["schemaVersion"], CONTRACT["schemaVersion"])
        self.assertIsInstance(document["schemaVersion"], str)
        self.assertIsInstance(document["geneticCode"], int)
        self.assertIsInstance(document["sequenceStats"]["sequenceCount"], int)
        back = make_jsonld.fhp_canonical_record(document)
        self.assertEqual(back["schemaVersion"], CONTRACT["schemaVersion"])
        self.assertIsInstance(back["schemaVersion"], str)
        self.assertIsInstance(back["geneticCode"], int)
        self.assertIsInstance(back["sequenceStats"]["totalResidues"], int)

    def test_released_schema_url_is_used(self):
        for name, record in self.examples.items():
            with self.subTest(record=name):
                self.assertEqual(record["schema"], CONTRACT["w3id"])
                self.assertEqual(record["schemaVersion"], CONTRACT["schemaVersion"])
                self.assertEqual(make_jsonld.fhp_to_jsonld(record)["schemaVersion"],
                                 CONTRACT["schemaVersion"])

    def test_absent_optional_fields_stay_absent(self):
        minimal = self.examples["minimal-predicted"]
        document = make_jsonld.fhp_to_jsonld(minimal)
        self.assertEqual(set(document) - {"@context", "@type"}, set(minimal))
        for key in ("source", "derivedFrom", "completeness", "sequenceStats"):
            self.assertNotIn(key, document)

    def test_extension_fields_are_omitted_and_reported(self):
        record = dict(self.examples["minimal-predicted"],
                      **{"x-source-note": "private extension",
                         "x-review": {"flag": True}})
        warnings = []
        document = make_jsonld.fhp_to_jsonld(record, warn=warnings.append)
        self.assertNotIn("x-source-note", document)
        self.assertNotIn("x-review", document)
        self.assertEqual(
            warnings,
            ["JSON-LD: extension fields were not emitted: x-source-note, x-review"])
        self.assertIn("x-source-note", record)
        with self.assertWarnsRegex(
                UserWarning, "extension fields were not emitted: x-source-note, x-review"):
            make_jsonld.fhp_to_jsonld(record)
        text_warnings = []
        text = make_jsonld.fhp_jsonld_text(record, warn=text_warnings.append)
        self.assertNotIn("x-source-note", json.loads(text))
        self.assertEqual(text_warnings, warnings)

    def test_source_relationships_are_preserved(self):
        record = self.examples["rich-mixed"]
        document = make_jsonld.fhp_to_jsonld(record)
        back = make_jsonld.fhp_canonical_record(json.loads(json.dumps(document)))
        self.assertEqual([item["name"] for item in back["source"]],
                         [item["name"] for item in record["source"]])
        self.assertEqual([item["relationship"] for item in back["derivedFrom"]],
                         [item["relationship"] for item in record["derivedFrom"]])
        self.assertEqual(back["sourceType"], record["sourceType"])

    def test_fixtures_are_writer_output(self):
        for stem in make_jsonld.FHP_EXAMPLES:
            with self.subTest(example=stem):
                record = self.examples[stem]
                text = (ROOT / "examples" / "fhp" / f"{stem}.fhp.jsonld").read_text(
                    encoding="utf-8")
                self.assertEqual(text, make_jsonld.fhp_jsonld_text(record))

    def test_documentation_url_becomes_subject_of(self):
        record = dict(self.examples["minimal-predicted"],
                      documentation="https://example.org/proteome/README")
        document = make_jsonld.fhp_to_jsonld(record)
        self.assertNotIn("documentation", document)
        self.assertEqual(document["subjectOf"], record["documentation"])
        back = make_jsonld.fhp_canonical_record(json.loads(json.dumps(document)))
        self.assertTrue(equal(back, record))


class ReaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.examples = examples()
        cls.record = cls.examples["rich-predicted"]
        cls.document = make_jsonld.fhp_to_jsonld(cls.record)

    def test_unknown_context_is_rejected(self):
        for context in ("https://schema.org/",
                        "https://example.org/unknown.jsonld",
                        "https://raw.githubusercontent.com/FAIR-bioHeaders/"
                        "FAIR-bioHeaders-Specification/main/jsonld/fhr.context.jsonld"):
            with self.subTest(context=context):
                document = dict(self.document, **{"@context": context})
                with self.assertRaisesRegex(ValueError, "FHP"):
                    make_jsonld.fhp_canonical_record(document)

    def test_embedded_fhr_context_is_rejected(self):
        document = dict(self.document,
                        **{"@context": json.loads(
                            (ROOT / "jsonld" / "fhr.context.jsonld").read_text())["@context"]})
        with self.assertRaisesRegex(ValueError, "canonical FHP"):
            make_jsonld.fhp_canonical_record(document)

    def test_unsupported_jsonld_version_is_rejected(self):
        for version in (1.0, 2.0, "1.1"):
            with self.subTest(version=version):
                context = {**self.document["@context"], "@version": version}
                document = {**self.document, "@context": context}
                with self.assertRaisesRegex(ValueError, "@version"):
                    make_jsonld.fhp_canonical_record(document)

    def test_known_context_url_is_served_offline(self):
        for url in make_jsonld.FHP_KNOWN_CONTEXT_URLS:
            with self.subTest(url=url):
                document = dict(self.document, **{"@context": url})
                self.assertTrue(make_jsonld.fhp_is_canonical(document))
                self.assertTrue(equal(make_jsonld.fhp_canonical_record(document), self.record))

    def test_loader_never_fetches(self):
        for url in ("https://schema.org/", "https://example.org/fhp.jsonld", ""):
            with self.subTest(url=url):
                with self.assertRaisesRegex(ValueError, "nothing is fetched"):
                    make_jsonld.fhp_load_context(url)

    def test_root_id_is_set_aside(self):
        document = dict(self.document, **{"@id": "https://example.org/proteome"})
        warnings = []
        back = make_jsonld.fhp_canonical_record(document, warn=warnings.append)
        self.assertTrue(equal(back, self.record))
        self.assertEqual(len(warnings), 1)

    def test_extension_fields_are_rejected(self):
        document = dict(self.document, **{"x-source-note": "private extension",
                                          "x-review": {"flag": True}})
        with self.assertRaisesRegex(
                ValueError, "extension fields are not permitted: x-source-note, x-review"):
            make_jsonld.fhp_canonical_record(document)

    def test_export_document_is_not_fhp_metadata(self):
        export = json.loads(
            (ROOT / "examples" / "example.fhr.export.jsonld").read_text(encoding="utf-8"))
        with self.assertRaisesRegex(ValueError, "FHP"):
            make_jsonld.fhp_canonical_record(export)

    def test_wrong_nested_types_are_rejected(self):
        document = copy.deepcopy(self.document)
        document["@type"] = "CreativeWork"
        with self.assertRaisesRegex(ValueError, "the record"):
            make_jsonld.fhp_canonical_record(document)
        document = copy.deepcopy(self.document)
        document["taxon"]["@type"] = "Source"
        with self.assertRaisesRegex(ValueError, "taxon"):
            make_jsonld.fhp_canonical_record(document)
        document = copy.deepcopy(self.document)
        document["derivedFrom"][0]["@type"] = "Source"
        with self.assertRaisesRegex(ValueError, r"derivedFrom\[0\]"):
            make_jsonld.fhp_canonical_record(document)
        document = copy.deepcopy(self.document)
        document["metadataAuthor"][0]["@type"] = "Source"
        with self.assertRaisesRegex(ValueError, r"metadataAuthor\[0\]"):
            make_jsonld.fhp_canonical_record(document)
        document = copy.deepcopy(self.document)
        document["source"] = [{"@type": "Taxon", "name": "x"}]
        with self.assertRaisesRegex(ValueError, r"source\[0\]"):
            make_jsonld.fhp_canonical_record(document)

    def test_missing_nested_type_is_rejected(self):
        document = copy.deepcopy(self.document)
        del document["taxon"]["@type"]
        with self.assertRaisesRegex(ValueError, "taxon.*no @type"):
            make_jsonld.fhp_canonical_record(document)

    def test_parent_accession_type_is_checked(self):
        document = copy.deepcopy(self.document)
        document["derivedFrom"][0]["accessionID"] = {"@type": "Taxon", "name": "x"}
        with self.assertRaisesRegex(ValueError, r"derivedFrom\[0\]\.accessionID"):
            make_jsonld.fhp_canonical_record(document)

    def test_correct_parent_accession_type_is_accepted(self):
        document = copy.deepcopy(self.document)
        document["derivedFrom"][0]["accessionID"] = {
            "@type": "PropertyValue", "name": "x"}
        back = make_jsonld.fhp_canonical_record(document)
        self.assertEqual(back["derivedFrom"][0]["accessionID"], {"name": "x"})

    def test_author_type_must_match_explicit_name_type(self):
        cases = [
            ("Personal", "Organization",
             r'metadataAuthor\[0\].*nameType "Personal" derives Person'),
            ("Organizational", "Person",
             r'metadataAuthor\[0\].*nameType "Organizational" derives Organization'),
        ]
        for name_type, declared, message in cases:
            with self.subTest(name_type=name_type, declared=declared):
                document = copy.deepcopy(self.document)
                document["metadataAuthor"] = [
                    {"@type": declared, "name": "Synthetic author (placeholder)",
                     "nameType": name_type}]
                with self.assertRaisesRegex(ValueError, message):
                    make_jsonld.fhp_canonical_record(document)

    def test_author_type_matches_correct_explicit_name_type(self):
        for name_type, expected in (("Personal", "Person"),
                                    ("Organizational", "Organization")):
            with self.subTest(name_type=name_type):
                record = copy.deepcopy(self.examples["minimal-predicted"])
                record["metadataAuthor"] = [
                    {"name": "Synthetic author (placeholder)", "nameType": name_type}]
                document = json.loads(json.dumps(make_jsonld.fhp_to_jsonld(record)))
                self.assertEqual(document["metadataAuthor"][0]["@type"], expected)
                back = make_jsonld.fhp_canonical_record(document)
                self.assertTrue(equal(back, record))
                self.assertEqual(back["metadataAuthor"][0]["nameType"], name_type)

    def test_author_type_follows_the_uri_fallback(self):
        orcid = "https://orcid.org/0000-0002-1825-0097"
        ror = "https://ror.org/05gq02987"
        cases = [
            ({"name": "Person (placeholder)", "uri": orcid}, "Person", True),
            ({"name": "Person (placeholder)", "uri": orcid}, "Organization", False),
            ({"name": "Organization (placeholder)", "uri": ror}, "Organization", True),
            ({"name": "Organization (placeholder)", "uri": ror}, "Person", False),
            ({"name": "Unclassified (placeholder)"}, "Agent", True),
            ({"name": "Unclassified (placeholder)"}, "Person", False),
        ]
        for author, declared, accepted in cases:
            with self.subTest(author=author, declared=declared):
                record = copy.deepcopy(self.examples["minimal-predicted"])
                record["metadataAuthor"] = [dict(author)]
                document = json.loads(json.dumps(make_jsonld.fhp_to_jsonld(record)))
                document["metadataAuthor"][0]["@type"] = declared
                if accepted:
                    back = make_jsonld.fhp_canonical_record(document)
                    self.assertTrue(equal(back, record))
                else:
                    expected = make_jsonld.author_type(author)
                    with self.assertRaisesRegex(
                            ValueError, rf"metadataAuthor\[0\].*derives {expected}"):
                        make_jsonld.fhp_canonical_record(document)

    def test_explicit_name_type_wins_over_a_contradicting_uri(self):
        # nameType decides the writer's type, so an ORCID cannot override it.
        record = copy.deepcopy(self.examples["minimal-predicted"])
        record["metadataAuthor"] = [
            {"name": "Organization (placeholder)", "nameType": "Organizational",
             "uri": "https://orcid.org/0000-0002-1825-0097"}]
        document = json.loads(json.dumps(make_jsonld.fhp_to_jsonld(record)))
        self.assertEqual(document["metadataAuthor"][0]["@type"], "Organization")
        back = make_jsonld.fhp_canonical_record(document)
        self.assertTrue(equal(back, record))


class ReleasedContractTests(unittest.TestCase):
    """The released contract line (FHP 1.2 at shared v0.6.0): validate the
    examples against the pinned release copy, which is this tree's working
    fhp.json (provenance.json). The FHP 1.0 and 1.1 lines stay covered by the
    immutable v0.4.0 and v0.5.0 pins and in tests/test_fhp_schema.py."""

    @classmethod
    def setUpClass(cls):
        from jsonschema import Draft202012Validator, FormatChecker
        cls.schema = json.loads((ROOT / "fhp.json").read_text(encoding="utf-8"))
        cls.validator = Draft202012Validator(cls.schema, format_checker=FormatChecker())
        cls.examples = examples()

    def test_working_schema_is_the_pinned_release_copy(self):
        """The #31 regression guard: the working fhp.json must equal the
        released FAIR-bioHeaders-Specification v0.6.0 bytes. The digest is the
        v0.6.0 tag's fhp.json (recorded in the issue), the byte identity is
        against this tree's v0.6.0 release pin, and scripts/check_shared_parity.py
        --upstream (CI) verifies that pin against commit
        0ae18b00ee4bd71ab2dc28bae706b0f9d195076b in the shared repository; the
        provenance assertions below tie the two ends together. A regression to
        the stale 1.1 copy — the failure mode #31 closes — fails here."""
        import hashlib
        data = (ROOT / "fhp.json").read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(),
                         "92a0b3cbcfe69939ebfaac69f0c5958ce426c005873efe8d3e3eb0fc0dab6de5")
        self.assertEqual(data,
                         (ROOT / "tests" / "fixtures" / "releases"
                          / "fhp-v0.6.0.json").read_bytes())
        self.assertEqual(self.schema["$defs"]["FHP"]["properties"]["schemaVersion"]["enum"],
                         ["1.0", "1.1", "1.2"])
        prov = json.loads((ROOT / "provenance.json").read_text(encoding="utf-8"))
        self.assertEqual(prov["fhpContract"]["schemaVersion"], "1.2")
        self.assertEqual(prov["fhpContract"]["sharedRelease"], "v0.6.0")
        by_local = {e["local"]: e for e in prov["copied"]}
        contract_commit = "0ae18b00ee4bd71ab2dc28bae706b0f9d195076b"
        for local in ("fhp.json", "tests/fixtures/releases/fhp-v0.6.0.json"):
            entry = by_local[local]
            # The full-package resync made v0.6.0 the package commit, so the
            # entries take source.commit instead of a per-entry override.
            self.assertEqual(entry.get("commit", prov["source"]["commit"]),
                             contract_commit, local)
            self.assertEqual(entry["sha256"], hashlib.sha256(data).hexdigest(), local)

    def test_pinned_schema_is_the_released_fhp_1_0(self):
        import hashlib
        released_10 = json.loads(RELEASE_SCHEMA.read_text(encoding="utf-8"))
        data = RELEASE_SCHEMA.read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(),
                         "e3f8f45260b833f931644e87ff7530cb9b4151e67094023dd96edde9a1d90366")
        self.assertEqual(released_10["$defs"]["FHP"]["properties"]["schemaVersion"]["enum"],
                         ["1.0"])
        self.assertIn("nameType",
                      released_10["$defs"]["Author"]["properties"])

    def test_examples_validate_against_the_released_schema(self):
        for name, record in self.examples.items():
            with self.subTest(record=name):
                self.assertEqual(list(self.validator.iter_errors(record)), [])

    def test_canonical_round_trip_validates_against_the_released_schema(self):
        for name, record in self.examples.items():
            with self.subTest(record=name):
                document = json.loads(json.dumps(make_jsonld.fhp_to_jsonld(record)))
                back = make_jsonld.fhp_canonical_record(document)
                self.assertEqual(list(self.validator.iter_errors(back)), [])
                self.assertTrue(equal(back, record))

    def test_name_type_survives_the_released_schema_round_trip(self):
        record = self.examples["rich-predicted"]
        self.assertIn("nameType", record["metadataAuthor"][0])
        document = json.loads(json.dumps(make_jsonld.fhp_to_jsonld(record)))
        back = make_jsonld.fhp_canonical_record(document)
        self.assertEqual(back["metadataAuthor"][0]["nameType"], "Personal")
        self.assertEqual(document["metadataAuthor"][0]["@type"], "Person")


def fhp_loader(url, options=None):
    """Bundled-only FHP document loader: known context URLs, nothing else."""
    if url in make_jsonld.FHP_KNOWN_CONTEXT_URLS:
        return {"contextUrl": None, "documentUrl": url,
                "document": make_jsonld.load_fhp_context()}
    raise pyld.JsonLdError(f"not available offline: {url}", "jsonld.LoadDocumentError",
                           code="loading document failed")


@unittest.skipIf(pyld is None, "PyLD is not installed: pip install -r requirements-jsonld.txt")
class ProcessorTests(unittest.TestCase):
    """PyLD 3.3.0 expansion and compaction with a bundled-only loader."""

    @classmethod
    def setUpClass(cls):
        cls.examples = examples()
        cls.context = make_jsonld.load_fhp_context()

    def test_expand_and_compact_back(self):
        for name, record in self.examples.items():
            with self.subTest(record=name):
                document = make_jsonld.fhp_to_jsonld(record)
                expanded = pyld.expand(document, {"documentLoader": fhp_loader})
                compacted = pyld.compact(expanded, self.context, {"documentLoader": fhp_loader})
                back = make_jsonld.fhp_canonical_record(compacted, warn=lambda message: None)
                self.assertTrue(equal(back, record), json.dumps(back, indent=1))

    def test_parent_accession_round_trip(self):
        record = parent_accession_record()
        document = make_jsonld.fhp_to_jsonld(record)
        expanded = pyld.expand(document, {"documentLoader": fhp_loader})

        def nodes(value):
            if isinstance(value, list):
                for item in value:
                    yield from nodes(item)
            elif isinstance(value, dict):
                yield value
                for item in value.values():
                    yield from nodes(item)

        typed = [node for node in nodes(expanded)
                 if node.get("@type") == [SDO + "PropertyValue"]]
        self.assertEqual(len(typed), 1)
        self.assertIn(SDO + "name", typed[0])
        compacted = pyld.compact(expanded, self.context, {"documentLoader": fhp_loader})
        back = make_jsonld.fhp_canonical_record(compacted, warn=lambda message: None)
        self.assertTrue(equal(back, record), json.dumps(back, indent=1))
        self.assertEqual([item["headerType"] for item in back["derivedFrom"]],
                         [item["headerType"] for item in record["derivedFrom"]])

    def test_ordered_authors_survive_expand_and_compact(self):
        record = copy.deepcopy(self.examples["rich-predicted"])
        record["metadataAuthor"] = [
            {"name": "First author (placeholder)"},
            {"name": "Second author (placeholder)", "nameType": "Organizational"},
            {"name": "Third author (placeholder)"},
        ]
        document = make_jsonld.fhp_to_jsonld(record)
        expanded = pyld.expand(document, {"documentLoader": fhp_loader})
        expanded_text = json.dumps(expanded)
        self.assertIn("@list", expanded_text)
        compacted = pyld.compact(expanded, self.context, {"documentLoader": fhp_loader})
        back = make_jsonld.fhp_canonical_record(compacted, warn=lambda message: None)
        self.assertEqual([item["name"] for item in back["metadataAuthor"]],
                         ["First author (placeholder)", "Second author (placeholder)",
                          "Third author (placeholder)"])
        self.assertEqual(back["metadataAuthor"][1]["nameType"], "Organizational")
        self.assertEqual([item["headerType"] for item in back["derivedFrom"]],
                         [item["headerType"] for item in record["derivedFrom"]])

    def test_known_context_url_expands_like_the_embedded_context(self):
        record = self.examples["minimal-database"]
        embedded = make_jsonld.fhp_to_jsonld(record)
        by_url = dict(embedded, **{"@context": make_jsonld.FHP_RAW_MAIN_CONTEXT_URL})
        self.assertEqual(pyld.expand(embedded, {"documentLoader": fhp_loader}),
                         pyld.expand(by_url, {"documentLoader": fhp_loader}))

    def test_loader_refuses_other_urls(self):
        document = dict(make_jsonld.fhp_to_jsonld(self.examples["minimal-predicted"]),
                        **{"@context": "https://schema.org/"})
        with self.assertRaises(pyld.JsonLdError):
            pyld.expand(document, {"documentLoader": fhp_loader})

    def test_expanded_predicates_are_schema_org_or_fhr(self):
        document = make_jsonld.fhp_to_jsonld(self.examples["rich-predicted"])
        expanded = pyld.expand(document, {"documentLoader": fhp_loader})
        predicates = set()

        def walk(node):
            if isinstance(node, list):
                for item in node:
                    walk(item)
            elif isinstance(node, dict):
                if "@value" in node:
                    return
                if "@list" in node:
                    walk(node["@list"])
                    return
                for key, value in node.items():
                    if not key.startswith("@"):
                        predicates.add(key)
                        walk(value)

        walk(expanded)
        self.assertTrue(predicates)
        for predicate in predicates:
            self.assertTrue(predicate.startswith((SDO, FHR)), predicate)


class DocumentationTests(unittest.TestCase):
    def test_released_line_and_serialization_status_are_documented(self):
        """docs/FHP.md is the pinned shared publication copy (issue #3): it states
        the released contract line (FHP 1.2 at shared v0.6.0, 1.1 at v0.5.0,
        1.0 at v0.4.0).
        The development-tree serialization status (draft microdata/context,
        FAIR-bioHeaders-Tools#58, the pinned shared vocabulary commit) lives in
        docs/JSONLD.md and CHANGELOG.md."""
        fhp = (ROOT / "docs" / "FHP.md").read_text(encoding="utf-8")
        jsonld = (ROOT / "docs" / "JSONLD.md").read_text(encoding="utf-8")
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn(f'"{CONTRACT["schemaVersion"]}"', fhp)
        self.assertIn(CONTRACT["w3id"], fhp)
        self.assertIn(f'"{CONTRACT["previousSchemaVersion"]}"', fhp)
        self.assertIn("released", fhp)
        for text, name in ((jsonld, "docs/JSONLD.md"), (changelog, "CHANGELOG.md")):
            with self.subTest(document=name):
                self.assertIn("FAIR-bioHeaders-Tools#58", text)
                self.assertIn("fhp.context.jsonld", text)
                self.assertIn("one-way", text.lower())
        # The reused shared vocabulary is pinned, not linked through main.
        for text in (jsonld, changelog):
            self.assertIn("v0.4.0", text)
            self.assertIn(make_jsonld.FHP_SHARED_COMMIT, text)


HUGE_INTEGER_FIXTURE = ROOT / "tests" / "fixtures" / "fhp" / "jsonld" / "huge-integer"


class HugeIntegerTests(unittest.TestCase):
    """FORMAT.md R13: integers outside the finite binary64 range (docs/JSONLD.md, FHP)."""

    @classmethod
    def setUpClass(cls):
        cls.record = make_jsonld.load_fhp_json((HUGE_INTEGER_FIXTURE / "record.fhp.json")
                                               .read_text(encoding="utf-8"))
        cls.text = (HUGE_INTEGER_FIXTURE / "expected.fhp.jsonld").read_text(encoding="utf-8")
        cls.document = json.loads(cls.text)
        cls.residues = cls.record["sequenceStats"]["totalResidues"]
        cls.count = cls.record["source"][0]["sequenceCount"]

    def literal(self, value):
        return {"@value": str(value), "@type": XSD + "integer"}

    def test_fixture_is_valid_and_exceeds_binary64(self):
        from jsonschema import Draft202012Validator, FormatChecker

        schema = json.loads((ROOT / "fhp.json").read_text(encoding="utf-8"))
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        self.assertEqual([error.message for error in validator.iter_errors(self.record)], [])
        for value in (self.residues, self.count):
            self.assertGreater(value, int(sys.float_info.max))

    def test_fixture_is_writer_output(self):
        self.assertEqual(self.text, make_jsonld.fhp_jsonld_text(self.record))

    def test_writer_types_only_integers_outside_binary64(self):
        stats = self.document["sequenceStats"]
        self.assertEqual(stats["totalResidues"], self.literal(self.residues))
        self.assertEqual(stats["sequenceCount"], 147520)
        self.assertEqual(self.document["source"][0]["sequenceCount"], self.literal(self.count))
        self.assertEqual(self.document["completeness"]["total"], 13780)
        limit = int(sys.float_info.max)
        for value, written in ((limit, limit), (limit + 1, self.literal(limit + 1)),
                               (-limit - 1, self.literal(-limit - 1))):
            record = copy.deepcopy(self.record)
            record["sequenceStats"]["totalResidues"] = value
            with self.subTest(value=str(value)[:12]):
                document = make_jsonld.fhp_to_jsonld(record)
                self.assertEqual(document["sequenceStats"]["totalResidues"], written)

    def test_canonical_round_trip_is_exact(self):
        self.assertTrue(make_jsonld.fhp_is_canonical(self.document))
        back = make_jsonld.fhp_canonical_record(self.document)
        self.assertTrue(equal(back, self.record))
        self.assertIs(type(back["sequenceStats"]["totalResidues"]), int)

    def test_only_the_writers_spelling_is_canonical(self):
        digits = str(self.residues)
        for literal in ({"@value": "+" + digits, "@type": XSD + "integer"},
                        {"@value": "0" + digits, "@type": XSD + "integer"},
                        {"@value": "12", "@type": XSD + "integer"},
                        {"@value": digits, "@type": "xsd:integer"},
                        {"@value": digits, "@type": XSD + "decimal"},
                        {"@value": int(digits), "@type": XSD + "integer"},
                        {"@value": digits, "@type": XSD + "integer", "@language": "en"},
                        {"@value": digits}):
            document = copy.deepcopy(self.document)
            document["sequenceStats"]["totalResidues"] = literal
            with self.subTest(literal={k: str(v)[:12] for k, v in literal.items()}):
                self.assertFalse(make_jsonld.fhp_is_canonical(document))
                with self.assertRaisesRegex(ValueError, "canonical FHP"):
                    make_jsonld.fhp_canonical_record(document)

    def test_past_pythons_default_digit_limit(self):
        """5,000 digits: beyond CPython's default 4,300-digit int/str limit."""
        import decimal

        long = int(decimal.Decimal("9" * 5000))
        record = copy.deepcopy(self.record)
        record["sequenceStats"]["totalResidues"] = long
        document = make_jsonld.fhp_to_jsonld(record)
        self.assertEqual(document["sequenceStats"]["totalResidues"],
                         {"@value": "9" * 5000, "@type": XSD + "integer"})
        back = make_jsonld.fhp_canonical_record(document)
        self.assertEqual(back["sequenceStats"]["totalResidues"], long)

    def test_a_plain_json_number_is_still_read(self):
        """Documents written before this rule hold the bare number; they stay readable."""
        document = copy.deepcopy(self.document)
        document["sequenceStats"]["totalResidues"] = self.residues
        document["source"][0]["sequenceCount"] = self.count
        back = make_jsonld.fhp_canonical_record(json.loads(json.dumps(document)))
        self.assertTrue(equal(back, self.record))

    def test_fhr_canonical_form_here_is_unchanged(self):
        """The frozen FHR copy in this tree does not gain the FHP allowance."""
        context = make_jsonld.load_context()
        document = {"@context": context["@context"], "@type": "Dataset",
                    "vitalStats": {"@type": "VitalStats",
                                   "totalBasePairs": self.literal(self.residues)}}
        self.assertFalse(make_jsonld.is_canonical(document))

    @unittest.skipIf(pyld is None, "PyLD is not installed: pip install -r requirements-jsonld.txt")
    def test_expand_and_compact_keep_the_exact_integers(self):
        expanded = pyld.expand(self.document, {"documentLoader": fhp_loader})
        stats = expanded[0][FHR + "sequenceStats"][0]
        self.assertEqual(stats[FHR + "totalResidues"], [self.literal(self.residues)])
        source = expanded[0][FHR + "source"][0]["@list"][0]
        self.assertEqual(source[FHR + "sequenceCount"], [self.literal(self.count)])
        compacted = pyld.compact(expanded, make_jsonld.load_fhp_context(),
                                 {"documentLoader": fhp_loader})
        back = make_jsonld.fhp_canonical_record(compacted, warn=lambda message: None)
        self.assertTrue(equal(back, self.record), json.dumps(back, indent=1)[:2000])


HUGE_INTEGER_5000_FIXTURE = ROOT / "tests" / "fixtures" / "fhp" / "jsonld" / "huge-integer-5000"


class OnDiskLongIntegerTests(unittest.TestCase):
    """Review of #50: a 5,000-digit integer read from a fixture file, past CPython's
    default 4,300-digit int/str limit, through generation and --check."""

    def setUp(self):
        get = getattr(sys, "get_int_max_str_digits", None)
        self.limit = get() if get is not None else None

    def tearDown(self):
        # The loader must never change the process-wide limit.
        get = getattr(sys, "get_int_max_str_digits", None)
        self.assertEqual(get() if get is not None else None, self.limit)

    def record_text(self):
        return (HUGE_INTEGER_5000_FIXTURE / "record.fhp.json").read_text(encoding="utf-8")

    def test_the_fixture_is_past_the_default_limit(self):
        if self.limit in (None, 0):
            self.skipTest("this interpreter has no int/str digit limit")
        self.assertLess(self.limit, 5000)
        with self.assertRaises(ValueError):
            json.loads(self.record_text())

    def test_exact_loader_reads_it(self):
        record = make_jsonld.load_fhp_json(self.record_text())
        residues = record["sequenceStats"]["totalResidues"]
        self.assertIs(type(residues), int)
        self.assertEqual(residues, 10 ** 5000 - 1)
        self.assertEqual(record["sequenceStats"]["sequenceCount"], 147520)
        self.assertIsInstance(record["completeness"]["total"], int)

    def test_generation_reads_the_fixture_from_disk(self):
        outputs = make_jsonld.fhp_fixture_outputs()
        path = HUGE_INTEGER_5000_FIXTURE / "expected.fhp.jsonld"
        self.assertIn(path, outputs)
        self.assertEqual(outputs[path], path.read_text(encoding="utf-8"))
        document = json.loads(outputs[path])
        self.assertEqual(document["sequenceStats"]["totalResidues"],
                         {"@value": "9" * 5000, "@type": XSD + "integer"})
        back = make_jsonld.fhp_canonical_record(document)
        self.assertEqual(back, make_jsonld.load_fhp_json(self.record_text()))

    def test_generation_and_check_from_a_fresh_directory(self):
        """Copy the record alone into a temporary fixture tree, generate its expected
        output from disk, then let --check's comparison read it back."""
        import shutil
        import tempfile

        base = Path(tempfile.mkdtemp(dir=ROOT / "tests" / "fixtures" / "fhp"))
        try:
            case = base / "huge-integer-5000"
            case.mkdir()
            shutil.copyfile(HUGE_INTEGER_5000_FIXTURE / "record.fhp.json",
                            case / "record.fhp.json")
            with mock.patch.object(make_jsonld, "FHP_JSONLD_FIXTURES", base):
                outputs = make_jsonld.fhp_fixture_outputs()
                self.assertEqual(list(outputs), [case / "expected.fhp.jsonld"])
                with mock.patch("sys.stdout"), mock.patch("sys.stderr"):
                    self.assertEqual(make_jsonld.check(outputs), 1)  # not written yet
                for path, text in outputs.items():
                    path.write_text(text, encoding="utf-8")
                with mock.patch("sys.stdout"):
                    self.assertEqual(make_jsonld.check(outputs), 0)
            self.assertEqual((case / "expected.fhp.jsonld").read_bytes(),
                             (HUGE_INTEGER_5000_FIXTURE / "expected.fhp.jsonld").read_bytes())
        finally:
            shutil.rmtree(base)

    def test_command_line_check_reads_it_at_the_default_limit(self):
        """--check --fhp in a fresh interpreter, with the default limit in force."""
        env = {key: value for key, value in os.environ.items()
               if key != "PYTHONINTMAXSTRDIGITS"}
        result = subprocess.run([sys.executable, str(ROOT / "scripts/make_jsonld.py"),
                                 "--check", "--fhp"],
                                capture_output=True, text=True, env=env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
