"""Tests for the in-memory catalog controller.

No network and no real datastore: a small fixture catalog exercises the parsing,
the tri-state index status, and the whole-store queries that the node digraph
cannot answer.
"""

import json

import pytest

from dscensor.catalog import SUPPORTED_SCHEMA, CatalogController, CatalogError

FIXTURE = {
    "schema": SUPPORTED_SCHEMA,
    "built_at": "2026-09-08T12:00:00Z",
    "source_commit": "abc123def456",
    "datastore_url": "https://data.legumeinfo.org",
    "stats": {"collections": 4},
    "collections": [
        {
            "path": "Glycine/max/genomes/Wm82.gnm4.4PTR",
            "id": "Wm82.gnm4.4PTR",
            "type": "genomes",
            "genus": "Glycine",
            "species": "max",
            "base_url": "https://data.legumeinfo.org/Glycine/max/genomes/Wm82.gnm4.4PTR",
            "index_status": "known",
            "taxid": 3847,
            "publication_doi": "10.1111/tpj.14500",
            "chromosome_prefix": "Gm",
            "files": [
                {
                    "n": "glyma.Wm82.gnm4.4PTR.genome_main.fna.gz",
                    "i": [".fai"],
                    "description": "Genome assembly",
                }
            ],
        },
        {
            "path": "Glycine/max/genomes/58-161.gnm1.BW8J",
            "id": "58-161.gnm1.BW8J",
            "type": "genomes",
            "genus": "Glycine",
            "species": "max",
            "base_url": "https://data.legumeinfo.org/Glycine/max/genomes/58-161.gnm1.BW8J",
            "index_status": "known",
            "files": [],
        },
        {
            "path": "Glycine/max/annotations/Wm82.gnm4.ann1.T8TQ",
            "id": "Wm82.gnm4.ann1.T8TQ",
            "type": "annotations",
            "genus": "Glycine",
            "species": "max",
            "base_url": "https://data.legumeinfo.org/Glycine/max/annotations/Wm82.gnm4.ann1.T8TQ",
            "index_status": "known",
            "publication_doi": "10.1111/tpj.14500",
            "publication_title": "Three reference-quality genome assemblies",
            "derived_from": ["Wm82.gnm4.4PTR"],
            "files": [{"n": "glyma...protein_primary.faa.gz", "i": [".fai"]}],
        },
        {
            "path": "Glycine/max/qtl/Demo.qtl.X_1990",
            "id": "Demo.qtl.X_1990",
            "type": "qtl",
            "genus": "Glycine",
            "species": "max",
            "base_url": "https://data.legumeinfo.org/Glycine/max/qtl/Demo.qtl.X_1990",
            "index_status": "unknown",
            "publication_doi": "10.1007/bf00226154",
            "files": [],
        },
        {
            "path": "Phaseolus/vulgaris/diversity/G19833.gnm1.div.X",
            "id": "G19833.gnm1.div.X",
            "type": "diversity",
            "genus": "Phaseolus",
            "species": "vulgaris",
            "base_url": "https://data.legumeinfo.org/Phaseolus/vulgaris/diversity/G19833.gnm1.div.X",
            "index_status": "known",
            "files": [],
        },
        {
            "path": "Phaseolus/vulgaris/expression/G19833.gnm1.expr.X",
            "id": "G19833.gnm1.expr.X",
            "type": "expression",
            "genus": "Phaseolus",
            "species": "vulgaris",
            "base_url": "https://data.legumeinfo.org/Phaseolus/vulgaris/expression/G19833.gnm1.expr.X",
            "index_status": "known",
            "files": [],
        },
    ],
}


@pytest.fixture
def catalog_file(tmp_path):
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(FIXTURE), encoding="UTF-8")
    return str(path)


@pytest.fixture
def catalog(catalog_file):
    return CatalogController(catalog_file)


# --- loading -----------------------------------------------------------------
def test_no_catalog_is_a_valid_state():
    """The catalog is optional; the node endpoints must work without one."""
    empty = CatalogController()
    assert empty.loaded is False
    assert empty.provenance()["loaded"] is False


def test_loads_and_indexes(catalog):
    assert catalog.loaded is True
    assert len(catalog.collections) == 6
    assert catalog.get_collection("Glycine/max/genomes/Wm82.gnm4.4PTR")["taxid"] == 3847


