"""Group every error of the scored run by cause and write results/known_failures.md.

The cause of each error was assigned by reading it after the single test scoring.
No rule was changed afterwards: the v1.0.0 numbers in results.md stay the claim.
"""
from __future__ import annotations

import csv
import sqlite3
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "evaluation" / "results"

CAUSES = {
    "P1": ("Phrase gap: customer asks for confirmation that a payment went through",
           "The codebook counts a payment whose status stayed unclear; the rules only knew 'restart the app to "
           "see if my payment went through'. Partial evidence was detected, so these records are routed to the "
           "analyst audit queue.",
           "v1.1 candidate rule `confirmation that my payment ... went through`, with the counterexample "
           "'Where can I download a receipt for my payment?'"),
    "P2": ("Phrase gap: the biller did not receive the payment / it took days to arrive",
           "Delivery-side wording ('they did not receive my payment', 'took 8 days to arrive') has no stall verb.",
           "v1.1 candidate rule for 'did not receive my payment' and 'payment to X took N days to arrive'; "
           "counterexample: 'transfer to a bank account takes 2 days' (Transfers)."),
    "P3": ("Codebook boundary: a failed payment while the money is held",
           "Codebook v1.0 says a failed payment without a pending state is other_issue, but also that money taken "
           "while the payment shows pending counts. The stand-in labelers read 'money is still held' as pending; "
           "the rules followed the exclusion.",
           "Codebook v1.1: 'money held after a failed payment' = payment_stuck; then a matching rule. Needs two "
           "human reviewers to settle before it changes a count."),
    "P4": ("Paraphrase outside the phrase list",
           "Wording not seen in development data ('kill the app three times', 'money was taken but the payment "
           "never went through', 'the spinner kept spinning after I confirmed', 'offer said 10% back, got "
           "nothing', 'where can I find parking').",
           "Logged with examples. This is the recurring-language-variation signal the plan names as the trigger "
           "to compare a learned classifier (local TF-IDF with abstention) on the same partitions."),
    "P5": ("Sarcasm or irony without a topic word",
           "'Great update, now paying a bill is a treasure hunt', 'Nimbus Plus. Plus for whom?'",
           "Left to the analyst audit; rules do not try to read irony."),
    "B1": ("Rule bug: negation check looked across a sentence boundary",
           "'not happy. payment stuck as pending...' - the 'not' of the previous sentence cancelled the match.",
           "Fix designed for v1.1: limit the negation window to the matched sentence; regression test added "
           "as an expected failure until v1.1 ships."),
    "B2": ("Rule bug: an exclusion was too broad",
           "HN1 excludes sentences with 'biller' to keep search-quality complaints out, which also dropped "
           "'I can't find my saved billers on the new home screen'.",
           "Fix designed for v1.1: exclude only 'search ... biller' / 'list of billers' phrasing."),
    "C1": ("Codebook boundary: a cashback question followed by a complaint",
           "'When is pending cashback paid out? ... $135 less than I was promised' - the codebook calls the "
           "question no_issue but the labeler read the second sentence as a complaint.",
           "Codebook v1.1 clarification; human adjudication."),
    "C2": ("Labeler judgement: one complaint read as one topic, rules gave two",
           "'cashback ... not credited, only $2 came' next to 'I want the old conditions back': the labeler "
           "judged it a rules complaint only.",
           "Kept as is: both readings are defensible; logged for the codebook review."),
    "C3": ("Labeler inconsistency between stand-ins",
           "'parking session did not start ... it went through in the end' was other_issue for one stand-in "
           "and payment_stuck for another on the same pattern.",
           "Counted against the rules as labeled. This is why the README asks a teammate to spot-check labels."),
    "C4": ("Codebook silent",
           "'Icons all look the same now' and 'Where did my recent searches go?' are not settled by v1.0.",
           "Codebook v1.1 decision needed (both relate to the Home redesign)."),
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


def main() -> None:
    errs = []
    for name in ("test", "pilot"):
        with open(RES / f"errors_{name}.csv", newline="", encoding="utf-8") as f:
            errs += [dict(r, set=name) for r in csv.DictReader(f)]
    missing = [(e["record_id"], e["topic"]) for e in errs if (e["record_id"], e["topic"]) not in ASSIGN]
    if missing:
        raise SystemExit(f"Unassigned errors: {missing}")
    db = ROOT / "var" / "nimbus.sqlite3"
    routed = {}
    if db.exists():
        c = sqlite3.connect(str(db))
        for e in errs:
            row = c.execute("SELECT s.week, a.stratum FROM audit_item a JOIN snapshot s USING(snapshot_id) "
                            "WHERE a.record_id=? AND s.edition=1", (e["record_id"],)).fetchone()
            insample = c.execute("SELECT COUNT(*) FROM snapshot_member WHERE record_id=?", (e["record_id"],)).fetchone()[0]
            routed[e["record_id"]] = (row, insample)
    by = defaultdict(list)
    for e in errs:
        by[ASSIGN[(e["record_id"], e["topic"])]].append(e)
    n_test = sum(1 for e in errs if e["set"] == "test")
    n_pilot = len(errs) - n_test
    in_sample = sum(1 for e in errs if routed.get(e["record_id"], (None, 0))[1])
    to_audit = sum(1 for e in errs if routed.get(e["record_id"], (None, 0))[0])
    out = ["# Known failures, grouped by cause", "",
           f"Errors of rules v1.0.0 on the frozen test set ({n_test}: "
           f"{sum(1 for e in errs if e['set'] == 'test' and e['error'] == 'FN')} missed, "
           f"{sum(1 for e in errs if e['set'] == 'test' and e['error'] == 'FP')} wrong) and on the pilot sample "
           f"({n_pilot}). Causes were assigned after the single scoring run; no rule was changed afterwards, so "
           f"the numbers in `results.md` stay the claim. Fixes below are designed for v1.1 and need a fresh, "
           f"untouched labeled sample before any new accuracy claim.", "",
           f"**What happens to a failure in the product.** {in_sample} of the {len(errs)} error records fell into a "
           f"weekly digest sample; {to_audit} of those were put in that week's analyst audit queue automatically "
           f"(partial-evidence records always are; the rest by the random strata). The analyst opens the record, "
           f"adds or removes the topic with a reason, and Product Ops publishes a revised edition; the automatic "
           f"prediction is kept for evaluation. Errors outside the audit draw stay in the digest until a lead or "
           f"analyst spots them on the quote page.", "",
           "| Cause | Test | Pilot | What was done |", "|---|---|---|---|"]
    for k, (title, _why, action) in CAUSES.items():
        t = sum(1 for e in by[k] if e["set"] == "test")
        p = sum(1 for e in by[k] if e["set"] == "pilot")
        out.append(f"| {k} · {title} | {t} | {p} | {action} |")
    out.append(f"| **Total** | **{n_test}** | **{n_pilot}** | |")
    out.append("")
    for k, (title, why, action) in CAUSES.items():
        out.append(f"## {k} · {title}\n\n{why}\n\n**Action:** {action}\n")
        for e in by[k]:
            r = routed.get(e["record_id"], (None, 0))
            where = (f"audit queue {r[0][0]} ({r[0][1]})" if r[0] else
                     ("in a digest sample, not in the audit draw" if r[1] else "not in a weekly digest sample"))
            text = e["text"] if len(e["text"]) <= 220 else e["text"][:217] + "..."
            out.append(f"- `{e['record_id']}` · {e['set']} · {e['source']} · {e['error']} {e['topic']} · "
                       f"app said: {e['pred_topics'] or e['pred_status']} · {where}  \n  “{text}”")
        out.append("")
    (RES / "known_failures.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out[:22]))


if __name__ == "__main__":
    main()
