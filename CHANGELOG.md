# Changelog

## Unreleased

- **FHP JSON-LD: integers outside the finite binary64 range are exact (FORMAT.md R13).**
  This applies the shared canonical JSON-LD rule (FAIR-bioHeaders-Specification PR #320,
  J1) to the FHP form. The reference writer in `scripts/make_jsonld.py` writes such an
  integer as the typed literal
  `{"@value": "<digits>", "@type": "http://www.w3.org/2001/XMLSchema#integer"}`, and the
  canonical FHP reader accepts that exact spelling and restores the integer. Any other
  spelling stays non-canonical, and a bare JSON number is still read.
  `docs/JSONLD.md` (FHP section) states the rule. The new round-trip fixture
  `tests/fixtures/fhp/jsonld/huge-integer/` is generated and checked by
  `make_jsonld.py --fhp`, and `tests/test_fhp_jsonld.py::HugeIntegerTests` covers it. A
  second fixture, `huge-integer-5000/`, holds a 5,000-digit integer: `make_jsonld.py` reads
  FHP JSON records with an exact integer parser (`load_fhp_json`, `json.loads` with a
  `decimal` `parse_int`), so generation and `--check` read it from disk at Python's
  default 4,300-digit limit, which is never changed (`OnDiskLongIntegerTests`).
  **Compatibility and versioning:** this is an additive binding change. Every document
  that was canonical stays canonical with the same meaning. Writer output changes only for
  records with such an integer, which a JSON-LD processor could not expand before. A reader
  that predates the rule rejects the typed literal and never misreads it. No contract
  changes: `fhp.json` (FHP `1.2`), its `schemaVersion`, the FHP context and the
  vocabulary are byte-identical, so no new contract version or context URL is assigned.
  The frozen FHR copies in this tree keep their pre-R13 behavior. The toolkit's FHP
  writer and reader follow in a dependent FAIR-bioHeaders-Tools-Python PR.

- **PEFF study pins are checked before anything runs; drift-check defaults are
  safe.** `studies/peff/run.py` now takes the downloaded validator archive,
  checks its size and SHA-256 against `sources.json` before extracting it itself,
  checks the extracted `validatePEFF` and `PSI-MOD.obo` digests, requires the
  pinned Perl `JSON` 4.11 module, and refuses a Comet binary that is not inside a
  clean checkout of the pinned commit (`--comet-sha256` can pin one build). The
  README recipe uses a private directory instead of `/tmp`, a portable
  `sha256sum`/`shasum` check, `pip --require-hashes` with the new
  `studies/peff/requirements.txt`, and a digest-checked JSON 4.11 tarball; the
  docs note that the Comet column shows payload survival and cannot distinguish
  placements. `scripts/check_schema_drift.py` with no arguments now checks the
  FHP pair CI gates, and `--update` refuses to rewrite the frozen FHR and FHGFF3
  baselines (#36). AGENTS.md ports the shared "real-data cases" paragraph
  (FAIR-bioHeaders-Specification e11a9bf) and restores the required-fields
  sentence in a form true for this tree.

- **Full-package resync to shared v0.6.0; toolkit pin 0.12.0.** `provenance.json`
  `source` is now the shared v0.6.0 release commit `0ae18b00` (tag `v0.6.0`),
  closing the re-pin task #31 left open: `docs/FHP.md` (FHP `1.2`, the corrected
  F-01 bullet), `docs/SCHEMA-VERSIONS.md` (the v0.6.0 row, the dotted-version rule
  and V7), the shared `examples/fhp/` copies (FHP `1.2`) and every `fhp-fasta`
  vector are the v0.6.0 release bytes. Only the plain `schemas/shared.yaml` (read
  by the frozen FHGFF3 generation) and the immutable `fhp-v0.5.0.json` release pin
  keep a per-entry override to v0.5.0; the `e1e5998` companion pin retired. The
  five `fhp-fasta-busco-lineage-*` vectors joined the FHP-owned package with the
  shared `converterResults` expectation, which `scripts/check_conformance.py` now
  honours, and V7 joined its rule list; the package is 82 vectors. CI installs
  `fair-bioheaders[jsonld]==0.12.0` (its `fhp-1.2.json` is byte-identical to
  `fhp.json`) instead of 0.9.0, the `shared-conformance` job therefore runs the
  family manifest at v0.6.0, and the released toolkit now also validates
  `examples/fhp/dmel-chr4/`. `scripts/check_shared_parity.py --upstream` checks
  that `source.tag` resolves to `source.commit`, and its tests read the pin
  instead of restating `v0.5.0`. The FHP JSON-LD and microdata example fixtures
  were regenerated for FHP `1.2`; the test-only microdata reader gained v0.4.2,
  and `docs/FHP-MICRODATA.md` lists the releases it carries and the shared M5
  `x-` rejection. No contract changes.

