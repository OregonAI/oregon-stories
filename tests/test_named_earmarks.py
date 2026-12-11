"""named_earmarks charts only appropriation line items whose bill has an Enrolled
document (oregon-stories#37; `bill_enrolled` from oregon-budget#89, `section_kind` from
oregon-budget#93).

The seam is `build()` with `data_sources.fetch` monkeypatched to a small export.
The fixture is HAND-MADE, not a real excerpt; only the reason strings for each
section_kind are copied from the real export. Expected values are worked by hand
from the rows below, not recomputed.

Charted (enrolled AND section_kind == appropriation): 5 rows, 5 bills, 2 sessions
  hb1 2021r1 1,000,000  hb2 2021r1 250,000 (partly-reconciled)  hb3 2023r1 5,000 (null recipient)
  hb11 2023r1 100,000   hb12 2023r1 20,000        -> nominal 1,375,000, median 100,000
Left out, (a) bill has no Enrolled document (false or field missing), ANY kind: 4 rows
  hb4 7,000,000 (appropriation)  hb5 300 (amends)  hb6 40,000 (field missing)  hb13 800 (limitation)
  -> 4 items, $7,041,100. These are counted only here, never again under (b).
Left out, (b) enrolled bill, section is not an appropriation: 4 rows
  hb7 amends 600,000  hb8 limitation 90,000  hb9 adjustment 12,000  hb10 kind field missing 1,000
  -> 4 items, $703,000.
All-rows counts (13 rows, 13 bills) differ from every charted figure above."""
import html
import json
import re

import stories.named_earmarks as ne

AMENDS = ('the section restates an earlier Act\'s section ("... is amended to read"); '
          'it appropriates nothing new')
ADJUST = ('the section raises or lowers an earlier appropriation or limitation '
          '("is increased by" / "is decreased by"); it is not read as an appropriation')
LIMIT = ("the section establishes expenditure limitations, not an appropriation "
         "(the bill's own words for them are quoted on the bill's page, under this section)")
NO_RECIPIENT = ('the section names no recipient this corpus reads (no "there is '
                'appropriated to <body>" sentence in it)')
REASON = {"amends": AMENDS, "adjustment": ADJUST, "limitation": LIMIT}


def _row(n, session, to, amount, kind="appropriation", status="items-without-stated-total",
         enrolled=True, **extra):
    r = {"bill_id": f"appropriations-{session}-hb{n}", "session": session,
         "appropriated_to": to,
         "appropriated_to_reason": None if to else REASON.get(kind, NO_RECIPIENT),
         "section_kind": kind, "extraction_status": status, "human_reviewed": False,
         "purpose": f"purpose of hb{n}", "amount_usd": amount, "bill_enrolled": enrolled}
    r.update(extra)
    return r


ITEMS = [
    _row(1, "2021r1", "Recipient Alpha", 1_000_000),
    _row(2, "2021r1", "Recipient Beta", 250_000, status="partly-reconciled"),
    _row(3, "2023r1", None, 5_000),
    _row(11, "2023r1", "Recipient Gamma", 100_000),
    _row(12, "2023r1", "Recipient Delta", 20_000),
    _row(4, "2023r1", "Left Out False", 7_000_000, enrolled=False),
    _row(5, "2023r1", None, 300, kind="amends", enrolled=False),     # both: counted in (a) only
    _row(6, "2023r1", "Left Out Missing", 40_000),
    _row(13, "2023r1", None, 800, kind="limitation", enrolled=False),
    _row(7, "2023r1", None, 600_000, kind="amends"),
    _row(8, "2023r1", None, 90_000, kind="limitation"),
    _row(9, "2023r1", None, 12_000, kind="adjustment"),
    _row(10, "2023r1", "Kind Missing", 1_000),
]
del [r for r in ITEMS if r["bill_id"].endswith("hb6")][0]["bill_enrolled"]
del [r for r in ITEMS if r["bill_id"].endswith("hb10")][0]["section_kind"]


def _build(monkeypatch, items=ITEMS):
    export = {"n_items": len(items), "n_bills_with_items": len(items),
              "note": "export note", "items": items}
    monkeypatch.setattr(ne, "fetch", lambda url, label: json.dumps(export).encode())
    return ne.build()


def _text(page):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page)))


