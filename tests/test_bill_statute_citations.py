"""Port of the oregon-legislature bill-statute-citations chart (oregon-stories#2):
rebuilt here from the published catalog _meta/catalog/measures.yml, never from that
corpus's own viz/bill-statute-citations.html page.

Seams: `session_rows(catalog)` (the per-session figures every bar, KPI and table cell
is read off) and `build()` with the network boundary (`fetch`) served from a committed
excerpt of the real catalog (whole sessions). The excerpt's `expected_sessions` are the
DATA blob of the corpus's own page, so the oracle is the chart being ported, not a
recomputation of this code.
"""
import json
import pathlib

import pytest

from stories import bill_statute_citations as bsc

FX = json.loads((pathlib.Path(__file__).parent / "fixtures" /
                 "bill_statute_citations_excerpt.json").read_text(encoding="utf-8"))


def test_session_rows_reproduce_the_chart_being_ported_for_the_excerpted_sessions():
    rows = {r["key"]: r for r in bsc.session_rows(FX["catalog"])}
    assert rows == FX["expected_sessions"]


def test_sessions_are_listed_newest_first():
    keys = [r["key"] for r in bsc.session_rows(FX["catalog"])]
    assert keys == sorted(keys, reverse=True)


def test_a_session_with_no_measures_is_kept_with_zero_counts_not_dropped():
    rows = {r["key"]: r for r in bsc.session_rows({"2021S1": {"measures": None}})}
    assert rows["2021S1"]["n"] == 0 and rows["2021S1"]["ratio"] is None


def test_the_four_citation_cases_are_counted_exactly_once_each():
    cat = {"2099R1": {"measures": {
        "a": {"candidate_ors_relating_to_full": 2, "candidate_ors_bill_text": 5},
        "b": {"candidate_ors_relating_to_full": 0, "candidate_ors_bill_text": 3},
        "c": {"candidate_ors_relating_to_full": 1, "candidate_ors_bill_text": 0},
        "d": {},
    }}}
    (r,) = bsc.session_rows(cat)
    segs = {s["k"]: s["v"] for s in r["segments"]}
    assert segs == {"neither": 1, "both": 1, "textonly": 1}
    assert r["summary_only"] == 1 and r["n"] == 4
    assert r["cites_text"] == 8 and r["cites_summary"] == 3


def test_kpis_are_read_off_the_first_listed_session():
    rows = bsc.session_rows({"2099R1": {"measures": {
        "a": {"candidate_ors_relating_to_full": 1, "candidate_ors_bill_text": 3},
        "b": {}}}, "2098R1": {"measures": {"c": {}}}})
    kpi = bsc.kpis(rows)
    assert [k["v"] for k in kpi] == ["50%", "50%", "3.0\u00d7"]
    assert kpi[0]["s"] == "2099R1 \u2014 3 citations"


def test_a_session_with_no_summary_citations_shows_a_dash_not_None_for_the_ratio():
    kpi = bsc.kpis(bsc.session_rows({"2099R1": {"measures": {
        "a": {"candidate_ors_bill_text": 2}}}}))
    assert kpi[2]["v"] == "\u2014"


def _fake_fetch(monkeypatch):
    import yaml
    body = yaml.safe_dump(FX["catalog"]).encode()
    monkeypatch.setattr(bsc, "fetch", lambda url, label: body)


def test_build_renders_a_self_contained_page_that_says_candidate_not_amended(monkeypatch):
    _fake_fetch(monkeypatch)
    slug, claim, page = bsc.build()
    assert slug == "bill-statute-citations"
    assert "measures" in claim
    assert FX["expected_note"] in page
    assert "Bills cite far more statutes than they say they do" in page
    assert ("statutes the bill actually references \u2014 and almost never catches one "
            "the text misses.") in page
    assert "amended" not in page.lower().replace("not an amend list", "")
    # no asset the page would fetch at view time
    assert "<script src" not in page and "<link " not in page and "@import" not in page


def test_build_cites_the_catalog_it_read(monkeypatch):
    _fake_fetch(monkeypatch)
    seen = []
    monkeypatch.setattr(bsc, "fetch", lambda url, label: seen.append(url) or
                        __import__("yaml").safe_dump(FX["catalog"]).encode())
    bsc.build()
    assert seen == [f"{bsc.RAW}/oregon-legislature/main/_meta/catalog/measures.yml"]
