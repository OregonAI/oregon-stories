"""named_earmarks charts only line items whose bill has an Enrolled document (the
`bill_enrolled` field oregon-budget#89 added to _meta/line-items.json; oregon-stories#37).
The seam is `build()` with `data_sources.fetch` monkeypatched to a small export: three
enrolled rows, two with bill_enrolled false, one with the field missing. A missing
field is treated as not enrolled (conservative: never shown as appropriated). The
expected counts and sum are worked by hand from the fixture below, not recomputed."""
import json

import stories.named_earmarks as ne


def _row(bill, session, to, amount, **extra):
    r = {"bill_id": bill, "session": session, "appropriated_to": to,
         "extraction_status": "items-without-stated-total", "human_reviewed": False,
         "purpose": f"purpose of {bill}", "amount_usd": amount, "bill_enrolled": True}
    r.update(extra)
    return r


ITEMS = [
    _row("appropriations-2021r1-hb1", "2021r1", "Recipient Alpha", 1_000_000),
    _row("appropriations-2021r1-hb2", "2021r1", "Recipient Beta", 250_000),
    _row("appropriations-2023r1-hb3", "2023r1", None, 5_000),   # null recipient, enrolled
    _row("appropriations-2023r1-hb4", "2023r1", "Left Out False", 7_000_000,
         bill_enrolled=False),
    _row("appropriations-2023r1-hb5", "2023r1", "Left Out False Two", 300,
         bill_enrolled=False),
    _row("appropriations-2023r1-hb6", "2023r1", "Left Out Missing", 40_000),
]
del ITEMS[5]["bill_enrolled"]


def _build(monkeypatch, items=ITEMS):
    export = {"n_items": len(items), "n_bills_with_items": len(items),
              "note": "export note", "items": items}
    monkeypatch.setattr(ne, "fetch", lambda url, label: json.dumps(export).encode())
    return ne.build()


def test_only_enrolled_rows_are_charted(monkeypatch):
    _, claim, page = _build(monkeypatch)
    assert "3 legislature-named line items" in claim
    assert "Recipient Alpha" in page and "Recipient Beta" in page
    assert "Left Out False" not in page and "Left Out Missing" not in page
    assert "appropriations-2023r1-hb4" not in page


def test_the_text_states_how_many_and_how_much_were_left_out(monkeypatch):
    _, _, page = _build(monkeypatch)
    # 7,000,000 + 300 + 40,000 = 7,040,300 across 3 rows (one with the field missing)
    assert "3 line items" in page and "$7,040,300" in page
    assert "no Enrolled document" in page
    assert "passed both chambers" in page and "not that it was signed" in page


def test_the_nominal_sum_covers_only_charted_rows(monkeypatch):
    _, claim, _ = _build(monkeypatch)
    assert "$1.3M nominal" in claim          # 1,000,000 + 250,000 + 5,000


def test_a_null_recipient_does_not_break_the_build(monkeypatch):
    _, _, page = _build(monkeypatch)
    assert "not stated" in page


def test_nothing_left_out_says_so_plainly(monkeypatch):
    _, _, page = _build(monkeypatch, items=ITEMS[:3])
    assert "No line items were left out" in page