- Document FHP/PEFF scope, a conditional crosswalk with information loss, and
  pinned placement experiments for #20. Synthetic payload-preserving fixtures
  distinguish reader acceptance from PEFF validity; no contract changes.

- **Reference form (#31 item 5, maintainer ruling 2026-11-16): the FHR review
  baseline no longer cites a floating branch on the legacy development
  repository.** `.github/schema-baseline.json` carried
  `$id: https://raw.githubusercontent.com/FAIR-bioHeaders/FHR-Specification/main/fhr.json`.
  Measured 2026-11-16, that URL answers 200 with the **current** released
  contract — FHR 2.1, 10,295 bytes, sha256 `694ab5afaf8c3743…`, byte-identical
  to `FAIR-bioHeaders-Specification` `v0.6.0` and `main` — while this baseline
  snapshots **FHR 1** (7,112 bytes, sha256 `e3d3843e1a1646e1…`, equal to `fhr.json`
  here and to the shared tree at tags v0.3.0 and v0.3.1). So the defect was the
  reference form *and* a document mismatch, not a wrong contract version. The
  field now reads `https://w3id.org/fair-bioheaders/fhr/v0.3.1`: the publication
  authority, an immutable tag, and — verified by following the alias (302 →
  `v0.3.1/fhr.json` → 200, digest match; control `…/fhr/v9.9.9` 302s too and only
  fails at the end of its chain, so a 302 alone is not evidence) — the bytes this
  snapshot actually holds. Pointing it at the *current* release instead would have
  asserted an identity whose bytes differ, which #241 forbids in the other
  direction. The w3id form was chosen over the tag-anchored raw URL because
  nothing in this tree dereferences an `$id` (all `$ref`s internal; every
  validator is built from locally read bytes without a resolver; the Python under
  `scripts/` and `tests/` imports no HTTP client — urllib, requests, httpx,
  socket: no matches; and selection rules V1–V6 match strings rather than
  fetching) and `docs/SCHEMA-VERSIONS.md` tells writers to pin exactly these bytes
  with `https://w3id.org/fair-bioheaders/fhr/v0.3.1` (`[V3]` ≡ `[V2]`; the same
  document fixes the tag choice: "v0.3.0 and v0.3.1 publish the same FHR schema;
  v0.3.1 is named as the later release").
  `.github/schema-baseline-refs.json` records the old→new value, the tag→commit
  resolutions (`v0.3.1` → `378b534dda9c1d759f25b4b32287172402492233`,
  `v0.6.0` → `0ae18b00ee4bd71ab2dc28bae706b0f9d195076b`), the measured release
  line, the cross-repository sweep and the follow-up list;
  `tests/test_schema_baseline_refs.py` (14 tests) guards it. No schema content,
  contract version or released byte changed: `fhp.json` remains byte-identical to
  the released `v0.6.0` contract (24,681 bytes, `92a0b3cbcfe69939…`) and `fhr.json`
  keeps its immutable upstream `$id`, which is why the retired FHR drift pair now
  reports exactly one intentional pointer, `/$id` (the CI gate runs the FHP pair,
  unchanged and green). FHT and FHGM are untouched and remain drafts (rule V7).

- **Contract re-sync (#31): this tree now carries the FHP 1.2 line, released in
  FAIR-bioHeaders-Specification v0.6.0.** FHP `1.2` is the dotted BUSCO dataset
  versions change (FAIR-bioHeaders-Specification#170): `Completeness.lineageDataset`
  admits dot-separated numeric version components (`enterobacterales_odb12.2`),
  and records that state `schemaVersion` `"1.0"` or `"1.1"` keep the
  single-integer suffix they were validated with, so every older record keeps its
  exact outcome. The release is additive; no field, requiredness or meaning
  changes and no new version is created here. Previously `fhp.json` and
  `fhp_linkml.yml` capped `schemaVersion` at `1.1` — uniformly, model and
  generated copy, which is why the self-consistency gates passed — and this
  repository therefore rejected the contract it owns and could not validate the
  #30 chr4 fixture through its own gates.
  The remedy advanced the model, not the artifact: `fhp_linkml.yml` carries the
  v0.6.0 model bytes (schemaVersion enum with `1.2` and the released
  description), the `Completeness` delta arrives as a new vendored
  `schemas/shared-v0.6.yaml` snapshot reached by a second machine-checkable
  import-retarget (the plain `schemas/shared.yaml` stays at v0.5.0 because the
  frozen FHGFF3 1.0 compatibility copy is generated from it — Q2),
  `schemas/versions.json` is the v0.6.0 registry, and
  `json-schema-generator.py` gains the shared v0.6.0 generator's #170
  version-gated lineage rules on the FHP path. `fhp.json` was regenerated
  (`python json-schema-generator.py --type fhp --output fhp.json`, one command)
  and is **byte-identical to the released
  `FAIR-bioHeaders-Specification` `v0.6.0/fhp.json`**
  (sha256 `92a0b3cbcfe69939ebfaac69f0c5958ce426c005873efe8d3e3eb0fc0dab6de5`,
  `cmp` against the tag's bytes silent): the updated model, shared snapshot and
  generator rules now reproduce the released contract exactly.
  `provenance.json` re-pins the contract chain — `fhp.json`, `fhp_linkml.yml`,
  `schemas/shared-v0.6.yaml`, `schemas/versions.json` — and the new immutable
  `tests/fixtures/releases/fhp-v0.6.0.json` release pin to the shared v0.6.0
  release commit `0ae18b00ee4bd71ab2dc28bae706b0f9d195076b` through per-entry
  `commit` overrides that `scripts/make_provenance.py` reproduces exactly (the
  shared-parity workflow's regeneration step still passes); other copied paths
  retain their existing package or companion pins, and the pinned/legacy FHR and
  FHGFF3 fixtures retain their historical revisions. `fhpContract` records FHP
  `1.2` at v0.6.0. The regression guard against a
  reopened lag is `tests/test_fhp_jsonld.py::ReleasedContractTests`: the working
  `fhp.json` must equal the release pin's bytes with the v0.6.0 digest, the
  pin's provenance entry must name the v0.6.0 commit, and
  `scripts/check_shared_parity.py --upstream` (CI) verifies that pin against the
  shared repository's tag bytes.
  Tests: the enum rejection of `"1.2"` became an acceptance, `"1.3"` is the new
  unreleased-minor rejection, new cases cover the version-gated dotted-lineage
  rule and the immutable-release fixture chain, `tests/fhp_microdata.py` gains
  the `v0.6.0` release, and `tests/test_dmel_chr4_fixture.py` now validates the
  chr4 FHP header against the working contract — the #29 fixture passes this
  repository's own gates (measured: `Ran 13 tests ... OK`, 0 schema errors).
  Conformance is unchanged at 77 vectors (45 `fasta`, 32 `fhp-fasta`) with
  identical bytes; `check_linkml`, `check_schema_drift`, `check_shared_parity`,
  `check_conformance --schema` and the `fair-bioheaders` 0.9.0 converter lane
  pass before and after. The FHP JSON-LD vocabulary picks up the two released
  `Completeness` descriptions through `make_jsonld.py` regeneration; the context
  and example serializations are byte-unchanged.

- Add the first real-data FHP example pair, `examples/fhp/dmel-chr4/`
  ([#29](https://github.com/FAIR-bioHeaders/FHP-Specification/issues/29)): the
  chromosome 4 record (`NC_004353.4`, 1,348,131 bases) of *Drosophila
  melanogaster* `GCF_000001215.4` "Release 6 plus ISO1 MT" as an FHR 2.1 parent,
  and the 298 protein records that this delivery's `genomic.gff` places on that
  molecule as an FHP 1.2 child citing the parent's computed checksum through
  `derivedFrom` (`translatedFrom`). Both headers were written by the released
  `fair-bioheaders` 0.11.0 (`bioheaders combine`) against the released v0.6.0
  contracts; no checksum was written by hand. `README.md` in that directory
  records the NCBI probes, the SHA-256 of every source file used, the selection
  rule with its measured count, the masking measurement (374,633 of 1,331,131
  ACGT characters lower case; 17,000 `N` equal to the one spanned gap NCBI
  reports), the `verify`/`verify-links` output and an independent standard-library
  re-derivation of the checksums, including the false-provenance control where a
  valid parent digest for a different file still verifies but fails
  `verify-links`. `derive_chr4.py` reproduces the sequence inputs from the
  delivery, `tests/test_dmel_chr4_fixture.py` keeps the pair honest in CI, and
  `provenance.json` classifies the directory as FHP-owned.
  This is an example, not a conformance vector: `conformance/` and its manifest
  are unchanged (77 vectors before and after), the sequence bytes are the NCBI
  delivery and are not relicensed, and the fixture is a pilot/teaching artifact —
  a production protein set links the whole-assembly FHR, not a single-chromosome
  subset. Because this tree's pinned contracts are still FHP 1.1 and the frozen
  FHR 1.0 copy (shared v0.5.0), the repository's own example gate cannot validate
  a 1.2/2.1 header yet; the fixture therefore lives in a subdirectory that
  `scripts/validate_examples.py` does not read, and `.gitattributes` now keeps
  `examples/fhp/**` byte-exact. Closing that gap is the recorded resync, not an
  edit to a digest-pinned copy. (Superseded in part by #31 above: the FHP side
  is since validated by this repository's own gates; the FHR side still is not,
  the local `fhr.json` remaining the frozen FHR 1.0 compatibility copy.)

- Bring the JSON-LD hardening of FAIR-bioHeaders-Specification v0.4.2 into
  docs/JSONLD.md: J3 accepts only the FHR JSON-LD context (and no `@nest`), J5/J7
  follow the link-scheme rule R14 of the canonical FORMAT.md, and new rule J8 escapes
  `<`, `>` and `&` in JSON-LD embedded in HTML script elements. The conformance
  manifest gains the J8 rule summary; no vectors change.

- Record that the toolkit implementation of the FHP JSON-LD and HTML microdata
  contracts is in [FAIR-bioHeaders-Tools#98](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Tools/pull/98)
  for [FAIR-bioHeaders-Tools#58](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Tools/issues/58);
  it ships in the first toolkit release that includes that change. The contracts in this
  repository are unchanged, and released toolkits still refuse both formats until then.

- **Draft/proposal.** Specify the FHP HTML microdata binding (#5, feature 006
  follow-up F-02). `docs/FHP-MICRODATA.md` defines the FHP item scope and itemtype
  (the raw-main `fhp.json` URL), fixed-version schema selection, and a binding for
  every FHP field on top of the shared rules M1 to M4 and R9 in
  `docs/MICRODATA.md`: nested `source` and `derivedFrom`, ordered author and
  software arrays, single `sequenceStats` and `completeness` objects, zero and
  `false` versus absence, escaped Unicode and text, and the repeated-scalar rule.
  It states that schema/structural validity is not file-backed checksum or parent
  verification. New standalone examples `examples/fhp/minimal-predicted.microdata.fhp.html`
  and `examples/fhp/rich-microdata.microdata.fhp.html` pair with their canonical
  records (`rich-microdata.fhp.json` is new), with negative fixtures for the wrong
  itemtype, an unsupported version, malformed nesting, a repeated scalar and
  script-only content. A **test-only** reader and writer in `tests/fhp_microdata.py`
  (standard library `html.parser`) and `tests/test_fhp_microdata.py` extract the
  fixtures back to the canonical records and reject the negatives. This is a
  proposal for review and publication through FAIR-bioHeaders-Specification; the
  runtime reader and writer remain toolkit work (FAIR-bioHeaders-Tools#58), and the
  website consumer (fair-bioheaders.github.io#21) and family builder (#15) are
  coordinated, not shipped. FHP HTML microdata output is still unsupported.
- **Draft/proposal**: add a **released-contract** JSON-LD context and vocabulary for
  FHP (issue #4, follow-up F-01 of specs/006-protein-header). The context and fixtures
  describe **FHP 1.0**, the released contract in FAIR-bioHeaders-Specification
  v0.4.0: the string `schemaVersion` `"1.0"` and the optional author `nameType`.
  - `jsonld/fhp.context.jsonld` maps every FHP property to a term. Shared fields keep
    their shared IRIs; FHP-specific fields (`proteome`, `sourceType`, `source`,
    `derivedFrom`, `geneticCode`, `isoformPolicy`, `predictionSoftware`,
    `predictionProtocol`, `sequenceStats`, `completeness` and their objects) get
    clearly marked FHP additions. Order-sensitive arrays
    (`metadataAuthor`, `source`, `derivedFrom`, `predictionSoftware`) use `@list`.
  - `jsonld/fhp.terms.ttl` and `jsonld/fhp.terms.jsonld` define only the terms the
    pinned shared vocabulary does not publish. The provenance header separates
    reused published terms, inherited core terms (`schemas/core-v0.4.yaml`), inherited
    family terms (`schemas/shared.yaml`) and FHP-owned additions, so
    `fhr:DerivedFrom`, `fhr:derivedFrom`, `fhr:headerType` and `fhr:relationship` are
    not presented as FHP-owned. The pin is the **actual v0.4.0 release**:
    commit `84c2f90ab0e97c81d8afbf33eafe80ebade7a009`, `jsonld/terms.ttl` SHA-256
    `0c641879818a1ce02ed10348b344cb11c37fd86c8a120a9f9bfe8e618d32042c`; the release
    bytes are copied under `tests/fixtures/fhp/v0.4.0/` and the reused meanings
    (`fhr:Agent`, `fhr:schemaVersion`, `fhr:nameType`) are audited by tests.
  - `examples/fhp/*.fhp.jsonld` are the canonical form of the released FHP 1.0
    examples (w3id schema URL, `"1.0"`, `nameType` where supplied).

  FHP now imports a pinned snapshot of the v0.4 core,
  `schemas/core-v0.4.yaml`; `fhp.json`, the FHP examples, the FHP conformance
  vectors and the FHP drift baseline are regenerated from the released contract, and
  a new `fhp-fasta-author-bad-name-type` vector covers `nameType` rejection. **FHR
  and FHGFF3 are unchanged**: `fhr.json`, `fhgff3.json`, their models, examples and
  vectors keep the v0.3 core and are byte-identical, and the FHR context and
  vocabulary are untouched.

  `scripts/make_jsonld.py` gains FHP generation (the FHR code paths and outputs are
  unchanged; `--check` covers the new files), and the reference FHP writer/canonical
  reader. The writer types inlined objects recursively, so
  `derivedFrom[].accessionID` gets the same `PropertyValue` class as the root
  `accessionID`, while array order and absent optional children are preserved, and a
  supplied `nameType` selects the author `@type` (a supplied DataCite `nameType` wins
  over the identifier). The reader validates the expected nested `@type` instead of
  stripping any type. `tests/test_fhp_jsonld.py` checks typed round trips against the
  pinned released `fhp.json`, ordered authors, nested `source`/`derivedFrom`, a
  parent-accession `derivedFrom[].accessionID` case in both the writer and the PyLD
  processor round trip, scalar types (including the string `"1.0"`), absent optional
  fields, unknown-context and unsupported-`@version` rejection, wrong nested types,
  offline operation and the vocabulary ownership split. `docs/FHP.md` states the
  released contract; `docs/JSONLD.md` heads its FHP section "(draft)", which refers to
  the JSON-LD context and not to the contract. Both state the pin, the vocabulary
  ownership split, that the runtime reader/writer is coordinated with
  FAIR-bioHeaders-Tools#58, and that canonical JSON-LD is loss-preserving while the
  schema.org export is one-way. The FHP contract line at this point was 1.0 (this tree
  now carries the 1.2 line, see the v0.6.0 entry above); publication of the context
  and terms is coordinated through FAIR-bioHeaders-Specification#107. No toolkit
  support or adoption is claimed.
- Rename the repository from `FHR-Specification` to `FAIR-bioHeaders-Specification`
  (#108). It holds the released specifications for every header type; each type is
  developed in its own repository (a new `FHR-Specification` for FHR). Links and
  generated text use the new name. The FHP and FHGFF3 schemas accept raw GitHub
  schema URLs under either name, and the JSON-LD context URL under either name is a
  known context. Raw URLs under the old name remain supported aliases that serve the
  same files; schema URLs inside existing examples and vectors are unchanged.
- Add a one-way schema.org export profile (feature 013, #56, from David Molik's
  2026-10-14 proposals). It is separate from the canonical JSON-LD, which does
  not change, and an export document cannot be read back.
  `docs/SCHEMAORG-EXPORT.md` gives rules X1 to X9:
  - the metadata record is a `CreativeWork` `about` the assembly, with the
    metadata authors and schema;
  - `funding` is a `Grant` whose description is the unchanged text;
  - numeric statistics are `Observation` nodes about the assembly, with the FHR
    metric term and a Units Ontology unit, and no observation date;
  - `assemblySoftware` is the `instrument` of a `CreateAction` whose result is
    the assembly; the protocol is a `HowTo` only when the export context says so;
  - a strict DOI is a `ScholarlyArticle` via `subjectOf`;
  - `seqcol_id` is a `PropertyValue` identifier labelled "GA4GH refget sequence
    collection".

  Nothing is invented: no funders, dates, resolver URLs or identity claims.
  `mappings/fhr-schemaorg-export.yml` places every field. The reference exporter
  `to_export` (`scripts/make_jsonld.py`) writes `examples/example.fhr.export.jsonld`
  and one fixture per proposal (`tests/fixtures/schemaorg-export/`).
  `tests/test_schemaorg_export.py` checks every schema.org term's domain and
  range against the pinned v30.1 subset, which gains the export terms. The
  canonical vocabulary gains `fhr:seqcol_id rdfs:subPropertyOf schema:identifier`
  (LinkML `broad_mappings`; no validation change). `check_release.py` also
  compares the export fixtures with the toolkit.
- Update current maintainer contacts to `molik@fhref.org` and `wright@fhref.org` and project Pages links to `https://fhref.org`. Citation/package metadata and private reporting routes are checked; runtime behavior and historical notices are unchanged.

- Add a **draft** FAIR header for GFF3 annotations, FHGFF3 (spec 007, #48, the
  FHGFF3 part of #50). **FHR and FHP are unchanged**: `fhr.json`, `fhp.json`, the
  core and every existing vector are byte-identical. The new files are:
  - `fhgff3_linkml.yml`, which imports the core, and `fhgff3.json`, generated from it
    (`json-schema-generator.py --type fhgff3`), with its own review baseline;
  - the required `annotation` field and a required genome link. The link is a
    `derivedFrom` item that `annotates` an FHR genome by checksum, or a
    `genomeReference` (assembly accession plus SeqCol digest), or both, with the
    checksum authoritative. The generator adds this rule, and the rule that at most
    one item `annotates` an FHR parent, to the schema;
  - the optional `source`, `annotationSoftware`, `annotationProtocol`, `soVersion`,
    `featureCounts` and BUSCO `completeness` fields.

  `schemas/shared.yaml` takes FHP's software, source and completeness objects, so
  both types share them. `docs/FHGFF3.md` gives the placement rule (after
  `##gff-version 3`, ending at the first feature or `##FASTA`), the fields, the
  native-directive cross-check (warnings only) and rules G1–G3. `examples/fhgff3/`
  has checksum- and reference-linked, embedded-FASTA, plain, invalid and
  stale-parent examples. Twenty-five `fhgff3` conformance vectors cover R1–R10 on
  GFF3 and G1–G3. `check_conformance.py --converter` reports FHGFF3 as unsupported
  for converters without `fhr-gff3-validate` (unless `--require-format fhgff3` is
  given). JSON-LD and microdata for FHGFF3 are follow-ups. FHGFF3 is not released.
- Add a **draft** FAIR header for protein FASTA, FHP (spec 006, #47, the FHP part of
  #50). **FHR is unchanged**: `fhr.json`, `fhr_linkml.yml`, the core and every FHR
  vector are untouched. The new files are:
  - `fhp_linkml.yml`, which imports the shared core, and the JSON Schema `fhp.json`
    generated from it (`json-schema-generator.py --type fhp`), with its own review
    baseline;
  - the required `proteome` and `sourceType` (`predicted | database | mixed`, by
    origin) fields;
  - the optional `derivedFrom`, `source` (non-FAIR-bioHeaders sources such as a
    UniProt release), `geneticCode`, `isoformPolicy`, `predictionSoftware`,
    `predictionProtocol`, `sequenceStats` and BUSCO `completeness` fields.
  `docs/FHP.md` gives the fields and rules P1–P2, and `examples/fhp/` has
  predicted, database and mixed examples. Twenty-three `fhp-fasta` conformance
  vectors cover R1–R10 on amino-acid FASTA (stops, U, O, B, Z, J, X, lower case,
  gaps) and P1–P2. `check_linkml.py` checks both types, and `check_release.py`
  compares the toolkit's FHP schema copy when present. JSON-LD and microdata for
  FHP are follow-ups. FHP is not released.
- Add a JSON-LD form of FHR metadata (feature 011, #56). **No schema change.**
  `jsonld/fhr.context.jsonld` maps every FHR field to schema.org where a term
  fits and otherwise to the FAIR-bioHeaders vocabulary
  `https://w3id.org/fair-bioheaders/terms#` (`jsonld/terms.ttl`,
  `jsonld/terms.jsonld`, `docs/TERMS.md`). All of them are generated by
  `scripts/make_jsonld.py` from LinkML annotations in `schemas/core.yaml` and
  `fhr_linkml.yml`. `docs/JSONLD.md` gives reading rules J1 to J7, the export
  context (Bioschemas `keywords`, `url` and `conformsTo`), author typing from
  ORCID or ROR, and what converting to RDF loses.
  `mappings/fhr-jsonld-dcmi.yml` maps every field to Dublin Core (DCMI Terms),
  with a summary in `docs/MAPPINGS.md`. The conformance suite gains 23 JSON-LD
  vectors, 11 of them for rules J3 to J5 (other forms, read by JSON-LD
  expansion with bundled contexts only: expanded, schema.org `@vocab`, one-node
  `@graph`, IRIs as strings, and the invalid unknown-term, remote-context,
  two-node, two-value, flattened, `xsd:dateTime` and root-`@id` cases). A GitHub Pages site (`scripts/build_pages.py`,
  `.github/workflows/jsonld-pages.yml`) serves the context and vocabulary with
  JSON-LD and Turtle media types. The context also defines every node type at
  the root, so JSON-LD 1.0 tools such as validator.schema.org recognise them;
  w3id redirects for the vocabulary namespace and
  release contexts are prepared for perma-id/w3id.org.

- Add the FAIR header guideline `docs/FAIR_HEADER_GUIDELINE.md` (feature 010,
  US3). **Guidance only; no schema change**: `fhr.json`, `schemas/core.yaml`
  and `fhr_linkml.yml` are untouched. It has 8 items (identify the file;
  describe it; declare format and convention; identifiers not labels; derived
  from; provenance; licence; where to get the data), each mapped to the RDA FAIR
  Data Maturity Model indicators and FAIR principles, with examples in at least
  two file types taken from the 34-file provider survey where they exist. Core
  field names are suggested as keys only where a format has no native key. The
  10 indicators that cannot apply to a header are listed with repository-level
  actions. RDA text is used under CC BY 4.0 with attribution
  (doi:10.15497/rda00050). `tests/test_assessment_guideline.py` checks the item
  table, and `scripts/check_assessment.py --guideline` compares it with the
  toolkit's rubric. The assessment fixture manifest now targets rubric 1.1.0.
- Document the MPL-2.0 transition for new project contributions from March 2025 onward, preserve historical permissions and third-party notices, and align README and citation licensing. No runtime behavior changes.

- Add HTML microdata conformance vectors (rule R9). Thirteen valid and ten invalid
  `.fhr.html` vectors cover repeated attributes (first wins), `itemtype` and
  `itemprop` token lists, implied end tags, nested unrelated item scopes, value
  attributes on their defining elements only, HTML escaping, non-ASCII text, a
  byte order mark, and typed and untyped values. Valid vectors give the complete
  expected metadata object. docs/MICRODATA.md labels the reading rules M1 to M4
  (item scope, values, `data-fhr-type`, schema validity); the manifest lists them
  beside R1 to R10, and R9 is no longer `notApplicable`.
  `check_conformance.py --converter` runs `fhr-convert in.html out.json` on the
  microdata vectors and compares the JSON with the manifest. Converter 0.3.3
  passes every vector; 0.3.0 fails seven microdata vectors.
- Add a tool-compatibility survey for FHR-headed FASTA, GFA and GFF3 files
  (#40, #49) in `docs/TOOL_COMPATIBILITY.md`, with scripts in
  `scripts/tool_survey/`. htslib faidx and most FASTA indexers reject the
  leading `;~` block; kseq-based tools ignore it; all GFA and GFF3 tools tested
  accept `#~` lines. Concatenated FHR files (invalid under R10) are silently
  misread as sequence by many tools. Also adds a draft, unfiled htslib proposal
  in `docs/proposals/htslib-fasta-comments.md`.
- Split the LinkML model into a shared FAIR-bioHeaders core
  (`schemas/core.yaml`) and the FHR module (`fhr_linkml.yml`), which imports it
  (#43, spec 004). The core holds the slots every header type shares, with
  FHR's current names and constraints. It also adds a provisional `DerivedFrom`
  class and `derivedFrom` slot (`headerType`, `checksum`, optional `seqcol_id`
  and `accessionID`, `relationship`). The relationship values await a decision
  on a PROV-O/RO mapping (#54). FHR does not include `derivedFrom`. `fhr.json`
  is unchanged and the generated schema is still validation-equivalent.
  `json-schema-generator.py` gains `generate_from()` for any schema that
  imports the core. A test generates a toy FHP stub from the core.
- Add FASTA/GFA conformance vectors for header parsing and checksum coverage
  (#34). `conformance/manifest.json` lists the expected outcome for each vector.
  `scripts/make_conformance.py` generates the vectors and computes their
  checksums with the standard library only. `scripts/check_conformance.py`
  checks that the vectors are current, recomputes the checksums, and optionally
  runs the converter over the vectors. CI runs these checks with converter 0.3.3
  from PyPI.
- Label the docs/FORMAT.md checksum and header parsing rules R1 to R10. The labels
  are non-normative and the rule text is unchanged.
- Mark the conformance files `-text` in `.gitattributes` so git never converts
  their line endings.

## v0.3.1 — 2026-10-08 (documentation patch)

- docs/FORMAT.md specifies how FHR header lines are parsed: a single-line checksum
  value on an unquoted root-level key, permitted header characters, byte order
  mark handling, no duplicate keys or YAML anchors/aliases, microdata attribute
  rules, and FHR lines forming the leading header block (FASTA and GFA). These
  match converter 0.3.1 (GHSA-pvq5-772j-fq72).
- Archive the private reporting and conflict/appeal contacts added after the
  v0.3.0 tag, and correct stale release, citation and policy wording.
- Add Spec Kit scaffolding with a draft constitution and draft feature specs.

The schema, examples and schemaVersion 1 are unchanged from v0.3.0.

## v0.3 — 2026-10-07 (from v0.2)

- Add optional structured assembly software, assembly protocol URI, N90, GC-content
  percentage, and supplied refget sequence collection ID. Preserve legacy software names.
- Retain required fields and schemaVersion 1; make ORCID's string type explicit.
- Align LinkML generation with the published contract and add equivalence checks.
- Replace speculative resource mappings with verified partial MIxS/MIGS projections.
- Correct JSON/YAML, FASTA/GFA, and escaped/typed microdata examples.
- Adopt exact-byte SHA-512/256 coverage of metadata and sequence, except the checksum
  line; old MD5/payload-only examples must be regenerated, not relabeled.
- Add CI, explicit schema drift protection, a generated diagram, project guidance,
  and a successor governance proposal. Private conduct/security reporting contacts
  and conflict/appeal routing are documented in CODE_OF_CONDUCT and SECURITY.
- Use verified Chicago bibliography citations with concept DOI links.

Published 2026-10-07 as v0.3.0 (version DOI
[10.5281/zenodo.23224136](https://doi.org/10.5281/zenodo.23224136)). Reusable
Nextflow modules are developed in the separate FHR-Nextflow repository (0.1.0-dev,
not yet released). The governance plan remains a proposal. Reporting-contact
updates on main after the tag are not included in the v0.3.0 archive.
