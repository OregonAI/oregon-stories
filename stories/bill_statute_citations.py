"""Story: what a bill SAYS it touches vs what its text actually cites. Port of
oregon-legislature's src/build_measure_citations.py (oregon-stories#2): renders here on
corpus_toolkit.viz, reading that corpus's PUBLISHED per-measure catalog
(_meta/catalog/measures.yml) rather than its own viz/bill-statute-citations.html page.

A port, not a redesign: the same per-session stacked bars (no ORS citation found / in the
summary and the text / only in the bill text), the same three headline figures, the same
data table, the same hover detail.

WORDING IS LOAD-BEARING (the source corpus's rule, kept): these are regex CANDIDATES over
whole bill texts, including boilerplate cross-references, not an amend list. This page says
"referenced in bill text" and never says a statute was amended.

NOTE FOR THE OWNER: the headline figures read the FIRST listed session, which is the newest
key in the catalog (a session still being mirrored today, 2026R1), exactly as the
corpus's page does. Reproduced, not changed.
"""
from __future__ import annotations

import datetime
import html
import json

import yaml

from corpus_toolkit import viz
from data_sources import RAW, fetch, sources_for_footer

LEG = "oregon-legislature"
SLUG = "bill-statute-citations"

# Oregon's constitution caps even-year sessions at 35 days and odd-year at 160 (the
# source's own table; a session it does not name shows its catalog key and no length).
SESSION_META = {
    "2024R1": ("2024 Regular Session", "short · 35-day"),
    "2025R1": ("2025 Regular Session", "long · 160-day"),
}

NOTE = ("Candidate ORS citations extracted from mirrored bill text and from the "
        "measure's RelatingToFull summary. These are references found in the "
        "document, not an amend list — a bill may cite a statute without changing "
        "it. Non-authoritative; verify against the official text.")


def session_rows(catalog: dict) -> list[dict]:
    """One row per session in the catalog, newest key first. A measure is placed in
    exactly one of four cases by its two candidate-citation counts (summary field
    `RelatingToFull`, and the bill text); a session with no measures is kept, with zeros."""
    sessions = []
    for key in sorted(catalog, reverse=True):
        measures = (catalog[key] or {}).get("measures") or {}
        both = text_only = summary_only = neither = 0
        cites_text = cites_summary = 0
        for m in measures.values():
            r = m.get("candidate_ors_relating_to_full") or 0
            t = m.get("candidate_ors_bill_text") or 0
            cites_text += t
            cites_summary += r
            if r and t:
                both += 1
            elif t:
                text_only += 1
            elif r:
                summary_only += 1
            else:
                neither += 1
        n = len(measures)
        name, kind = SESSION_META.get(key, (key, ""))
        sessions.append({
            "key": key, "name": name, "kind": kind, "n": n,
            # Stacking order, left to right: context, context, the finding.
            "segments": [
                {"k": "neither", "label": "No ORS citation found", "v": neither},
                {"k": "both", "label": "In the summary and the text", "v": both},
                {"k": "textonly", "label": "Only in the bill text", "v": text_only},
            ],
            "summary_only": summary_only,
            "cites_text": cites_text, "cites_summary": cites_summary,
            "pct_text": round(100 * (both + text_only) / n, 1) if n else 0,
            "pct_summary": round(100 * (both + summary_only) / n, 1) if n else 0,
            "ratio": round(cites_text / cites_summary, 1) if cites_summary else None,
        })
    return sessions


def kpis(sessions: list[dict]) -> list[dict]:
    head = sessions[0]
    ratio = f"{head['ratio']}×" if head["ratio"] is not None else "—"
    return [
        {"v": f"{head['pct_text']:.0f}%", "l": "of measures cite ORS in their text",
         "s": f"{head['name']} — {head['cites_text']:,} citations"},
        {"v": f"{head['pct_summary']:.0f}%", "l": "say so in the summary field",
         "s": f"only {head['cites_summary']:,} citations appear there"},
        {"v": ratio, "l": "more citations in the text",
         "s": "than the summary field accounts for"},
    ]