def test_unsupported_schema_is_refused(tmp_path):
    """Fields move between versions; guessing at an unknown schema is worse than
    refusing, because the failure would be silent and downstream."""
    path = tmp_path / "future.json"
    path.write_text(json.dumps({"schema": 99, "collections": []}), encoding="UTF-8")
    with pytest.raises(CatalogError, match="schema"):
        CatalogController(str(path))


def test_missing_file_raises_catalog_error(tmp_path):
    with pytest.raises(CatalogError, match="no catalog"):
        CatalogController(str(tmp_path / "absent.json"))


def test_provenance_carries_the_build_stamp(catalog):
    prov = catalog.provenance()
    assert prov["source_commit"] == "abc123def456"
    assert prov["built_at"] == "2026-09-08T12:00:00Z"


# --- whole-store queries -----------------------------------------------------
def test_species_with_requires_every_type(catalog):
    """The co-availability question crawling cannot answer."""
    both = catalog.species_with(["diversity", "expression"])
    assert [(s["genus"], s["species"]) for s in both] == [("Phaseolus", "vulgaris")]
    assert catalog.species_with(["diversity", "gwas"]) == []


def test_list_types_counts_by_scope(catalog):
    assert catalog.list_types(genus="Glycine") == {
        "annotations": 1,
        "genomes": 2,
        "qtl": 1,
    }


def test_assemblies_list_without_metrics_and_say_so(catalog):
    """Ranking is deferred with the assembly metrics (see the NOTE in catalog.py).

    The important property while deferred is honesty: the rows must not carry
    metric keys they cannot fill, and `assemblies_are_ranked()` must report False
    so a caller never presents catalog order as a quality ordering.
    """
    rows = catalog.rank_assemblies(genus="Glycine", species="max")
    assert {r["id"] for r in rows} == {"Wm82.gnm4.4PTR", "58-161.gnm1.BW8J"}
    assert all("busco_complete_pct" not in r for r in rows)
    assert all("contig_n50" not in r for r in rows)
    assert catalog.assemblies_are_ranked() is False


def test_lineage_walks_parents_and_collects_dois(catalog):
    result = catalog.lineage("Wm82.gnm4.ann1.T8TQ")
    assert result["found"] is True
    assert [c["id"] for c in result["chain"]] == [
        "Wm82.gnm4.ann1.T8TQ",
        "Wm82.gnm4.4PTR",
    ]
    # the annotation and its genome share a DOI; the bundle must dedupe
    assert result["dois"] == ["10.1111/tpj.14500"]


def test_lineage_reports_a_miss_rather_than_an_empty_chain(catalog):
    assert catalog.lineage("NoSuchThing")["found"] is False


def test_filters_compose(catalog):
    assert len(catalog.list_collections(genus="Glycine")) == 4
    assert (
        len(catalog.list_collections(genus="Glycine", collection_type="genomes")) == 2
    )
    assert len(catalog.list_collections(has_doi=True)) == 3
    assert len(catalog.list_collections(indexed_only=True)) == 2


# --- the tri-state that must not collapse ------------------------------------
def test_unknown_index_status_is_distinguished_from_no_indexes(catalog):
    """A collection with no CHECKSUM has an empty file list, but that says
    nothing about whether indexes exist. Reporting it as 'no indexes' would mark
    streamable data unreadable."""
    rows = {r["path"]: r for r in catalog.indexed_files(genus="Glycine")}
    assert rows["Glycine/max/qtl/Demo.qtl.X_1990"]["index_status"] == "unknown"
    assert rows["Glycine/max/qtl/Demo.qtl.X_1990"]["files"] == []
    assert "58-161" not in " ".join(rows)  # known + no indexed files -> omitted


def test_indexed_files_build_absolute_urls(catalog):
    rows = catalog.indexed_files(genus="Glycine", collection_type="genomes")
    entry = rows[0]["files"][0]
    assert entry["url"].startswith("https://data.legumeinfo.org/Glycine/max/genomes/")
    assert entry["indexes"] == [".fai"]


