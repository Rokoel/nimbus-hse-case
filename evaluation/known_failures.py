"""Group every evaluation error by cause and write results/known_failures.md.

Two parts:
  * rules v1.1 on the fresh test v2: causes assigned by reading the errors after the single scoring;
    nothing was changed afterwards, so the v2 numbers in results.md stay the claim.
  * rules v1.0 on test v1 and pilot v1 (history): what each cause was and what v1.1 did about it.
    "v1.1 now" re-runs the current rules on those records; they are development data, so this is not a test.
"""
from __future__ import annotations

import csv
import json
import sqlite3
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "evaluation" / "results"
sys.path.insert(0, str(ROOT))
from nimbus import build, config  # noqa: E402
from nimbus.classify import Classifier  # noqa: E402

CAUSES = {
    "P1": ("Phrase gap: customer asks for confirmation that a payment went through",
           "The codebook counts a payment whose status stayed unclear; the rules only knew 'restart the app to "
           "see if my payment went through'. Partial evidence was detected, so these records are routed to the "
           "analyst audit queue.",
           'Fixed in v1.1: rule PS8 (confirmation requests) and a wider PS6 (kill or close the app to check).'),
    "P2": ("Phrase gap: the biller did not receive the payment / it took days to arrive",
           "Delivery-side wording ('they did not receive my payment', 'took 8 days to arrive') has no stall verb.",
           'Fixed in v1.1: rules PS9 (payee says nothing arrived) and PS10 (payment took N days to arrive).'),
    "P3": ("Codebook boundary: a failed payment while the money is held",
           "Codebook v1.0 says a failed payment without a pending state is other_issue, but also that money taken "
           "while the payment shows pending counts. The stand-in labelers read 'money is still held' as pending; "
           "the rules followed the exclusion.",
           'Codebook v1.1 settles it: money held after a failed payment counts. Rule PS11.'),
    "P4": ("Paraphrase outside the phrase list",
           "Wording not seen in development data ('kill the app three times', 'money was taken but the payment "
           "never went through', 'the spinner kept spinning after I confirmed', 'offer said 10% back, got "
           "nothing', 'where can I find parking').",
           "Partly fixed in v1.1 (PS11 money taken without the payment going through, PS6 kill the app, PS12 spinner after confirming, CM5 'N% back, got nothing', HN12 'where can I find X after the update'). Paraphrase stays the rules' known weakness; the candidate comparison (candidates.md) found TF-IDF weaker still."),
    "P5": ("Sarcasm or irony without a topic word",
           "'Great update, now paying a bill is a treasure hunt', 'Nimbus Plus. Plus for whom?'",
           "v1.1 rules HN13 ('treasure hunt') and CR10 ('plus for whom'); irony in general is left to the audit queue."),
    "B1": ("Rule bug: negation check looked across a sentence boundary",
           "'not happy. payment stuck as pending...' - the 'not' of the previous sentence cancelled the match.",
           'Fixed in v1.1: the negation window stays inside the matched sentence; the regression test now passes.'),
    "B2": ("Rule bug: an exclusion was too broad",
           "HN1 excludes sentences with 'biller' to keep search-quality complaints out, which also dropped "
           "'I can't find my saved billers on the new home screen'.",
           "Fixed in v1.1: saved billers are no longer excluded; 'list of billers' and search phrasing still are."),
    "C1": ("Codebook boundary: a cashback question followed by a complaint",
           "'When is pending cashback paid out? ... $135 less than I was promised' - the codebook calls the "
           "question no_issue but the labeler read the second sentence as a complaint.",
           'Codebook v1.1: a pending-cashback question that complains about a shortfall counts. Rule CM6.'),
    "C2": ("Labeler judgement: one complaint read as one topic, rules gave two",
           "'cashback ... not credited, only $2 came' next to 'I want the old conditions back': the labeler "
           "judged it a rules complaint only.",
           'Unchanged: both readings are defensible under the codebook.'),
    "C3": ("Labeler inconsistency between stand-ins",
           "'parking session did not start ... it went through in the end' was other_issue for one stand-in "
           "and payment_stuck for another on the same pattern.",
           "Still open: 'parking session did not start' is not settled by codebook v1.1, so no rule was added."),
    "C4": ("Codebook silent",
           "'Icons all look the same now' and 'Where did my recent searches go?' are not settled by v1.0.",
           "Codebook v1.1: clutter and disappeared items count (rule HN14); 'recent searches' now counts."),
}

