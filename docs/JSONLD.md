# JSON-LD

FHR metadata has a JSON-LD form: the FHR record itself, with FHR's own keys, plus an
`@context` and `@type`. One document is both FHR metadata and linked data. A JSON-LD
processor reads it as schema.org and FAIR-bioHeaders vocabulary statements, and an FHR
tool reads it back to the identical record. `fhr.json` is unchanged: readers set the
JSON-LD keywords aside before schema validation.

- Context: [jsonld/fhr.context.jsonld](../jsonld/fhr.context.jsonld), generated from the
  LinkML model by `scripts/make_jsonld.py`. Do not edit it by hand.
- FAIR-bioHeaders terms (`https://w3id.org/fair-bioheaders/terms#`): [TERMS.md](TERMS.md) and
  [jsonld/terms.ttl](../jsonld/terms.ttl).
- Examples: [example.fhr.jsonld](../examples/example.fhr.jsonld) and
  [minimal.fhr.jsonld](../examples/minimal.fhr.jsonld), written from the JSON examples.
- Design and decisions: [specs/011-jsonld-mapping](../specs/011-jsonld-mapping/plan.md).

```bash
bioheaders convert examples/example.fhr.json example.fhr.jsonld
bioheaders convert example.fhr.jsonld back.json        # the same record again
```

## What the document contains

The writer (rule J7) emits, in this order:

1. `"@context"`: the context object, embedded rather than referenced by URL (see
   [Publication](#publication)).
2. `"@type": "Dataset"` (`schema:Dataset`).
3. Every FHR key of the record, in record order, with its value unchanged except that nested
   objects gain a first key `@type`:

   | FHR value | `@type` |
   | --- | --- |
   | `taxon` | `Taxon` (`schema:Taxon`) |
   | an item of `metadataAuthor` or `assemblyAuthor` | `Person` (`schema:Person`) when its `uri` is an ORCID iD; `Organization` (`schema:Organization`) when its `uri` is a ROR ID; otherwise `Agent` (`fhr:Agent`, "not classified") |
   | `accessionID` | `PropertyValue` (`schema:PropertyValue`) |
   | an object item of `assemblySoftware` | `SoftwareApplication` (`schema:SoftwareApplication`); a legacy string stays a string |
   | `vitalStats` | `VitalStats` (`fhr:VitalStats`) |

   A `documentation` value that is an absolute `http`, `https` or `ftp` URL (the scheme,
   in any letter case, at the very start, then `//`, a host and no whitespace or control
   character; [FORMAT.md](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Specification/blob/main/docs/FORMAT.md) R14 in FAIR-bioHeaders-Specification) is written under the key `subjectOf`
   (`schema:subjectOf`) in the same position. Anything else stays text under
   `documentation` (`schema:description`), including text with another scheme such as
   `file:///…` or `javascript:…`.
4. Nothing else. Absent optional fields stay absent; no `null` and no empty node is emitted.

FHR does not classify authors, so the type follows the identifier: an ORCID identifies a
person and a ROR ID an organization. A name alone implies neither, so it is typed `fhr:Agent`.
`fhr.json` currently allows only ORCID URIs for authors.

Nested objects that FHR leaves open (`taxon`, author items, `accessionID`, `vitalStats`) may
carry keys that the context does not define, such as `taxon.checksum`. They stay in the
document, so the FHR round trip is exact, but JSON-LD processors ignore them. The toolkit
prints one warning per key, for example
`FHR: JSON-LD: taxon.checksum has no JSON-LD term; linked-data consumers will ignore it`.

### Export context and Bioschemas

The record follows the property choices of the Bioschemas
[Dataset](https://bioschemas.org/profiles/Dataset/1.0-RELEASE),
[Taxon](https://bioschemas.org/profiles/Taxon/1.0-RELEASE),
[ComputationalTool](https://bioschemas.org/profiles/ComputationalTool/1.0-RELEASE) and
[Person](https://bioschemas.org/profiles/Person/0.3-DRAFT) profiles. It claims conformance only
when the Dataset minimum properties are all present. There is no Bioschemas profile for genome
assemblies.

Some minimum properties are not FHR fields. A writer may take them from an **export context**
(`bioheaders convert --export-context FILE`), a small YAML or JSON mapping that is kept outside
the FHR record. Its format is provisional until FAIR-bioHeaders-Specification#56 defines the shared export
context:

```yaml
id: https://example.org/datasets/hs-synthetic        # the dataset's IRI, written as @id
url: https://example.org/genomes/hs-synthetic        # its landing page, written as url
keywords: [genome assembly, Homo sapiens]            # written as keywords
```

All three keys are optional, and other keys are an error. `@id` follows `@type`; `keywords`
and `url` follow the FHR keys. When every Dataset minimum property is present, the writer then
adds `"conformsTo": "https://bioschemas.org/profiles/Dataset/1.0-RELEASE"`
(`dct:conformsTo`). Dataset 1.1 was still a draft on 2026-10-10, so 1.0-RELEASE is the profile
that is checked:

| Bioschemas Dataset minimum | Written from |
| --- | --- |
| `@id` | export context `id` |
| `description` | `documentation`, when it is text (a URL becomes `subjectOf`) |
| `identifier` | `identifier` (non-empty) |
| `keywords` | export context `keywords` |
| `license` | `reuseConditions` |
| `name` | `genome` |
| `url` | export context `url` |

Without an export context, or with an incomplete one, there is no `conformsTo`, and the toolkit
says which properties are missing. The Taxon, ComputationalTool and Person profiles also need
properties that FHR lacks (`taxonRank`, a tool `description`, a person `description` and
`mainEntityOfPage`, and their own `dct:conformsTo`), so they are followed but not claimed.

## Embedding in a web page

Put the document in a script element of the landing page:

```html
<script type="application/ld+json">
  … contents of example.fhr.jsonld …
</script>
```

Inside the element, every `<`, `>` and `&` in the JSON text must be written as a `\u`
escape (rule J8 below). Escaping only `</` is not enough. The page's microdata, if any, stays
separate ([MICRODATA.md](MICRODATA.md)) and is escaped as ordinary HTML text.

The toolkit's `bioheaders.jsonld.script_element(document)` writes such an element.

## Publication

- The canonical source of the context is `jsonld/fhr.context.jsonld` on `main`:
  `https://raw.githubusercontent.com/FAIR-bioHeaders/FAIR-bioHeaders-Specification/main/jsonld/fhr.context.jsonld`.
- Release copies are addressed as
  `https://w3id.org/fair-bioheaders/fhr/vX.Y.Z/jsonld/fhr.context.jsonld`, once a release
  contains the file. That URL redirects to the copy on the
  [GitHub Pages site](https://fhref.org/FAIR-bioHeaders-Specification/), which serves it as
  `application/ld+json` with CORS, so JSON-LD processors can load it.
- The vocabulary namespace `https://w3id.org/fair-bioheaders/terms` redirects by content
  negotiation: `Accept: text/turtle` gets `terms.ttl`, `Accept: application/ld+json` gets
  `terms.jsonld`, and anything else gets the HTML documentation page, where each term has an
  anchor (`#checksum`).
- Records still embed the context. Raw GitHub serves files as `text/plain`, which conforming
  JSON-LD processors must refuse to load as a context, and an embedded context also keeps old
  documents' meaning when the context changes and works offline.
- Term IRIs never change. The context changes only additively within one FHR `schemaVersion`.

### Files

| File | Contents |
| --- | --- |
| `jsonld/fhr.context.jsonld` | The JSON-LD 1.1 context |
| `jsonld/terms.ttl` | The vocabulary, as Turtle |
| `jsonld/terms.jsonld` | The vocabulary, as JSON-LD (the same triples) |
| `docs/TERMS.md` | The vocabulary's documentation page |

All four are generated by `scripts/make_jsonld.py` from the LinkML model; do not edit them.
`python scripts/make_jsonld.py --check` fails when one is out of date. `terms.ttl` starts with a
comment saying so, with its canonical URL and the release alias pattern; JSON cannot hold
comments, so the context and `terms.jsonld` have none. `scripts/build_pages.py` builds the Pages
site from them and from every release tag (`.github/workflows/jsonld-pages.yml`).

## FHP (draft)

FHP has its own JSON-LD context, [`jsonld/fhp.context.jsonld`](../jsonld/fhp.context.jsonld),
and FHP vocabulary additions, [`jsonld/fhp.terms.ttl`](../jsonld/fhp.terms.ttl) and
[`jsonld/fhp.terms.jsonld`](../jsonld/fhp.terms.jsonld), generated from `fhp_linkml.yml`
by `scripts/make_jsonld.py`. The toolkit reader and writer for the FHP form
are implemented and shipped: they landed in FAIR-bioHeaders-Tools
[#98](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Tools/pull/98)
(closing [FAIR-bioHeaders-Tools#58](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Tools/issues/58))
and were first released in **fair-bioheaders 0.8.2**. "Draft" here now refers only
to shared-publication state: these files are canonical in this repository and
their integration into the shared publication tree is coordinated through
[FAIR-bioHeaders-Specification#107](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Specification/issues/107).
The FHR context, vocabulary and writer above are unchanged.

The context and fixtures are generated from the synced model and describe the
**FHP 1.2 line** (shared v0.6.0, release commit `0ae18b00`): `fhp_linkml.yml`
imports the vendored core snapshot
[`schemas/core-v0.5.yaml`](../schemas/core-v0.5.yaml) and the v0.6.0 shared
object-model snapshot [`schemas/shared-v0.6.yaml`](../schemas/shared-v0.6.yaml),
so its schema is the pinned `fhp.json` (`schemaVersion` `"1.2"` — the string
contract version, the optional author `nameType`, the optional `x-` extension
fields of 1.1 and the dotted BUSCO dataset versions of 1.2). The dotted
`lineageDataset` values are ordinary strings, so 1.2 added no JSON-LD term and
left the context unchanged. The extension fields are deliberately not JSON-LD
terms: the writer omits them from the canonical document and reports the
omission. Released
FHP 1.0 records stay readable and writable against the immutable release
fixtures under `tests/fixtures/fhp/`. FHR and FHGFF3 in this development tree
still use the v0.3-era core (Q2).

FHP reuses the shared terms with their FHR IRIs and adds only its own, which stay
separate from the FHR meanings. The reused definitions are pinned to
FAIR-bioHeaders-Specification v0.4.0 (release commit
`84c2f90ab0e97c81d8afbf33eafe80ebade7a009`); that release's `jsonld/terms.ttl`
has SHA-256 `0c641879818a1ce02ed10348b344cb11c37fd86c8a120a9f9bfe8e618d32042c`
and is copied under `tests/fixtures/fhp/v0.4.0/` for audit. Terms inherited from the
shared core or family models are labelled as such, not presented as FHP-owned.

The canonical FHP form is loss-preserving, like the FHR one; it carries no export
terms. Order-sensitive arrays use `@list` so their order survives JSON-LD processing.
The writer types every inlined object recursively, so a `derivedFrom[].accessionID` is
a `PropertyValue` just like the root `accessionID`. The reader rejects a wrong or
missing nested `@type`. The FHP term table is the generated vocabulary
[`jsonld/fhp.terms.ttl`](../jsonld/fhp.terms.ttl) (and the field table for the
microdata form is in [FHP-MICRODATA.md](FHP-MICRODATA.md)); the pinned shared
[FHP.md](FHP.md), at the v0.6.0 release bytes, carries the F-01 bullet as the
shared repository corrected it in its PR #218: it names these bindings and the
fair-bioheaders 0.8.2 reader and writer. The fixtures are `examples/fhp/*.fhp.jsonld`, and
`tests/test_fhp_jsonld.py` checks the typed round trip against the pinned released
schema, ordered authors, nested objects, unknown-context and unsupported-`@version`
rejection, wrong nested types, and offline operation.

**Integers outside the finite binary64 range (FORMAT.md R13).** An FHP integer literal is
exact at any length, as in every FAIR-bioHeaders form. A JSON-LD processor converts a JSON
number to a binary64 double, which fails for an integer beyond the finite range
(about 1.8 × 10^308). The canonical FHP writer therefore applies the shared canonical rule
(J1 in FAIR-bioHeaders-Specification `docs/JSONLD.md`, from its PR #320) to the FHP form:

- The writer emits such an integer, wherever it occurs (for example
  `sequenceStats.totalResidues`, `source[].sequenceCount` or a `completeness` count), as the
  typed literal `{"@value": "<digits>", "@type": "http://www.w3.org/2001/XMLSchema#integer"}`.
  `<digits>` is the integer's exact decimal form: an optional `-`, with no `+` and no leading
  zeros. Every other integer stays a JSON number.
- A canonical FHP document may contain that value object, and only in that spelling: exactly
  the two keys, the full `xsd:integer` IRI (not `xsd:integer`), a string `@value` and a
  magnitude above the finite binary64 range. Any other value object makes the document
  non-canonical, and the reader rejects it. The reader restores the exact integer wherever
  the value object appears; the record is then validated against `fhp.json` as usual, so
  one in a string field such as `proteome` is reported there. The reference writer and
  reader convert through `decimal`, so Python's default 4300-digit limit does not apply, and
  `scripts/make_jsonld.py` reads FHP JSON records (the examples and the round-trip fixtures)
  with the same exact integer parser (`load_fhp_json`), without changing the process-wide
  limit and without any float conversion.
- A document written before this rule, with the integer as a bare JSON number, is still
  canonical and reads back to the same record. A JSON-LD processor cannot expand it.
- The FHP context, the vocabulary and `fhp.json` are unchanged, and so is every document
  whose integers fit in binary64. The value object needs no term, because it carries its
  datatype IRI.

A reader that predates this rule, such as the canonical FHP reader in fair-bioheaders 0.14.0
and earlier, rejects a document that carries the typed literal as non-canonical. It never
misreads one. The round-trip fixture is
[`tests/fixtures/fhp/jsonld/huge-integer/`](../tests/fixtures/fhp/jsonld/huge-integer/), where
`sequenceStats.totalResidues` and `source[0].sequenceCount` are 401-digit integers, and
[`tests/fixtures/fhp/jsonld/huge-integer-5000/`](../tests/fixtures/fhp/jsonld/huge-integer-5000/),
where `totalResidues` has 5,000 digits, past Python's default limit, so generation and
`--check` read it from disk with the exact parser.
`tests/test_fhp_jsonld.py` (`HugeIntegerTests`) checks the writer output, the exact canonical
and PyLD expand/compact round trips, the strict spelling, and that older documents stay
readable.

## The schema.org export

The [schema.org export](SCHEMAORG-EXPORT.md) is a separate, one-way profile (feature 013). It
writes the same record as a schema.org graph with a metadata-record `CreativeWork`, a `Grant`, an
`Observation` per statistic, a `CreateAction` for the assembly software and a `ScholarlyArticle`.
It does not change this canonical form. An export document cannot be read back as FHR metadata.

## What converting to RDF loses

The JSON-LD document round-trips exactly as FHR metadata. Converting it to RDF triples does not:

- `@set` arrays (the author lists, `identifier`, `genomeSynonym`, `instrument`, `relatedLink`,
  `assemblySoftware`) lose their order; `commandLineOption` is an RDF list and keeps it;
- empty arrays produce no triples;
- a JSON number such as `1.0` becomes `"1"^^xsd:integer`;
- nested keys without a term (above) are dropped.

## Reading rules

Readers turn a JSON-LD document into FHR metadata as follows. The rule ids are stable; the
conformance vectors in [conformance/](../conformance/README.md) cite them. A canonical
document (J1) needs no JSON-LD processor. Rules J3 to J5 read JSON-LD in other forms that use
the FHR context or none: expanded, with value objects or explicit IRIs, or a single record in a
`@graph`. J7 and J8 are writing rules.

- [J1] **Canonical form.** A document is canonical when its root is an object whose `@context`
  is a published FHR context, embedded (equal as parsed JSON to the `@context` value of
  `jsonld/fhr.context.jsonld`, comparing JSON types exactly, so `true` is not `1`) or referenced by a known FHR context URL (the raw-main URL above,
  or a release URL once releases contain the file); when the only keys starting with `@`
  anywhere are that root `@context`, an optional root `@id` and `@type` on any object; and when
  every `@type` value is a string or an array of strings. A reader sets the root `@context` and
  every `@type` aside. A root `subjectOf` string is the FHR `documentation` value; a document
  with both `documentation` and `subjectOf` is invalid. The export terms `@id`, `keywords`, `url`
  and `conformsTo` at the root are not FHR fields: they are set aside, with a warning. What
  remains is FHR JSON, including nested keys without a term.
- [J2] Duplicate object keys are invalid, as in JSON.
- [J3] **Other forms.** A document that is not canonical is interpreted by JSON-LD 1.1
  expansion, and the only context it may use is the FHR context. A top-level object (the
  document, or an item of a top-level array) may have a `@context` that is a known FHR context
  URL, which the reader serves from its own copy, or an embedded copy of the FHR context, equal
  as parsed JSON as in J1, or an array whose only item is one of those. A document with no
  context at all (expanded form) is allowed. Any other context makes the document invalid,
  before expansion and whatever it would expand to:
  - a remote or unknown context URL (for example `https://schema.org/`); nothing is fetched;
  - an embedded context that differs from the FHR context in any way, for example one with
    other term definitions, `@vocab`, `@base`, `@import`, `@propagate` or a changed
    `@protected`;
  - the FHR context followed or preceded by another context in an array;
  - a `@context` anywhere below the top level, in a node, a `@graph` item or a value.

  `@nest` is not allowed either: it gives its properties to the enclosing object, so a value
  that a JSON reader does not see at its key would still be read as that field.

  The reason is that a non-FHR context can change what terms mean, so JSON readers and
  JSON-LD readers could read different values from one document. A document written with
  another context must be rewritten in the canonical form, or expanded, before it is read as
  FHR metadata.
- [J4] **One record, every term mapped.** The expanded document must have exactly one top-level
  node object, directly or as the only item of `@graph`. Every property of that node, and of its
  nested nodes, must map to an FHR field in its scope through the reverse of the FHR context: the
  record (24 fields; `subjectOf` is read as `documentation`), the taxon, an author, the
  accession, `vitalStats` or an `assemblySoftware` item. A term that expansion drops (it has no
  IRI), an IRI with no FHR field in its scope, and a root `@id` are unknown terms. They are
  reported, and the document is invalid; a reader may offer to report them as warnings instead,
  but never drops them silently.
- [J5] **Values.**
  - An IRI-valued field (`schema`, `relatedLink`, `assemblyProtocol`, a taxon or author `uri`,
    an accession `url`, a software `uri`) accepts `{"@id": ...}` or a string value. A value
    without an accepted link scheme is kept, and reported as [FORMAT.md](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Specification/blob/main/docs/FORMAT.md) R14 in FAIR-bioHeaders-Specification says.
  - `dateCreated` accepts a value typed `xsd:date` or an untyped string. Any other datatype, on
    any field, is invalid, and so is a language-tagged value.
  - A field that takes one value must have exactly one; two values, for example two `genome`
    names, are invalid.
  - Array fields keep document order; `commandLineOption` comes from its `@list`.
  - An `assemblySoftware` whose only value is a string is the legacy software string.
  - A nested node given only by its `@id`, without properties (the flattened form, where the
    node is described elsewhere), is invalid.
  - Every `@type` is set aside. Keys are output in `fhr.json` property order.
- [J6] The resulting metadata must validate against `fhr.json`.
- [J7] **Writing.** A writer emits the document described in
  [What the document contains](#what-the-document-contains), serialised as JSON with two-space
  indentation, non-ASCII characters unescaped and a final newline. For the JSON examples the
  result is byte-identical to `examples/*.fhr.jsonld`. The context makes every IRI-valued
  field an IRI, so a writer refuses a record in which such a field holds a value without an
  accepted link scheme ([FORMAT.md](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Specification/blob/main/docs/FORMAT.md) R14 in FAIR-bioHeaders-Specification), such as `javascript:…` or `file:…`,
  rather than write it as a link.
- [J8] **Embedding in HTML.** Inside a `<script type="application/ld+json">` element
  ([Embedding in a web page](#embedding-in-a-web-page)), a writer must write every `<`, `>` and
  `&` in the JSON text as `\u003c`, `\u003e` and `\u0026`, and should write U+2028 and U+2029
  as `\u2028` and `\u2029`. JSON allows these characters only inside strings, where the
  escapes stand for the same characters, so the document reads back unchanged. Unescaped `<`,
  `>` and `&` can break out of or alter an HTML script element, so escaping only `</` (as
  `<\/`) is not enough. HTML character references such as `&lt;` must not be used, because
  script content is not decoded.