SCRIPT = """
var D = __DATA__;
function esc(s){ return String(s).replace(/[&<>"]/g, function(c){
  return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); }
function fmt(n){ return n.toLocaleString(); }
var tip = document.getElementById('tip');
document.getElementById('kpis').innerHTML = D.kpi.map(function(k){
  return '<div class="kpi"><div class="v">' + esc(k.v) + '</div><div class="l">' +
    esc(k.l) + '</div><div class="s">' + esc(k.s) + '</div></div>'; }).join('');
document.getElementById('charts').innerHTML = D.sessions.map(function(s){
  var segs = s.segments.map(function(g){
    var pct = s.n ? (100 * g.v / s.n) : 0;
    var label = pct >= 9 ? pct.toFixed(0) + '%' : '';
    return '<div class="seg ' + esc(g.k) + '" style="flex:0 0 ' + pct + '%" data-l="' +
      esc(g.label) + '" data-v="' + fmt(g.v) + '" data-p="' + pct.toFixed(1) + '%">' +
      label + '</div>'; }).join('');
  return '<div class="sess"><div class="hd"><span class="nm">' + esc(s.name) +
    '</span><span class="kind">' + esc(s.kind) + (s.kind ? ' \\u00b7 ' : '') +
    fmt(s.n) + ' measures</span></div><div class="bar">' + segs + '</div></div>';
}).join('');
document.getElementById('lg').innerHTML = D.sessions[0].segments.map(function(g){
  return '<span><span class="chip" style="background:var(--seg-' + esc(g.k) + ')"></span>' +
    esc(g.label) + '</span>'; }).join('');
document.getElementById('cap').textContent =
  'The reverse case is almost nonexistent \\u2014 a measure whose summary cites a statute ' +
  'its text does not: ' +
  D.sessions.map(function(s){ return s.summary_only + ' in ' + s.key; }).join(', ') + '. ' +
  D.note;
document.getElementById('tablewrap').innerHTML =
  '<table><thead><tr><th>Session</th><th class="num">Measures</th>' +
  D.sessions[0].segments.map(function(g){
    return '<th class="num">' + esc(g.label) + '</th>'; }).join('') +
  '<th class="num">Citations in text</th><th class="num">In summary</th></tr></thead><tbody>' +
  D.sessions.map(function(s){
    return '<tr><td>' + esc(s.name) + '</td><td class="num">' + fmt(s.n) + '</td>' +
      s.segments.map(function(g){ return '<td class="num">' + fmt(g.v) + '</td>'; }).join('') +
      '<td class="num">' + fmt(s.cites_text) + '</td><td class="num">' +
      fmt(s.cites_summary) + '</td></tr>'; }).join('') + '</tbody></table>';
var btn = document.getElementById('toggle'), tw = document.getElementById('tablewrap');
btn.addEventListener('click', function(){
  var open = tw.hasAttribute('hidden');
  if (open) tw.removeAttribute('hidden'); else tw.setAttribute('hidden', '');
  btn.setAttribute('aria-expanded', String(open));
  btn.textContent = open ? 'Hide data table' : 'Show data table';
});
document.addEventListener('pointerover', function(e){
  var s = e.target.closest('.seg'); if (!s) return;
  tip.innerHTML = '<b>' + esc(s.dataset.l) + '</b><br>' + esc(s.dataset.v) +
    ' measures \\u00b7 ' + esc(s.dataset.p);
  tip.style.display = 'block';
});
document.addEventListener('pointermove', function(e){
  if (tip.style.display !== 'block') return;
  tip.style.left = Math.min(e.clientX + 14, innerWidth - 275) + 'px';
  tip.style.top = (e.clientY + 18) + 'px';
});
document.addEventListener('pointerout', function(e){
  if (e.target.closest('.seg')) tip.style.display = 'none'; });
"""