ASSIGN = {
    ("ch942bb02", "payment_stuck"): "P1", ("chc89d810", "payment_stuck"): "P1", ("ch48903b6", "payment_stuck"): "P1",
    ("chce4ddee", "payment_stuck"): "P1", ("ch8764025", "payment_stuck"): "P1", ("chd137ee0", "payment_stuck"): "P1",
    ("ch499c716", "payment_stuck"): "P1",
    ("ch894e5b2", "payment_stuck"): "P2", ("ch2629486", "payment_stuck"): "P2", ("rvddaa5a2", "payment_stuck"): "P2",
    ("rvd81ecf8", "payment_stuck"): "P2", ("rvdd7dc3c", "payment_stuck"): "P2",
    ("ch1d0793b", "payment_stuck"): "P3", ("ch8e7a09f", "payment_stuck"): "P3", ("ch7bab99d", "payment_stuck"): "P3",
    ("ch2f080df", "payment_stuck"): "P3", ("ch5b18a33", "payment_stuck"): "P3", ("ch66ebcf8", "payment_stuck"): "P3",
    ("rv8aab7c0", "payment_stuck"): "P4", ("rv6307f06", "payment_stuck"): "P4", ("chd1c8856", "payment_stuck"): "P4",
    ("rv5b8a926", "cashback_missing"): "P4", ("ch8579916", "home_navigation"): "P4",
    ("rvdbebfc9", "home_navigation"): "P5", ("rvadd65b2", "cashback_rules"): "P5",
    ("rv19119d8", "payment_stuck"): "B1",
    ("ch48903b6", "home_navigation"): "B2",
    ("ch077dfa0", "cashback_missing"): "C1", ("ch88c8c89", "cashback_missing"): "C1",
    ("ch79d1de1", "cashback_missing"): "C2",
    ("ch259963d", "payment_stuck"): "C3",
    ("rv2f2724c", "home_navigation"): "C4", ("rv468f433", "home_navigation"): "C4",
}


# Fresh test v2: causes are filled in after the single scoring (see the module docstring). The actions were brought
# up to date after codebook v1.2 was ratified and the second-reader spot-check (results/spotcheck_v2_codex.md).
FROZEN = 'Not applied: rules v1.1 stay the frozen baseline (CODEBOOK_V1_2_DECISION_RU.md) and the v2 test is consumed for them, so a rules change needs another untouched sample.'
CAUSES_V2 = {
    "V1": ("Rules-change wording not in the phrase list",
           "Chats that compare this month's cashback with the usual amount ('it is usually around $25'), say "
           "'nobody warned us', or drop the article the rules expect ('nobody told me about $10 cap'); reviews that "
           "say 'the cashback is a joke now' or 'changed the categories in the small print'. In most of these chats "
           "the missing-cashback complaint was found and only the rules complaint was missed.",
           "Rules candidates: 'usually around $X' comparison, 'nobody warned us', article-optional patterns (the "
           "pack drops articles systematically), 'cashback is a joke now', 'in the small print'. " + FROZEN + " "
           "Spot-check: the second model reader read ch3f08a95 and chf1cdfdb as cashback_missing only, as the app "
           "did; their v1.2 development labels keep both cashback topics, so the two stay open for a human "
           "reading. It agreed with the reference on the other seven."),
    "V2": ("Pending-cashback question with general frustration",
           "'When is pending cashback paid out? I am seriously thinking of closing the account.' Both readers "
           "counted these as complaints under codebook v1.1; the rule (CM6) only knew 'less than promised'.",
           "Settled by codebook v1.2 (ratified in CODEBOOK_V1_2_DECISION_RU.md): a pending-cashback question needs "
           "explicit evidence of a shortfall or delay, and frustration alone is not that. Under v1.2 none of the "
           "four is cashback_missing (development labels: three no_issue, one other_issue), as the app said; the "
           "second model reader agreed. The test stays scored under v1.1, the codebook its labels were made with. "
           "No rule is needed."),
    "V3": ("A payment returned after a week",
           "'A payment was returned after a week, why?' and 'biller not found, payment returned after a week'. "
           "The readers counted them (money stuck for days); the developer had read the codebook's 'wrong biller' "
           "exclusion as covering them and wrote no rule.",
           "Settled by codebook v1.2: a payment that came back only after days or weeks counts as payment_stuck, so "
           "the labels hold and these are misses of the rules; the second model reader agreed. " + FROZEN),
    "V4": ("'Went through in the end' after a named payment or purchase",
           "Codebook v1.1 counts a named payment that hung and went through in the end. No rule was written: in "
           "development data the same tail follows many unrelated complaints (transfers, maps, fees). One of these "
           "had partial evidence and went to the audit queue.",
           "Rules candidate: count the tail only when a payment, purchase, fuel, ticket or QuickPay word is in the "
           "same or the previous sentence; check precision on development data first. " + FROZEN + " Spot-check: "
           "the second model reader read ch89a5425, chf7e3ead and rv1890446 as other_issue, as the app did; their "
           "v1.2 development labels keep payment_stuck, so the three stay open for a human reading. It agreed with "
           "the reference on rv2a43cef."),
    "V5": ("Money held for a purchase without a 'failed' word",
           "'The transit ticket I bought does not open. $21 of my money is held.' Rule PS11 needs the word "
           "'failed' before 'held'.",
           "Rules candidate: '$X of my money is held' after a purchase. " + FROZEN + " Spot-check: the second "
           "model reader read ch6c1128d as other_issue, as the app did; its v1.2 development label keeps "
           "payment_stuck, so it stays open for a human reading."),
    "V6": ("Codebook boundary: 'Where can I download a receipt?'",
           "The two readers split; the adjudicator applied the clause on questions asking where an app feature "
           "lives. The developer had treated it as a how-to question (no_issue).",
           "Settled by codebook v1.2: a generic receipt-download question is a how-to request (no_issue), as the "
           "app said; the second model reader agreed. The test stays scored under v1.1, the codebook its labels "
           "were made with. Labels are not changed to fit predictions."),
}
ASSIGN_V2 = {
    **{(r, "cashback_rules"): "V1" for r in ("ch6b13d12", "chf1cdfdb", "ch3f08a95", "ch84c8312", "ch341379d",
                                             "che526a8d", "rv82bcd14", "rvb8ffcb2", "rvfdbfd05")},
    **{(r, "cashback_missing"): "V2" for r in ("chc552869", "chab2f0b3", "chb711239", "chd861a6a")},
    **{(r, "payment_stuck"): "V3" for r in ("ch342439f", "ch97f9fae", "ch49a534b", "rv20c0be0")},
    **{(r, "payment_stuck"): "V4" for r in ("rv2a43cef", "ch89a5425", "chf7e3ead", "rv1890446")},
    ("ch6c1128d", "payment_stuck"): "V5",
    **{(r, "home_navigation"): "V6" for r in ("cha4be3ce", "ch239e911")},
}