# --- pairwise data counts for both of its species ------------------------------
# A synteny or alignment file is stored once, under one of its two genomes. These
# tests pin down that species_with counts it for both species, and that list_types
# still counts only what is filed under a species (it must agree with a listing by
# type). Both directions have regressed before in clients of this catalog.
def _with_pairs(tmp_path, pairs, taxa=None):
    doc = json.loads(json.dumps(FIXTURE))
    doc["pairwise"] = pairs
    doc["taxa"] = taxa if taxa is not None else {
        "Glycine/max": {"abbrev": "glyma"},
        "Phaseolus/vulgaris": {"abbrev": "phavu"},
        "Medicago/truncatula": {"abbrev": "medtr"},
    }
    doc["collections"].append({
        "path": "Glycine/max/synteny/Wm82.gnm2.syn.HXNY", "id": "Wm82.gnm2.syn.HXNY",
        "type": "synteny", "genus": "Glycine", "species": "max",
        "base_url": "https://data.legumeinfo.org/Glycine/max/synteny/Wm82.gnm2.syn.HXNY",
        "index_status": "known", "files": []})
    doc["collections"].append({
        "path": "Medicago/truncatula/genomes/A17_HM341.gnm4.YTTR",
        "id": "A17_HM341.gnm4.YTTR", "type": "genomes", "genus": "Medicago",
        "species": "truncatula", "scientific_name_abbrev": "medtr",
        "base_url": "https://data.legumeinfo.org/Medicago/truncatula/genomes/A17_HM341.gnm4.YTTR",
        "index_status": "known", "files": []})
    path = tmp_path / "paired.json"
    path.write_text(json.dumps(doc), encoding="UTF-8")
    return CatalogController(str(path))


SYNTENY_UNDER_SOYBEAN = [
    {"a": "glyma.Wm82.gnm2", "b": "medtr.A17_HM341.gnm4", "kind": "synteny"},
    {"a": "glyma.Wm82.gnm2", "b": "phavu.G19833.gnm1", "kind": "synteny"},
]


def _names(rows):
    return [(r["genus"], r["species"]) for r in rows]


def test_species_with_counts_a_pair_for_the_species_it_is_not_filed_under(tmp_path):
    """Medicago owns no synteny collection: its pairs are filed under soybean."""
    catalog = _with_pairs(tmp_path, SYNTENY_UNDER_SOYBEAN)
    assert _names(catalog.species_with(["synteny"])) == [
        ("Glycine", "max"), ("Medicago", "truncatula"), ("Phaseolus", "vulgaris")]


def test_species_with_combines_pairwise_and_owned_types(tmp_path):
    """Every named type is still required: the bean has expression and takes part in
    synteny; soybean owns synteny but holds no expression collection here."""
    catalog = _with_pairs(tmp_path, SYNTENY_UNDER_SOYBEAN)
    assert _names(catalog.species_with(["synteny", "expression"])) == [
        ("Phaseolus", "vulgaris")]
    row = catalog.species_with(["synteny", "expression"])[0]
    assert "synteny" in row["types"] and "expression" in row["types"]


def test_an_alignment_pair_counts_as_genome_alignments(tmp_path):
    catalog = _with_pairs(tmp_path, [
        {"a": "glyma.Wm82.gnm4", "b": "medtr.A17_HM341.gnm4", "kind": "alignment"}])
    assert _names(catalog.species_with(["genome_alignments"])) == [
        ("Glycine", "max"), ("Medicago", "truncatula")]
    # an alignment is not synteny: only the soybean synteny collection answers
    assert _names(catalog.species_with(["synteny"])) == [("Glycine", "max")]


def test_species_found_through_collection_abbreviations_without_a_taxa_table(tmp_path):
    """Medicago's abbreviation is on its genome collection; no taxa entry is needed."""
    catalog = _with_pairs(tmp_path, SYNTENY_UNDER_SOYBEAN, taxa={})
    assert ("Medicago", "truncatula") in _names(catalog.species_with(["synteny"]))


def test_pairs_naming_no_known_species_or_kind_are_ignored(tmp_path):
    catalog = _with_pairs(tmp_path, [
        {"a": "zzzzz.X1.gnm1", "b": "yyyyy.X2.gnm1", "kind": "synteny"},
        {"a": "glyma.Wm82.gnm2", "b": "medtr.A17_HM341.gnm4", "kind": "mystery"},
        {"kind": "synteny"}])
    assert _names(catalog.species_with(["synteny"])) == [("Glycine", "max")]


def test_list_types_still_counts_only_collections_filed_under_the_species(tmp_path):
    """Participation must not leak into list_types: its counts must match a listing by
    type, and Medicago has no synteny collection to list."""
    catalog = _with_pairs(tmp_path, SYNTENY_UNDER_SOYBEAN)
    assert catalog.list_types(genus="Medicago", species="truncatula") == {"genomes": 1}
    assert catalog.list_types(genus="Glycine")["synteny"] == 1