CSS = """<style>
:root{--seg-neither:#b4b3a9;--seg-both:#86b6ef;--seg-textonly:#184f95;
  --on-neither:#0b0b0b;--on-both:#0b0b0b;--on-textonly:#fff}
@media (prefers-color-scheme: dark){:root:where(:not([data-theme="light"])){
  --seg-neither:#57564f;--seg-both:#256abf;--seg-textonly:#86b6ef;
  --on-neither:#fff;--on-both:#fff;--on-textonly:#0b0b0b}}
:root[data-theme="dark"]{--seg-neither:#57564f;--seg-both:#256abf;--seg-textonly:#86b6ef;
  --on-neither:#fff;--on-both:#fff;--on-textonly:#0b0b0b}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin:0 0 6px}
.kpi{border:1px solid var(--border);border-radius:10px;padding:12px 14px}
.kpi .v{font-size:32px;font-weight:800;font-variant-numeric:tabular-nums;line-height:1.1}
.kpi .l{font-weight:650;margin-top:4px;font-size:14px}
.kpi .s{color:var(--muted);font-size:12.5px;margin-top:2px}
.sess{margin:16px 0 0}
.sess .hd{display:flex;justify-content:space-between;align-items:baseline;gap:12px;
  flex-wrap:wrap;margin-bottom:6px}
.sess .nm{font-weight:700}.sess .kind{color:var(--muted);font-size:13px}
.bar{display:flex;width:100%;height:40px;border-radius:8px;overflow:hidden}
.seg{display:flex;align-items:center;justify-content:center;min-width:2px;
  border-right:2px solid var(--surface);font-size:13px;font-weight:700;
  font-variant-numeric:tabular-nums}
.seg:last-child{border-right:0}
.seg.neither{background:var(--seg-neither);color:var(--on-neither)}
.seg.both{background:var(--seg-both);color:var(--on-both)}
.seg.textonly{background:var(--seg-textonly);color:var(--on-textonly)}
.tools{margin-top:14px}
.tools button{font:inherit;font-size:13.5px;font-weight:650;padding:6px 12px;border-radius:8px;
  border:1px solid var(--border);background:var(--surface);color:var(--ink);cursor:pointer}
</style>"""


def render(sessions: list[dict], sources: list[dict] | None = None,
           generated: str = "") -> str:
    data = {"sessions": sessions, "kpi": kpis(sessions), "note": NOTE}
    script = SCRIPT.replace("__DATA__", json.dumps(data, ensure_ascii=False,
                                                    separators=(",", ":")).replace("</", "<\\/"))
    body = (CSS +
            '<div class="panel"><div class="kpis" id="kpis"></div>'
            '<h2 style="font-size:14px;margin:16px 0 0">Where a measure’s statutory '
            'references show up</h2>'
            '<div id="charts"></div><div class="legend" id="lg"></div>'
            '<div class="tools"><button id="toggle" type="button" aria-expanded="false" '
            'aria-controls="tablewrap">Show data table</button></div>'
            '<div id="tablewrap" hidden></div>'
            '<p id="cap" style="color:var(--ink2);font-size:13px"></p></div>')
    lede = ("Every measure carries a one-line summary of what it relates to. Comparing "
            "that summary against the bill's own text shows the summary catches a minority "
            "of the statutes the bill actually references \u2014 and almost never catches "
            "one the text misses.")
    caveats = (
        "<p><b>These are candidates, not an amend list.</b> Each count is a pattern match "
        "for ORS citations over a measure's whole mirrored text, boilerplate "
        "cross-references included; a bill may cite a statute without changing it. The "
        "summary field is the Legislature's own one-line &ldquo;Relating to&hellip;&rdquo; "
        "text. The headline figures read the first session listed, the newest key in the "
        "catalog, which may still be filling in; every session is in the table. A "
        "session's share is a share of the measures the catalog holds for it, not of every "
        "measure introduced. Non-authoritative &mdash; verify against the official text.</p>")
    return viz.chart_page(
        title="Bills cite far more statutes than they say they do",
        eyebrow="oregon-stories · oregon-legislature",
        lede_html=html.escape(lede), body_html=body, caveats_html=caveats,
        sources=sources if sources is not None else sources_for_footer(),
        generated=generated or datetime.date.today().isoformat(), script=script)


def build() -> tuple[str, str, str]:
    catalog = yaml.safe_load(fetch(f"{RAW}/{LEG}/main/_meta/catalog/measures.yml",
                                   "Legislature measure catalog"))
    sessions = session_rows(catalog)
    head = sessions[0]
    kpi = kpis(sessions)
    claim = (f"{kpi[0]['v']} of {head['name']} measures cite ORS in their text; "
             f"{kpi[1]['v']} say so in the summary field")
    return SLUG, claim, render(sessions)