def read_errors(name: str) -> list:
    path = RES / f"errors_{name}.csv"
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return [dict(r, set=name) for r in csv.DictReader(f)]


def short(text: str) -> str:
    return text if len(text) <= 220 else text[:217] + "..."


def routing(errs: list) -> dict:
    """Where each record sits in the product built from the current rules (digest sample, audit queue)."""
    out = {}
    path = config.DB_PATH
    current = Classifier().version
    frozen = None
    if path.exists():
        row = sqlite3.connect(str(path)).execute("SELECT taxonomy_version FROM snapshot WHERE edition=1 LIMIT 1")
        frozen = (row.fetchone() or [None])[0]
    if frozen != current:   # editions frozen by older rules: route with a fresh build of the current rules
        config.DB_PATH = Path(tempfile.mkdtemp()) / "routing.sqlite3"
        build.ensure_db(force=True, log=lambda *_: None).close()
        path, config.DB_PATH = config.DB_PATH, path
    c = sqlite3.connect(str(path))
    for e in errs:
        row = c.execute("SELECT s.week, a.stratum FROM audit_item a JOIN snapshot s USING(snapshot_id) "
                        "WHERE a.record_id=? AND s.edition=1", (e["record_id"],)).fetchone()
        n = c.execute("SELECT COUNT(*) FROM snapshot_member WHERE record_id=?", (e["record_id"],)).fetchone()[0]
        out[e["record_id"]] = (row, n)
    return out


