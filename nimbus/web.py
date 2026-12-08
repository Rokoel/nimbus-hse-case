"""Local web interface (standard library only)."""
from __future__ import annotations

import datetime as dt
import functools
import html
import json
import re
import threading
import urllib.parse
from pathlib import Path
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import charts, classifiers, config, db, digest

STATIC = config.ROOT / "nimbus" / "static"
RESULTS = config.ROOT / "evaluation" / "results"
CASE_RELEASES = {"R-17": "R-17 payments", "R-21": "R-21 new Home", "R-25": "R-25 cashback rules"}
MODEL_CHECK = "Model answered every sampled record"   # the check digest.build_snapshot adds for a model candidate
STATUS_LABEL = {"empty": "empty text", "no_issue": "no actionable issue", "vague": "too vague to name",
                "near_miss": "partial evidence (audit)", "other_issue": "issue outside the codebook",
                "analyst_cleared": "topic removed by an analyst",
                "model_error": "no valid model answer (holds the week)"}
_write_lock = threading.Lock()


def e(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def pct(n, d, digits=1) -> str:
    return f"{n / d * 100:.{digits}f}%" if d else "-"



def model_why(r) -> str:
    """How a model assignment is explained. TF-IDF: score, threshold and the features that weighed most (model
    features, not matched rules). GigaChat: the quote it gave, highlighted in the text, and the candidate version."""
    if r["score"] is None:
        return (f'model {e(r["model"])} quoted “{e(r["matched"] if "matched" in r.keys() else "")}”'
                f'<span class="muted"> (language-model answer replayed from the cache; the quote is checked '
                f'against the text)</span>')
    feats = json.loads(r["features"]) if r["features"] else []
    shown = " · ".join((f'“{e(f["feature"])}”' if f["kind"] == "word" else
                        f'<span class="mono">‹{e(f["feature"].strip())}›</span>') for f in feats)
    return (f'model {e(r["model"])}: score {r["score"]:.2f} ≥ threshold {r["threshold"]:.2f} '
            f'<span class="muted">(a decision score, not a probability)</span>'
            + (f'<div class="muted small">Model features that weighed most (word or ‹character› n-grams, not '
               f'rules): {shown}</div>' if shown else ""))

_REQUEST = threading.local()


def _closes_connections(method):
    """Close every database connection a page or action opened (through App.conn) when it returns. An unclosed
    connection keeps the database file open until garbage collection; on Windows an open file cannot be replaced
    or removed. Nested calls (a page calling a helper) close theirs with the outermost call."""
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        stack = _REQUEST.__dict__.setdefault("stack", [])
        stack.append([])
        try:
            return method(self, *args, **kwargs)
        finally:
            for c in stack.pop():
                c.close()
    return wrapper


class App:
    def __init__(self, db_path=None):
        self.db_path = db_path or config.DB_PATH      # read at start-up: run.py may choose a candidate database
        self.classifier = classifiers.load()
        self.topics = {t["id"]: t for t in self.classifier.taxonomy["topics"]}

    def conn(self):
        c = db.connect(self.db_path)
        stack = getattr(_REQUEST, "stack", None)
        if stack:
            stack[-1].append(c)      # closed when the page or action returns
        return c

    # ------------------------------------------------------------------ layout
    def page(self, title: str, body: str, active: str = "") -> str:
        nav = [("digest", "/", "Weekly digest"), ("trends", "/trends", "Trends"), ("audit", "/audit", "Audit queue"),
               ("decisions", "/decisions", "Decision log"), ("data", "/data", "Data & evaluation")]
        links = "".join(f'<a href="{href}" class="{"on" if key == active else ""}">{label}</a>'
                        for key, href, label in nav)
        return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
                f'<meta name="viewport" content="width=device-width, initial-scale=1">'
                f'<title>{e(title)} · Nimbus digest</title><link rel="stylesheet" href="/static/style.css"></head>'
                f'<body class="viz-root"><header><div class="brand">Nimbus · Voice of the customer</div>'
                f'<nav>{links}</nav><form action="/search" class="search"><input name="q" '
                f'placeholder="Record ID or words" aria-label="Search records"></form></header>'
                f'{self.candidate_banner()}<main>{body}</main><footer>Prototype on Nimbus data pack v1 (synthetic). Counts are feedback '
                f'records, not people. Release dates and app versions are context for an investigation; they '
                f'cannot establish what caused a change.</footer></body></html>')

    def candidate_banner(self) -> str:
        """Every page of a candidate run names the active model, says it is not released, and how it runs."""
        clf = self.classifier
        if getattr(clf, "kind", "rules") == "rules":
            return ""
        mode = getattr(clf, "mode", "")
        return (f'<div class="banner info candidate">Candidate classifier <b>{e(clf.version)}</b>, not released · '
                f'own database <code>{e(Path(self.db_path).name)}</code>'
                f'{" · " + e(mode) + " (no API calls)" if mode else ""} · quality shown below is its own '
                f'development estimate, not a locked test. The released digest runs rules '
                f'{e(clf.rules.version)}.</div>')

    def topic_label(self, tid: str) -> str:
        t = self.topics.get(tid)
        return t["label"] if t else tid

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def weeks(c) -> list:
        return [r["week"] for r in c.execute("SELECT DISTINCT week FROM snapshot ORDER BY week")]

    def releases_between(self, c, start: dt.date, end: dt.date):
        return c.execute("SELECT * FROM release WHERE date>=? AND date<=? ORDER BY date",
                         (start.isoformat(), end.isoformat())).fetchall()

    def markers(self, c):
        rows = c.execute("SELECT release_id, date FROM release WHERE release_id IN (%s)"
                         % ",".join("?" * len(CASE_RELEASES)), tuple(CASE_RELEASES)).fetchall()
        return [(r["date"], CASE_RELEASES[r["release_id"]]) for r in rows]

    def support_week(self, c, week: str) -> dict:
        w0 = dt.date.fromisoformat(week)
        out = {}
        for k, start in (("this", w0), ("prev", w0 - dt.timedelta(days=7))):
            for r in c.execute("SELECT category_l2, SUM(chats) AS n FROM support_daily WHERE date>=? AND date<=? "
                               "GROUP BY category_l2", (start.isoformat(),
                                                        (start + dt.timedelta(days=6)).isoformat())):
                out.setdefault(r["category_l2"], {})[k] = r["n"]
        return out

    def snapshot_header(self, snap, extra: str = "") -> str:
        checks = json.loads(snap["checks"])
        chk = "".join(f'<li class="{"ok" if ch["ok"] else "bad"}">{"✓" if ch["ok"] else "✗"} {e(ch["name"])}'
                      f' <span class="muted">({e(ch["detail"])})</span></li>' for ch in checks)
        w_end = dt.date.fromisoformat(snap["week"]) + dt.timedelta(days=6)
        return (f'<div class="snapmeta"><span class="badge {snap["status"]}">{e(snap["status"])}</span> '
                f'Week {e(snap["week"])} – {w_end.isoformat()} · edition {snap["edition"]} · data cutoff '
                f'{e(snap["cutoff"])} · taxonomy {e(snap["taxonomy_version"])} · code {e(snap["code_version"])} · '
                f'pack {e((snap["data_sha256"] or "")[:12])} {extra}'
                f'<details><summary>Publication checks</summary><ul class="checks">{chk}</ul></details></div>')

    # ------------------------------------------------------------------ pages
    @_closes_connections
    def digest_page(self, week: str | None, edition: int | None = None) -> str:
        c = self.conn()
        weeks = self.weeks(c)
        if not weeks:
            return self.page("Digest", "<p>No digests built yet. Run <code>python run.py</code>.</p>")
        week = week if week in weeks else weeks[-1]
        i = weeks.index(week)
        options = "".join(f'<option value="{w}" {"selected" if w == week else ""}>{w}</option>' for w in reversed(weeks))
        nav = (f'<div class="weeknav">{f"<a href=/week/{weeks[i - 1]}>← {weeks[i - 1]}</a>" if i else ""}'
               f'<form action="/go"><select name="week" onchange="this.form.submit()" aria-label="Week">{options}'
               f'</select><noscript><button>Open</button></noscript></form>'
               f'{f"<a href=/week/{weeks[i + 1]}>{weeks[i + 1]} →</a>" if i + 1 < len(weeks) else ""}</div>')
        editions = c.execute("SELECT edition, status FROM snapshot WHERE week=? ORDER BY edition", (week,)).fetchall()
        ed_links = " · ".join(f'<a href="/week/{week}?edition={x["edition"]}">ed.{x["edition"]} {x["status"]}</a>'
                              for x in editions)
        newest = digest.latest_edition(c, week)
        latest_pub = digest.latest_edition(c, week, published_only=True)
        banner = ""
        snap = newest
        if edition:
            snap = c.execute("SELECT * FROM snapshot WHERE week=? AND edition=?", (week, edition)).fetchone()
            if not snap:
                return self.page("Not found", f"<p>Week {e(week)} has no edition {edition}.</p>")
            if latest_pub and snap["snapshot_id"] != latest_pub["snapshot_id"]:
                banner = (f'<div class="banner info">You are viewing edition {snap["edition"]} ({e(snap["status"])}) '
                          f'as it was frozen. The current published edition of this week is '
                          f'<a href="/week/{week}?edition={latest_pub["edition"]}">edition {latest_pub["edition"]}</a>.'
                          f'</div>')
        if snap["status"] != "published":
            failed = [ch for ch in json.loads(snap["checks"]) if not ch["ok"]]
            reasons = "; ".join(f'{ch["name"]}: {ch["detail"]}' for ch in failed)
            model_hold = any(ch["name"] == MODEL_CHECK for ch in failed)
            todo = []
            if any(ch["name"] != MODEL_CHECK for ch in failed):
                todo.append("obtain the missing export and import it")
            if model_hold:
                todo.append("get valid answers for the listed records (<code>evaluation/gigachat_trial.py cache-weeks "
                            f"{e(week)} --retry-failed</code>, which sends their texts to the API and needs the "
                            "team's approval); the released rules digest is not affected")
            action = (f" <b>Action for Product Ops:</b> {'; '.join(todo)}, then press <i>Publish revised edition</i>. "
                      "This prototype does not send notifications.")
            shown = None if edition else (latest_pub or digest.last_published_before(c, week))
            if shown:
                banner = (f'<div class="banner held"><b>Edition {snap["edition"]} of this week is held, not '
                          f'published.</b> {e(reasons)}.{action} Shown below: the last verified digest, week '
                          f'{e(shown["week"])}, edition {shown["edition"]}, data cutoff {e(shown["cutoff"])}.</div>')
                snap = shown
            else:
                held = (f'<div class="banner held"><b>Edition {snap["edition"]} of week {e(week)} is held, not '
                        f'published.</b> {e(reasons)}.{action} '
                        f'{"" if edition else "No earlier verified edition exists, so no shares or comparisons are shown."}'
                        f'</div>')
                body = (f'<h1>Weekly digest</h1>{nav}{held}{self.snapshot_header(snap)}'
                        f'<p class="muted small">Editions of this week: {ed_links}</p>{self.operator(week)}')
                return self.page(f"Digest {week}", body, "digest")
        cnt = digest.counts(c, snap["snapshot_id"])
        prev_week = (dt.date.fromisoformat(snap["week"]) - dt.timedelta(days=7)).isoformat()
        prev_snap = digest.latest_edition(c, prev_week, published_only=True)
        prev_cnt = digest.counts(c, prev_snap["snapshot_id"]) if prev_snap else {}
        sup = self.support_week(c, snap["week"])
        q_run, qual = self.quality(snap["taxonomy_version"])

        head = "".join(f'<th colspan="3">{e(config.SOURCE_LABEL[s])}</th>' for s in config.SOURCES)
        sub = "".join('<th>Share of sample</th><th>vs last week</th><th>12 weeks</th>' for _ in config.SOURCES)
        rows = []
        for tid, t in self.topics.items():
            cells = []
            for src in config.SOURCES:
                k = cnt.get((src, tid))
                if not k:
                    cells.append('<td colspan="3">-</td>')
                    continue
                p = prev_cnt.get((src, tid))
                delta = ""
                if p and p["denom"]:
                    dpp = (k["n"] / k["denom"] - p["n"] / p["denom"]) * 100 if k["denom"] else 0
                    delta = f'{"+" if dpp > 0 else ""}{dpp:.1f} pp'
                small = '<span class="chip">small sample</span>' if k["denom"] < config.SMALL_SLICE_N else ""
                ci = (f'95% CI {k["ci_low"] * 100:.1f}–{k["ci_high"] * 100:.1f}%'
                      if k["ci_low"] is not None else "")
                est = f'≈{k["est_volume"]:,.0f} {"reviews" if src == "review" else "chats"}/week est.'
                spark = charts.sparkline(digest.trend(c, tid, src, snap["week"])[-12:], src)
                cells.append(
                    f'<td class="share"><a href="/week/{snap["week"]}/topic/{tid}?source={src}&edition='
                    f'{snap["edition"]}"><b>{pct(k["n"], k["denom"])}</b> <span class="frac">{k["n"]} of '
                    f'{k["denom"]}</span></a><div class="muted small">{ci} · {est} {small} '
                    f'{self.quality_chip(qual.get((src, tid)) if q_run else None)}</div></td>'
                    f'<td class="delta">{e(delta)}</td><td>{spark}</td>')
            s_cat = t.get("support_category")
            s = sup.get(s_cat, {})
            s_txt = (f'{s.get("this", 0):,} chats <span class="muted">(prev {s.get("prev", 0):,})</span>'
                     if s else "-")
            dec = c.execute("SELECT decision, lead, created_at FROM decision WHERE topic=? AND week=? "
                            "ORDER BY decision_id DESC LIMIT 1", (tid, snap["week"])).fetchone()
            dec_txt = (f'<span class="dec {dec["decision"]}">{e(dec["decision"])}</span> '
                       f'<span class="muted small">{e(dec["lead"])}</span>' if dec else
                       '<span class="muted small">no decision yet</span>')
            rows.append(f'<tr><th class="topic"><a href="/week/{snap["week"]}/topic/{tid}?source=review&edition='
                        f'{snap["edition"]}">{e(t["label"])}</a><div class="muted small">owner: {e(t["owner"])}'
                        f'</div></th>{"".join(cells)}<td class="support">{s_txt}<div class="muted small">'
                        f'“{e(s_cat)}”</div></td><td>{dec_txt}</td></tr>')

        comp = []
        for src in config.SOURCES:
            any_k = cnt.get((src, "payment_stuck"))
            if not any_k:
                continue
            parts = " · ".join(f'{STATUS_LABEL[s]} {cnt[(src, "status:" + s)]["n"]}'
                               for s in digest.STATUSES if cnt.get((src, "status:" + s), {}).get("n"))
            n_topic = c.execute("SELECT COUNT(*) FROM snapshot_member WHERE snapshot_id=? AND source=? AND "
                                "final_status='topic'", (snap["snapshot_id"], src)).fetchone()[0]
            comp.append(f'<li><b>{e(config.SOURCE_LABEL[src])}</b>: sampled {any_k["denom"]} of '
                        f'{any_k["eligible"]} records in the pack this week · with a priority topic {n_topic} · '
                        f'{parts}</li>')
        w0 = dt.date.fromisoformat(snap["week"])
        rel = self.releases_between(c, w0 - dt.timedelta(days=21), w0 + dt.timedelta(days=6))
        rel_html = "".join(f'<li><b>{e(r["release_id"])}</b> v{e(r["version"])} · {e(r["date"])} · {e(r["type"])}'
                           f' — <span class="muted">{e(r["notes"])}</span></li>' for r in rel) or \
            '<li class="muted">No release in the three weeks before this one.</li>'
        body = (f'<h1>Weekly digest</h1>{nav}{banner}{self.snapshot_header(snap)}'
                f'<p class="muted small">Editions of this week: {ed_links}</p>'
                f'<div class="tablewrap"><table class="digest"><thead><tr><th rowspan="2">Topic</th>{head}<th rowspan="2">Support\'s own '
                f'category<div class="muted small">all chats, full count;<br>context only, no quotes</div></th>'
                f'<th rowspan="2">Lead decision</th></tr><tr>{sub}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
                f'<p class="muted small">Share = sampled records with the topic ÷ all sampled records of that source '
                f'(empty and off-topic records stay in the denominator). A record can count for several topics, so '
                f'shares may sum above 100%. Estimates scale by the pack\'s export rates (reviews 1/30 before 2026, '
                f'1/10 after; chats 1/650) and the digest subsample. Click a share to open the exact quotes.</p>'
                f'{self.quality_note(q_run, snap["taxonomy_version"])}'
                f'<h2>What the sample contains</h2><ul class="comp">{"".join(comp)}</ul>'
                f'<h2>Releases around this week</h2><ul class="rel">{rel_html}</ul>{self.operator(week)}')
        return self.page(f"Digest {week}", body, "digest")

    def quality(self, taxonomy_version: str | None) -> tuple:
        """Per (source, topic) result of the single locked test scoring of these rules, if one exists."""
        runs = []
        for p in sorted((RESULTS / "runs").glob("test_*.json")):
            try:
                r = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if r.get("kind") == "first scoring" and r["versions"].get("taxonomy_version") == taxonomy_version:
                runs.append(r)
        if not runs:
            q = getattr(self.classifier, "quality", None)          # a candidate's own development estimate
            if q and getattr(self.classifier, "version", None) == taxonomy_version:
                return q, {(x["source"], x["topic"]): x for x in q["rows"]}
            return None, {}
        r = max(runs, key=lambda x: x["scored_at"])
        return r, {(x["source"], x["topic"]): x for x in r["rows"] if x["scope"] == "topic"}

    def quality_note(self, run: dict | None, version: str | None) -> str:
        what = "Rules" if not str(version or "").startswith(("tfidf-", "gigachat-")) else "Classifier"
        if not run:
            return (f'<p class="muted small">{what} {e(version or "?")} that froze this edition have no locked test '
                    f'result, so its shares carry no measured accuracy.</p>')
        if run.get("kind") != "first scoring":
            bad = [x for x in run["rows"] if x["verdict"] != "pass"]
            return (f'<p class="muted small"><b>Accuracy of these numbers.</b> Candidate {e(version)} has only a '
                    f'development estimate ({e(run["title"])}, {run["records"]:,} representative records): '
                    f'{8 - len(bad)} of 8 topic/source cells meet precision ≥ 90% and recall ≥ 80% with enough '
                    f'positives. It is not a locked test. A chip marks the others; hover it for the counts.</p>')
        bad = [x for x in run["rows"] if x["scope"] == "topic" and x["verdict"] != "pass"]
        return (f'<p class="muted small"><b>Accuracy of these numbers.</b> Rules {e(version)} were scored once on a '
                f'fresh labeled test ({e(run["title"])}, run <code>{e(run["run_id"])}</code>): '
                f'{8 - len(bad)} of 8 topic/source cells meet precision ≥ 90% and recall ≥ 80% with enough '
                f'positives. A chip marks the others; hover it for the counts. Details on '
                f'<a href="/data">Data &amp; evaluation</a>.</p>')

    def quality_chip(self, q: dict | None) -> str:
        if q and "records" not in q:                              # a development estimate, not a locked test
            if q["verdict"] == "pass":
                return ""
            return (f'<span class="chip" title="Development estimate (out-of-fold): TP {q["tp"]}, FP {q["fp"]}, '
                    f'FN {q["fn"]} of {q["positives"]} positives.">dev: {q["verdict"]}</span>')
        if not q:
            return '<span class="chip" title="These rules have no locked test result.">accuracy unmeasured</span>'
        if q["verdict"] == "pass":
            return ""
        rec = f'{q["recall"] * 100:.0f}%' if q["recall"] is not None else "-"
        if q["verdict"] == "fail" and q["recall"] is not None and q["recall"] < 0.8:
            return (f'<span class="chip" title="On the fresh labeled test these rules found {q["tp"]} of '
                    f'{q["positives"]} records with this topic (target 80%). Precision was '
                    f'{q["precision"] * 100:.0f}%. The share likely undercounts.">recall {rec} on test · '
                    f'undercounts</span>')
        if q["verdict"] == "fail":
            return (f'<span class="chip" title="Precision on the fresh labeled test was '
                    f'{q["precision"] * 100:.0f}% (target 90%).">precision below target</span>')
        return (f'<span class="chip" title="Only {q["positives"]} labeled positives on the fresh test (20 needed '
                f'to pass); recall there {rec}.">accuracy unproven: {q["positives"]} test positives</span>')

    @_closes_connections
    def operator(self, week: str) -> str:
        pending = self.conn().execute("SELECT COUNT(*) FROM correction").fetchone()[0]
        return (f'<h2>Operator</h2><div class="ops"><form method="post" action="/week/{week}/publish">'
                f'<button>Publish revised edition</button> <span class="muted small">re-freezes this week with the '
                f'{pending} analyst correction(s) on file; earlier editions stay as they were</span></form>'
                f'<form method="post" action="/week/{week}/publish"><input type="hidden" name="simulate" value="chat">'
                f'<button class="secondary">Simulate a late Support export</button> <span class="muted small">'
                f'demo of the hold path: the Support export covers only Monday and Tuesday</span></form>'
                f'<a href="/week/{week}/audit">Audit queue for this week →</a></div>')

    @_closes_connections
    def topic_page(self, week: str, tid: str, source: str, edition: int | None) -> str:
        c = self.conn()
        if tid not in self.topics or source not in config.SOURCES:
            return self.page("Not found", "<p>Unknown topic or source.</p>")
        if edition:
            snap = c.execute("SELECT * FROM snapshot WHERE week=? AND edition=?", (week, edition)).fetchone()
        else:
            snap = digest.latest_edition(c, week, published_only=True)
        if not snap:
            return self.page("Not found", "<p>No snapshot for that week.</p>")
        t = self.topics[tid]
        k = digest.counts(c, snap["snapshot_id"]).get((source, tid))
        rows = []
        for x in c.execute(
                "SELECT sm.record_json, sa.origin, sa.rule_id AS s_rule, sa.span_start, sa.span_end, sa.matched, "
                "sa.score, "
                "sa.threshold, sa.model, sa.features FROM "
                "snapshot_assignment sa JOIN snapshot_member sm ON sm.snapshot_id=sa.snapshot_id AND "
                "sm.record_id=sa.record_id WHERE sa.snapshot_id=? AND sm.source=? AND sa.topic=?",
                (snap["snapshot_id"], source, tid)):
            r = json.loads(x["record_json"]) if x["record_json"] else {}
            r.update(origin=x["origin"], s_rule=x["s_rule"], span_start=x["span_start"], span_end=x["span_end"],
                     score=x["score"], threshold=x["threshold"], model=x["model"], features=x["features"],
                     matched=x["matched"])
            rows.append(r)
        rows.sort(key=lambda r: r.get("ts") or "")
        unresolved = c.execute("SELECT COUNT(*) FROM snapshot_member WHERE snapshot_id=? AND source=? AND "
                               "(',' || COALESCE(near_miss,'') || ',') LIKE ?",
                               (snap["snapshot_id"], source, f"%,{tid},%")).fetchone()[0]
        notes = {r["id"]: r.get("note", "") for r in t["rules"]}
        quotes = []
        for r in rows:
            txt = r.get("text") or ""
            if r["span_start"] is not None and r["origin"] in ("rule", "model"):
                s, en = r["span_start"], r["span_end"]
                shown = f'{e(txt[:s])}<mark>{e(txt[s:en])}</mark>{e(txt[en:])}'
            else:
                shown = e(txt)
            meta = ([f'★{r["rating"]}' if r["rating"] else "", r["store"] or ""] if source == "review" else
                    [r["channel"] or "", f'Support tag: {r["category_l1"] or "none"} / {r["category_l2"] or "none"}'])
            ver = (f'v{r["app_version"]} → {r["release_id"]}' if r["release_id"] else
                   (f'v{r["app_version"]} (not in calendar)' if r["app_version"] else r["version_status"]))
            why = (f'rule {e(r["s_rule"])}: {e(notes.get(r["s_rule"], ""))}' if r["origin"] == "rule" else
                   model_why(r) if r["origin"] == "model" else "added by an analyst correction")
            quotes.append(f'<li class="quote"><div class="qmeta"><a href="/record/{e(r["record_id"])}">'
                          f'{e(r["record_id"])}</a> · {e((r.get("ts") or "")[:16])} · '
                          f'{" · ".join(e(m) for m in meta if m)} · {e(ver)}</div><blockquote>{shown}</blockquote>'
                          f'<div class="why">{why}</div></li>')
        verified = (k and k["n"] == len(rows))
        series = [(s, config.SOURCE_LABEL[s], digest.trend(c, tid, s, "9999")) for s in config.SOURCES]
        chart = charts.line_chart(series, self.markers(c), f"{t['label']}: weekly share", width=1000,
                                 height=250, highlight_week=week)
        mix = {}
        for r in rows:
            key = r.get("release_id") or r.get("version_status")
            mix[key] = mix.get(key, 0) + 1
        mix_html = " · ".join(f"{e(kk)}: {v}" for kk, v in sorted(mix.items(), key=lambda x: -x[1])) or "-"
        tabs = "".join(f'<a class="{"on" if s == source else ""}" href="/week/{week}/topic/{tid}?source={s}&edition='
                       f'{snap["edition"]}">{e(config.SOURCE_LABEL[s])}</a>' for s in config.SOURCES)
        unres = (f'<p class="muted small">Not counted: {unresolved} more sampled {e(config.SOURCE_LABEL[source].lower())} '
                 f'have only partial evidence for this topic. They go to the '
                 f'<a href="/week/{week}/audit">audit queue</a> (within its budget), where an analyst decides.</p>'
                 if unresolved else "")
        decs = c.execute("SELECT * FROM decision WHERE topic=? ORDER BY decision_id DESC LIMIT 20", (tid,)).fetchall()
        dec_rows = "".join(f'<tr><td>{e(d["created_at"][:16])}</td><td>{e(d["week"])} ed.{d["edition"]}</td>'
                           f'<td>{e(config.SOURCE_LABEL.get(d["source"], d["source"]))}</td><td><span class="dec '
                           f'{d["decision"]}">{e(d["decision"])}</span></td><td>{e(d["reason"])}</td>'
                           f'<td>{e(d["lead"])}</td></tr>' for d in decs)
        body = (f'<p><a href="/week/{week}?edition={snap["edition"]}">← Digest {week}, edition {snap["edition"]}</a>'
                f'</p><h1>{e(t["label"])}</h1>'
                f'<p class="muted">Owner: {e(t["owner"])} · {e(t["summary"])}</p>'
                f'{self.snapshot_header(snap)}<div class="tabs">{tabs}</div>'
                f'<p class="big"><b>{k["n"] if k else 0}</b> of <b>{k["denom"] if k else 0}</b> sampled '
                f'{e(config.SOURCE_LABEL[source].lower())} ({pct(k["n"], k["denom"]) if k else "-"}) in week '
                f'{e(week)}. {"<span class=ok>✓ The list below holds exactly the records counted.</span>" if verified else "<span class=bad>✗ Count and list differ.</span>"}</p>'
                f'{unres}<div class="card">{chart}<p class="legend"><span class="sw s1"></span>Store reviews '
                f'<span class="sw s2"></span>Support chats <span class="muted small">· dashed lines: the case '
                f'releases · shaded column: this week · hover a week for its counts</span></p></div>'
                f'<p class="muted small">Observed app versions of these quotes: {mix_html}. A release is context '
                f'for an investigation, not proof of cause.</p>'
                f'<h2>Record a decision</h2><form method="post" action="/decide" class="decide">'
                f'<input type="hidden" name="snapshot_id" value="{snap["snapshot_id"]}"><input type="hidden" '
                f'name="topic" value="{tid}"><input type="hidden" name="source" value="{source}">'
                f'<label><input type="radio" name="decision" value="act" required> Act</label>'
                f'<label><input type="radio" name="decision" value="investigate"> Investigate</label>'
                f'<label><input type="radio" name="decision" value="defer"> Defer</label>'
                f'<input name="lead" placeholder="Your name / team" required>'
                f'<input name="reason" placeholder="Reason (required)" required class="wide"><button>Save</button>'
                f'</form>{"<div class=tablewrap><table class=log><tr><th>When</th><th>Digest</th><th>Source</th><th>Decision</th><th>Reason</th><th>Lead</th></tr>" + dec_rows + "</table></div>" if dec_rows else ""}'
                f'<h2>The {len(rows)} quotes behind this number</h2><ol class="quotes">{"".join(quotes)}</ol>'
                f'{self.trend_table(series)}')
        return self.page(t["label"], body, "digest")

    @staticmethod
    def trend_table(series) -> str:
        weeks = sorted({w for _s, _l, pts in series for w, _n, _d in pts})
        data = {(s, w): (n, d) for s, _l, pts in series for w, n, d in pts}
        rows = "".join(f'<tr><td>{w}</td>' + "".join(
            f'<td>{pct(*data[(s, w)])} ({data[(s, w)][0]}/{data[(s, w)][1]})</td>' if (s, w) in data else "<td>-</td>"
            for s, _l, _p in series) + "</tr>" for w in weeks)
        head = "".join(f"<th>{e(l)}</th>" for _s, l, _p in series)
        return (f'<details class="tableview"><summary>Table view of the chart</summary><table><tr><th>Week</th>'
                f'{head}</tr>{rows}</table></details>')

    @_closes_connections
    def trends_page(self) -> str:
        c = self.conn()
        cards = []
        for tid, t in self.topics.items():
            series = [(s, config.SOURCE_LABEL[s], digest.trend(c, tid, s, "9999")) for s in config.SOURCES]
            cards.append(f'<div class="card"><h3>{e(t["label"])} <span class="muted small">owner: {e(t["owner"])}'
                         f'</span></h3>{charts.line_chart(series, self.markers(c), t["label"])}'
                         f'{self.trend_table(series)}</div>')
        body = (f'<h1>Trends across published weekly digests</h1><p class="legend"><span class="sw s1"></span>Store '
                f'reviews <span class="sw s2"></span>Support chats <span class="muted small">· dashed lines mark the '
                f'three releases named in the case · hover a week for counts · each point is one weekly sample '
                f'(chats ≈110 a week, so their line is noisier)</span></p><div class="grid2">{"".join(cards)}</div>')
        return self.page("Trends", body, "trends")

    @_closes_connections
    def record_page(self, rid: str, msg: str = "") -> str:
        c = self.conn()
        r = c.execute("SELECT * FROM record WHERE record_id=?", (rid,)).fetchone()
        if not r:
            q = c.execute("SELECT reason FROM quarantine WHERE record_id=?", (rid,)).fetchone()
            extra = f"<p>This record is quarantined: {e(q['reason'])}.</p>" if q else ""
            return self.page("Not found", f"<p>No record {e(rid)}.</p>{extra}")
        st = c.execute("SELECT * FROM record_status WHERE record_id=?", (rid,)).fetchone()
        ev = c.execute("SELECT * FROM assignment WHERE record_id=?", (rid,)).fetchall()
        txt = r["text"]
        marks = sorted(((a["span_start"], a["span_end"]) for a in ev if a["span_start"] is not None),
                       key=lambda x: x[0])
        shown, pos = "", 0
        for s, en in marks:
            if s < pos:
                continue
            shown += e(txt[pos:s]) + "<mark>" + e(txt[s:en]) + "</mark>"
            pos = en
        shown += e(txt[pos:]) if txt else '<span class="muted">(no text: a rating without a comment)</span>'
        rules = {rule["id"]: rule.get("note", "") for t in self.topics.values() for rule in t["rules"]}
        ev_html = "".join((f'<li><b>{e(self.topic_label(a["topic"]))}</b> · {model_why(a)}</li>' if a["model"] else
                           f'<li><b>{e(self.topic_label(a["topic"]))}</b> · rule {e(a["rule_id"])} '
                           f'<span class="muted">({e(rules.get(a["rule_id"], ""))})</span> · matched “{e(a["matched"])}”'
                           f' at {a["span_start"]}–{a["span_end"]} · taxonomy {e(a["taxonomy_version"])}</li>')
                          for a in ev) or f'<li>No topic assigned · status: <b>{e(STATUS_LABEL.get(st["status"], st["status"]))}</b></li>'
        if st and st["near_miss"]:
            ev_html += (f'<li>Partial evidence, not counted: '
                        f'{e(", ".join(self.topic_label(x) for x in st["near_miss"].split(",")))} '
                        f'<span class="muted">(goes to the audit queue)</span></li>')
        corr = c.execute("SELECT * FROM correction WHERE record_id=? ORDER BY correction_id", (rid,)).fetchall()
        corr_html = "".join(f'<li>{e(x["created_at"][:16])} · {e(x["action"])} {e(self.topic_label(x["topic"]))} · '
                            f'{e(x["reason"])} · {e(x["analyst"])}</li>' for x in corr)
        snaps = c.execute("SELECT s.week, s.edition, s.status FROM snapshot_member m JOIN snapshot s ON "
                          "s.snapshot_id=m.snapshot_id WHERE m.record_id=? ORDER BY s.week, s.edition", (rid,)).fetchall()
        snap_html = ", ".join(f'<a href="/week/{x["week"]}?edition={x["edition"]}">{x["week"]} ed.{x["edition"]} '
                              f'({x["status"]})</a>' for x in snaps) or \
            "not in any weekly digest sample"
        fields = [("Source", config.SOURCE_LABEL[r["source"]]), ("Time", r["ts"]), ("Week", r["week"]),
                  ("Rating", r["rating"]), ("Store / platform", r["store"] or r["platform"]),
                  ("Channel", r["channel"]), ("Support category (agent's tag)",
                                              f'{r["category_l1"]} / {r["category_l2"]}' if r["source"] == "chat" else None),
                  ("App version", r["app_version"]), ("Release (joined on version)", r["release_id"]),
                  ("Version status", r["version_status"]), ("Data repairs on import", r["issues"])]
        f_html = "".join(f"<tr><th>{e(k)}</th><td>{e(v)}</td></tr>" for k, v in fields if v not in (None, ""))
        opts = "".join(f'<option value="{tid}">{e(t["label"])}</option>' for tid, t in self.topics.items())
        body = (f'<h1>Record {e(rid)}</h1>{f"<div class=banner okb>{e(msg)}</div>" if msg else ""}'
                f'<blockquote class="full">{shown}</blockquote><table class="kv">{f_html}</table>'
                f'<h2>Automatic classification</h2><ul>{ev_html}</ul><p class="muted small">In digest samples: '
                f'{snap_html}</p><h2>Analyst correction</h2>'
                f'{"<ul>" + corr_html + "</ul>" if corr_html else "<p class=muted>No corrections.</p>"}'
                f'<form method="post" action="/record/{e(rid)}/correct" class="decide"><select name="action">'
                f'<option value="add">Add topic</option><option value="remove">Remove topic</option></select>'
                f'<select name="topic">{opts}</select><input name="analyst" placeholder="Analyst" required>'
                f'<input name="reason" placeholder="Reason (required)" required class="wide"><button>Save '
                f'correction</button></form><p class="muted small">The automatic assignment is kept for evaluation. '
                f'A correction enters the next edition when Product Ops publishes it from the digest page.</p>')
        return self.page(f"Record {rid}", body)

    @_closes_connections
    def audit_page(self, week: str | None) -> str:
        c = self.conn()
        weeks = self.weeks(c)
        week = week if week in weeks else weeks[-1]
        snap = digest.latest_edition(c, week, published_only=True) or digest.latest_edition(c, week)
        items = c.execute("SELECT ai.stratum, sm.source, sm.record_id, sm.status, sm.near_miss, sm.record_json, "
                          "(SELECT GROUP_CONCAT(topic) FROM snapshot_assignment sa WHERE sa.snapshot_id=sm.snapshot_id "
                          "AND sa.record_id=sm.record_id AND sa.origin IN ('rule','model')) AS topics FROM audit_item ai JOIN "
                          "snapshot_member sm ON sm.snapshot_id=ai.snapshot_id AND sm.record_id=ai.record_id WHERE "
                          "ai.snapshot_id=? ORDER BY ai.stratum, sm.source", (snap["snapshot_id"],)).fetchall()
        unresolved = c.execute("SELECT COUNT(*) FROM snapshot_member WHERE snapshot_id=? AND COALESCE(near_miss,'')!=''",
                               (snap["snapshot_id"],)).fetchone()[0]
        lis = "".join(f'<li class="quote"><div class="qmeta"><span class="chip">{e(i["stratum"])}</span> '
                      f'<a href="/record/{e(i["record_id"])}">{e(i["record_id"])}</a> · {e(config.SOURCE_LABEL[i["source"]])}'
                      f' · automatic: <b>{e(i["topics"] or STATUS_LABEL.get(i["status"], i["status"]))}</b>'
                      f'{" (partial: " + e(i["near_miss"]) + ")" if i["near_miss"] else ""}</div>'
                      f'<blockquote>{e(json.loads(i["record_json"] or "{}").get("text")) or "<span class=muted>(empty)</span>"}'
                      f'</blockquote></li>' for i in items)
        minutes = len(items) * config.AUDIT_MINUTES_PER_RECORD
        body = (f'<h1>Audit queue · week {e(week)}, edition {snap["edition"]}</h1>'
                f'<p class="muted">Unresolved automatically this week: {unresolved} sampled records with partial evidence. '
                f'In the human queue: {len(items)} records (all strata). The two numbers are kept apart: the queue is '
                f'capped by the analyst budget, the unresolved volume is not.</p>'
                f'<p>{len(items)} records × {config.AUDIT_MINUTES_PER_RECORD} min '
                f'= {minutes:.0f} min of analyst time, assumed rate, not measured (budget {config.AUDIT_BUDGET_PER_WEEK} records = '
                f'{config.AUDIT_BUDGET_PER_WEEK * config.AUDIT_MINUTES_PER_RECORD / 60:.0f} h). Three strata per '
                f'source: partial-evidence records, a random draw of assigned records (finds confident mistakes) and '
                f'a random draw of unassigned ones (finds misses). Open a record to correct it.</p>'
                f'<ol class="quotes">{lis}</ol>')
        return self.page("Audit", body, "audit")

    @_closes_connections
    def decisions_page(self) -> str:
        c = self.conn()
        rows = c.execute("SELECT * FROM decision ORDER BY decision_id DESC").fetchall()
        tr = "".join(f'<tr><td>{e(d["created_at"][:16])}</td><td><a href="/week/{d["week"]}/topic/{d["topic"]}?source='
                     f'{d["source"]}&edition={d["edition"]}">{e(d["week"])} ed.{d["edition"]}</a></td>'
                     f'<td>{e(self.topic_label(d["topic"]))}</td><td>{e(config.SOURCE_LABEL.get(d["source"], ""))}</td>'
                     f'<td><span class="dec {d["decision"]}">{e(d["decision"])}</span></td><td>{e(d["reason"])}</td>'
                     f'<td>{e(d["lead"])}</td></tr>' for d in rows)
        body = ('<h1>Decision log</h1><p class="muted">Every decision is keyed to the digest edition and the evidence '
                'the lead saw.</p>' + (f'<div class="tablewrap"><table class="log"><tr><th>When</th><th>Digest</th><th>Topic</th><th>Source</th>'
                                       f'<th>Decision</th><th>Reason</th><th>Lead</th></tr>{tr}</table></div>'
                                       if tr else '<p>No decisions recorded yet.</p>'))
        return self.page("Decisions", body, "decisions")

    @_closes_connections
    def data_page(self) -> str:
        c = self.conn()
        b = c.execute("SELECT * FROM import_batch").fetchall()
        brows = "".join(f'<tr><td>{e(x["file"])}</td><td>{x["rows_read"]:,}</td><td>{x["rows_loaded"]:,}</td>'
                        f'<td>{x["rows_duplicate"]}</td><td>{x["rows_quarantined"]}</td><td>{x["rows_repaired"]}</td>'
                        f'<td>{e((x["coverage_start"] or "")[:10])} to {e((x["coverage_end"] or "")[:10])} '
                        f'<span class="muted small">(end exclusive; {e(x["coverage_declared_by"])})</span></td>'
                        f'<td>{e(x["cutoff"])}</td><td>{e(x["imported_at"])}</td>'
                        f'<td class="mono">{e(x["sha256"][:16])}…</td></tr>' for x in b)
        q = c.execute("SELECT source, reason, COUNT(*) n FROM quarantine GROUP BY 1,2").fetchall()
        qrows = "".join(f"<li>{e(x['source'])}: {e(x['reason'])} — {x['n']}</li>" for x in q)
        vs = c.execute("SELECT source, version_status, COUNT(*) n FROM record GROUP BY 1,2 ORDER BY 1,3 DESC").fetchall()
        vrows = "".join(f"<li>{e(config.SOURCE_LABEL[x['source']])}: {e(x['version_status'])} — {x['n']:,}</li>" for x in vs)
        res_md = RESULTS / "results.md"
        fail_md = RESULTS / "known_failures.md"
        results = (f'<pre class="md">{e(res_md.read_text(encoding="utf-8"))}</pre>' if res_md.exists() else
                   '<p class="muted">No evaluation results yet: run <code>python evaluation/evaluate.py</code>.</p>')
        fails = (f'<details><summary>Known failures, grouped by cause</summary><pre class="md">'
                 f'{e(fail_md.read_text(encoding="utf-8"))}</pre></details>' if fail_md.exists() else "")
        body = (f'<h1>Data & evaluation</h1><h2>Import</h2><div class="tablewrap"><table class="log"><tr><th>File</th><th>Read</th><th>Loaded'
                f'</th><th>Duplicates dropped</th><th>Quarantined</th><th>Repaired</th><th>Declared coverage</th>'
                f'<th>Last record</th><th>Imported</th><th>SHA-256</th></tr>{brows}</table></div><p>Quarantine reasons:</p><ul>{qrows or "<li>none</li>"}</ul>'
                f'<p>Release join:</p><ul>{vrows}</ul><h2>Evaluation: fresh test v2, consumed test v1, pilot</h2>{results}{fails}')
        return self.page("Data & evaluation", body, "data")

    @_closes_connections
    def search_page(self, q: str) -> str:
        c = self.conn()
        q = (q or "").strip()
        if re.fullmatch(r"(rv|ch)?[0-9a-f]{7,9}", q):
            return None
        rows = c.execute("SELECT record_id, source, ts, text FROM record WHERE text LIKE ? ORDER BY ts DESC LIMIT 100",
                         (f"%{q}%",)).fetchall() if q else []
        lis = "".join(f'<li><a href="/record/{e(r["record_id"])}">{e(r["record_id"])}</a> · {e(r["ts"][:10])} · '
                      f'{e(config.SOURCE_LABEL[r["source"]])} — {e(r["text"][:160])}</li>' for r in rows)
        return self.page("Search", f'<h1>Search “{e(q)}”</h1><p class="muted">Latest 100 matches.</p><ul>{lis}</ul>')

    # ------------------------------------------------------------------ writes
    @_closes_connections
    def publish(self, week: str, simulate: str | None) -> None:
        with _write_lock:
            c = self.conn()
            digest.build_snapshot(c, week, self.classifier, simulate_late_feed=simulate if simulate in config.SOURCES
                                  else None, note=("simulated late export of " + simulate) if simulate else
                                  "revised edition with analyst corrections")

    @_closes_connections
    def decide(self, form: dict) -> str:
        c = self.conn()
        snap = c.execute("SELECT * FROM snapshot WHERE snapshot_id=?", (int(form["snapshot_id"]),)).fetchone()
        if not snap or form.get("decision") not in ("act", "investigate", "defer") or form.get("topic") not in self.topics:
            raise ValueError("invalid decision")
        reason, lead = form.get("reason", "").strip(), form.get("lead", "").strip()
        if not reason or not lead:
            raise ValueError("reason and lead are required")
        with _write_lock, c:
            c.execute("INSERT INTO decision(snapshot_id,week,edition,source,topic,decision,reason,lead,created_at) "
                      "VALUES(?,?,?,?,?,?,?,?,?)", (snap["snapshot_id"], snap["week"], snap["edition"],
                                                    form.get("source", ""), form["topic"], form["decision"], reason,
                                                    lead, dt.datetime.now().isoformat(timespec="seconds")))
        return f'/week/{snap["week"]}/topic/{form["topic"]}?source={form.get("source", "review")}&edition={snap["edition"]}'

    @_closes_connections
    def correct(self, rid: str, form: dict) -> None:
        c = self.conn()
        if not c.execute("SELECT 1 FROM record WHERE record_id=?", (rid,)).fetchone():
            raise ValueError("unknown record")
        if form.get("action") not in ("add", "remove") or form.get("topic") not in self.topics:
            raise ValueError("invalid correction")
        reason, analyst = form.get("reason", "").strip(), form.get("analyst", "").strip()
        if not reason or not analyst:
            raise ValueError("reason and analyst are required")
        with _write_lock, c:
            c.execute("INSERT INTO correction(record_id,topic,action,reason,analyst,created_at) VALUES(?,?,?,?,?,?)",
                      (rid, form["topic"], form["action"], reason, analyst,
                       dt.datetime.now().isoformat(timespec="seconds")))