def test_only_enrolled_appropriation_rows_are_charted(monkeypatch):
    _, claim, page = _build(monkeypatch)
    assert "5 appropriation line items" in claim
    for name in ("Recipient Alpha", "Recipient Beta", "Recipient Gamma"):
        assert name in page
    for name in ("Left Out False", "Left Out Missing", "Kind Missing"):
        assert name not in page
    assert "hb4" not in page and "hb7" not in page and "hb10" not in page


def test_the_lede_states_both_the_extracted_and_the_charted_count(monkeypatch):
    _, _, page = _build(monkeypatch)
    t = _text(page)
    assert "The corpus extracted 13 line items from 13 bills" in t
    assert "this page charts the 5 that are appropriations in bills with an Enrolled document" in t
    assert "across 5 bills and 2 sessions" in t
    assert "human_reviewed: false on all 5 rows" in t


def test_per_session_counts_come_from_charted_rows(monkeypatch):
    _, _, page = _build(monkeypatch)
    t = _text(page)
    assert "from 2 items in 2021r1 to 3 in 2023r1" in t     # all rows: 2023r1 would be 11
    assert "2 line items" in page and "3 line items" in page   # chart tooltips


def test_per_status_panel_and_median_come_from_charted_rows(monkeypatch):
    _, _, page = _build(monkeypatch)
    t = _text(page)
    assert "items-without-stated-total 4 $1,125,000" in t     # all rows: 9 / $8,xxx
    assert "partly-reconciled 1 $250,000" in t
    assert "median $100K" in t                               # all rows: median differs
    assert "(5 of 5 rows)" in t


def test_left_out_a_bills_without_an_enrolled_document(monkeypatch):
    _, _, page = _build(monkeypatch)
    t = _text(page)
    assert "4 line items (nominal total of machine-parsed amounts $7,041,100) come from " \
           "bills with no Enrolled document" in t
    assert "passed both chambers" in t and "not that it was signed" in t


def test_left_out_b_other_kinds_use_the_exports_own_words(monkeypatch):
    _, _, page = _build(monkeypatch)
    t = _text(page)
    # 600,000 + 90,000 + 12,000 + 1,000 = 703,000 in 4 rows of enrolled bills
    assert "4 line items (nominal total of machine-parsed amounts $703,000)" in t
    assert "not appropriations" in t
    for kind in ("amends", "adjustment", "limitation"):
        assert f"section_kind {kind}: 1 line item" in t
        assert html.unescape(html.escape(REASON[kind])) in t
    assert "no section_kind in the export: 1 line item" in t


def test_a_row_both_not_enrolled_and_not_an_appropriation_is_counted_once(monkeypatch):
    _, _, page = _build(monkeypatch)
    t = _text(page)
    # hb5 (amends) and hb13 (limitation) are in no enrolled bill: only in group (a).
    assert "section_kind amends: 1 line item" in t and "section_kind limitation: 1 line item" in t
    assert "amends: 2" not in t
    # 4 + 4 + 5 charted = 13 = every row, once
    assert "4 line items (nominal total of machine-parsed amounts $7,041,100)" in t
    assert "4 line items (nominal total of machine-parsed amounts $703,000)" in t


def test_the_nominal_sum_covers_only_charted_rows(monkeypatch):
    _, claim, _ = _build(monkeypatch)
    assert "$1.4M nominal" in claim          # 1,000,000+250,000+5,000+100,000+20,000 = 1,375,000


def test_null_recipient_shows_the_exports_reason_not_a_blank_or_a_claim(monkeypatch):
    items = [_row(1, "2021r1", None, 9_000_000)]
    _, _, page = _build(monkeypatch, items=items)
    assert html.escape(NO_RECIPIENT) in page
    assert "not stated in the export" not in page


def test_null_recipient_without_a_reason_blames_the_reading_not_the_bill(monkeypatch):
    items = [_row(1, "2021r1", None, 9_000_000, appropriated_to_reason=None)]
    _, _, page = _build(monkeypatch, items=items)
    assert "no recipient read by the corpus" in page


def test_title_and_headings_are_true_of_the_smaller_set(monkeypatch):
    _, _, page = _build(monkeypatch)
    assert "<title>5 appropriation line items" in page
    assert "times Oregon" not in page
    assert "named a recipient" not in page          # 1 of the 5 charted rows has none
    assert "deliberately does not extract" not in _text(page)   # stale caveat gone
    assert "appropriated_to" in page                # the export field is named instead


def test_nothing_left_out_says_so_plainly(monkeypatch):
    _, _, page = _build(monkeypatch, items=ITEMS[:5])
    t = _text(page)
    assert "No line items were left out" in t