def v2_part() -> list:
    errs = read_errors("test_v2")
    run = None
    lock = RES / "locks" / "test_v2.lock"
    if lock.exists():
        run = json.loads(lock.read_text(encoding="utf-8"))
    if not run:
        return ["## Rules v1.1 on the fresh test v2", "", "*Not scored yet.*", ""]
    missing = [(e["record_id"], e["topic"]) for e in errs if (e["record_id"], e["topic"]) not in ASSIGN_V2]
    if missing:
        raise SystemExit(f"Unassigned v2 errors: {missing}")
    where = routing(errs)
    by = defaultdict(list)
    for e in errs:
        by[ASSIGN_V2[(e["record_id"], e["topic"])]].append(e)
    fn = sum(e["error"] == "FN" for e in errs)
    out = ["## Rules v1.1 on the fresh test v2", "",
           f"{len(errs)} errors ({fn} missed, {len(errs) - fn} wrong) in run `{run['run_id']}`. Causes were assigned "
           "after that single scoring; no rule was changed afterwards. The actions take into account codebook v1.2, "
           "ratified in `CODEBOOK_V1_2_DECISION_RU.md`, and the second-reader spot-check "
           "(`spotcheck_v2_codex.md`: a model reader, not a human). The locked run and its v1.1 labels are "
           "unchanged.", "",
           "| Cause | Errors | What happens / what to do |", "|---|---|---|"]
    for k, (title, _why, action) in CAUSES_V2.items():
        out.append(f"| {k} · {title} | {len(by[k])} | {action} |")
    out.append("")
    for k, (title, why, action) in CAUSES_V2.items():
        out.append(f"### {k} · {title}\n\n{why}\n\n**Action:** {action}\n")
        for e in by[k]:
            r = where.get(e["record_id"], (None, 0))
            place = (f"audit queue {r[0][0]} ({r[0][1]})" if r[0] else
                     ("in a digest sample, not drawn for audit" if r[1] else "not in a weekly digest sample"))
            part = f" · partial evidence: {e['partial']}" if e.get("partial") else ""
            out.append(f"- `{e['record_id']}` · {e['source']} · {e['error']} {e['topic']} · app said: "
                       f"{e['pred_topics'] or e['pred_status']}{part} · {place}  \n  “{short(e['text'])}”")
        out.append("")
    return out


def v1_errors() -> list:
    """The v1.0 errors, read from the immutable v1.0 run records (later development runs do not replace them)."""
    out = []
    for name in ("test_v1", "pilot_v1"):
        runs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((RES / "runs").glob(f"{name}__*.json"))]
        v10 = [r for r in runs if r["versions"]["taxonomy_version"] == "1.0.0"]
        assert len(v10) == 1, (name, len(v10))
        out += [dict(e, set=name) for e in v10[0]["errors"]]
    return out


def v1_part() -> list:
    errs = v1_errors()
    missing = [(e["record_id"], e["topic"]) for e in errs if (e["record_id"], e["topic"]) not in ASSIGN]
    if missing:
        raise SystemExit(f"Unassigned v1 errors: {missing}")
    clf = Classifier()
    by = defaultdict(list)
    for e in errs:
        res = clf.classify(e["text"])
        e["now"] = ("handled" if (e["topic"] in res.topics) == (e["error"] == "FN") else "still wrong")
        by[ASSIGN[(e["record_id"], e["topic"])]].append(e)
    n_test = sum(e["set"] == "test_v1" for e in errs)
    out = ["## Rules v1.0 on test v1 and pilot v1 (history)", "",
           f"{n_test} errors on test v1 and {len(errs) - n_test} on pilot v1, scored once with rules v1.0. "
           f"*v1.1 now* re-runs the current rules ({clf.version}) on the same records against the same v1.0 labels. "
           "These records were read while writing v1.1, so this column shows what changed, not accuracy.", "",
           "| Cause | Test v1 | Pilot v1 | v1.1 now handles | What was done |", "|---|---|---|---|---|"]
    for k, (title, _why, action) in CAUSES.items():
        t = sum(e["set"] == "test_v1" for e in by[k])
        p = sum(e["set"] == "pilot_v1" for e in by[k])
        h = sum(e["now"] == "handled" for e in by[k])
        out.append(f"| {k} · {title} | {t} | {p} | {h} of {len(by[k])} | {action} |")
    out += [f"| **Total** | **{n_test}** | **{len(errs) - n_test}** | "
            f"**{sum(e['now'] == 'handled' for e in errs)} of {len(errs)}** | |", ""]
    for k, (title, why, action) in CAUSES.items():
        out.append(f"### {k} · {title}\n\n{why}\n\n**What was done:** {action}\n")
        for e in by[k]:
            out.append(f"- `{e['record_id']}` · {e['set']} · {e['source']} · {e['error']} {e['topic']} · v1.0 said: "
                       f"{e['pred_topics'] or e['pred_status']} · v1.1 now: {e['now']}  \n  “{short(e['text'])}”")
        out.append("")
    return out


def main() -> None:
    out = ["# Known failures, grouped by cause", "",
           "**What happens to a failure in the product.** A record with partial evidence for a topic goes to the "
           "week's audit queue automatically, also when another topic was found in the same message; random draws "
           "of assigned and unassigned records go there too. The analyst opens the record, adds or removes the topic "
           "with a reason, and Product Ops publishes a revised edition. Earlier editions and the automatic label are "
           "kept. Errors outside the audit draw stay in the digest until someone spots them on a quote page.", ""]
    out += v2_part() + v1_part()
    (RES / "known_failures.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out[:30]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # output has ≥, · and –: never fail on a cp1252 or ASCII console
    main()