def make_handler(app: App):
    class Handler(BaseHTTPRequestHandler):
        server_version = "NimbusDigest/1.0"

        def log_message(self, fmt, *args):   # keep the console quiet
            pass

        def _send(self, status, body: bytes, ctype="text/html; charset=utf-8"):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _redirect(self, to: str):
            self.send_response(HTTPStatus.SEE_OTHER)
            self.send_header("Location", to)
            self.end_headers()

        def do_GET(self):
            u = urllib.parse.urlsplit(self.path)
            qs = dict(urllib.parse.parse_qsl(u.query))
            p = u.path
            try:
                if p == "/":
                    return self._send(200, app.digest_page(None).encode())
                if p.startswith("/static/"):
                    f = (STATIC / p[len("/static/"):]).resolve()
                    if STATIC.resolve() in f.parents and f.exists():
                        return self._send(200, f.read_bytes(), "text/css; charset=utf-8")
                    return self._send(404, b"not found", "text/plain")
                if p == "/go":
                    return self._redirect(f"/week/{urllib.parse.quote(qs.get('week', ''))}")
                m = re.fullmatch(r"/week/(\d{4}-\d\d-\d\d)", p)
                if m:
                    ed = int(qs["edition"]) if qs.get("edition", "").isdigit() else None
                    return self._send(200, app.digest_page(m.group(1), ed).encode())
                m = re.fullmatch(r"/week/(\d{4}-\d\d-\d\d)/topic/([a-z_]+)", p)
                if m:
                    ed = int(qs["edition"]) if qs.get("edition", "").isdigit() else None
                    return self._send(200, app.topic_page(m.group(1), m.group(2), qs.get("source", "review"), ed).encode())
                m = re.fullmatch(r"/week/(\d{4}-\d\d-\d\d)/audit", p)
                if m or p == "/audit":
                    return self._send(200, app.audit_page(m.group(1) if m else None).encode())
                m = re.fullmatch(r"/record/([A-Za-z0-9]+)", p)
                if m:
                    return self._send(200, app.record_page(m.group(1), qs.get("msg", "")).encode())
                if p == "/trends":
                    return self._send(200, app.trends_page().encode())
                if p == "/decisions":
                    return self._send(200, app.decisions_page().encode())
                if p == "/data":
                    return self._send(200, app.data_page().encode())
                if p == "/search":
                    q = qs.get("q", "").strip()
                    out = app.search_page(q)
                    return self._redirect(f"/record/{urllib.parse.quote(q)}") if out is None else \
                        self._send(200, out.encode())
                if p == "/health":
                    return self._send(200, b"ok", "text/plain")
                return self._send(404, app.page("Not found", "<p>Page not found.</p>").encode())
            except Exception as exc:   # show the failure instead of a dropped connection
                return self._send(500, app.page("Error", f"<p>Something failed: {e(exc)}</p>").encode())

        def do_POST(self):
            u = urllib.parse.urlsplit(self.path)
            n = int(self.headers.get("Content-Length") or 0)
            form = dict(urllib.parse.parse_qsl(self.rfile.read(n).decode("utf-8")))
            try:
                m = re.fullmatch(r"/week/(\d{4}-\d\d-\d\d)/publish", u.path)
                if m:
                    app.publish(m.group(1), form.get("simulate"))
                    return self._redirect(f"/week/{m.group(1)}")
                if u.path == "/decide":
                    return self._redirect(app.decide(form))
                m = re.fullmatch(r"/record/([A-Za-z0-9]+)/correct", u.path)
                if m:
                    app.correct(m.group(1), form)
                    msg = "Correction saved. It enters the next edition: publish a revised edition from the digest page."
                    return self._redirect(f"/record/{m.group(1)}?msg={urllib.parse.quote(msg)}")
                return self._send(404, b"not found", "text/plain")
            except (ValueError, KeyError) as exc:
                return self._send(400, app.page("Not saved", f"<p>Not saved: {e(exc)}. Go back and complete the "
                                                              f"form.</p>").encode())

    return Handler


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128     # the default backlog of 5 resets connections when 12 leads open pages at once


def serve(host: str, port: int, app: App) -> ThreadingHTTPServer:
    return _Server((host, port), make_handler(app))
