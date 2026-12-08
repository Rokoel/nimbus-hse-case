"""GigaChat development trial (CODEBOOK_V1_2_DECISION_RU.md, steps 3-4 and "Критерий решения").

Calls need API access and the team's approval to send cleaned record texts. Settings come from the environment:
  GIGACHAT_CREDENTIALS   authorization key (the Basic key); read here, never written or printed
  GIGACHAT_CREDENTIALS_FILE  or: a file outside the repository holding only that key
  GIGACHAT_SCOPE         GIGACHAT_API_PERS (default), GIGACHAT_API_B2B or GIGACHAT_API_CORP
  GIGACHAT_CA_FILE       the Russian Trusted Root CA file, if the system does not trust it
  GIGACHAT_MODEL         a model ID from `models` (or pass --model)

    python evaluation/gigachat_trial.py models                    # the models this account may use
    python evaluation/gigachat_trial.py probe                     # one synthetic message, no pack data
    python evaluation/gigachat_trial.py run VARIANT SUBSET [--limit N] [--model ID] [--retry-failed]
    python evaluation/gigachat_trial.py report [--price RUB_PER_1000_TOKENS]   # offline -> results/gigachat/
    python evaluation/gigachat_trial.py freeze VARIANT            # -> nimbus/models/gigachat.json
    python evaluation/gigachat_trial.py cache-weeks WEEK [WEEK ...]   # after freeze: answers for demo weeks

VARIANT: minimal | examples.  SUBSET: smoke | representative | enriched | all.

Declared design, fixed before any call:
* Records: the frozen development base (evaluation/dev_base.py), the same IDs, template groups and outer folds as
  rules v1.1 and TF-IDF. No reserved final-sample ID is sent, used as an example or used to choose the prompt.
* Request: the record's cleaned text only, one record per request, after the system prompt (nimbus/gigachat.py).
  Empty texts are answered locally. One request at a time (a personal key allows one).
* Variants: 'minimal' is the codebook v1.2 instruction. 'examples' adds labeled examples; for a record in outer
  fold f they come only from the other folds (its training part), one per slot in EXAMPLE_SLOTS, the eligible
  record with the lowest sha256('example|' + id), one per template group, at most 400 characters.
* Answers: structured output, validated (IDs, no duplicates, every quote in the text, one residual when there is no
  topic). Up to 3 attempts; a retry after an invalid answer sends that answer back with the validator's reason
  (gigachat.REPAIR, its hash stored with every answer), a retry after an empty answer or an API error repeats the
  request. Then the record keeps the status 'invalid' or 'api_error', which counts as a miss
  for every topic it has (an FN), never as a negative. A 402 (tokens used up) stops the run.
* Report: the eight topic x source rows on representative records (TP, FP, FN, precision, recall, positives),
  with the enriched set separately; paired errors against rules v1.1 and TF-IDF (out-of-fold) on the same IDs;
  share of failed answers; tokens, time and attempts. Pass: precision >= 90%, recall >= 80%, >= 20 positives.
* Choice: the variant with more passing cells; on a tie, fewer failed answers, then fewer tokens. `freeze` fixes
  model, prompt, schema and parameters; the reserved sample is scored once, only if the frozen variant passes.
* Smoke subset (pipeline, cost and latency check, not a verdict): per source, the first 5 representative positives
  of each topic and the first 10 representative records without a topic, in sha256('trial|' + id) order.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evaluation"))
import dev_base  # noqa: E402
from nimbus import config, digest, gigachat as gc, ingest  # noqa: E402
from nimbus.classify import Classifier  # noqa: E402

OUT = ROOT / "evaluation" / "results" / "gigachat"
TFIDF_OOF = ROOT / "evaluation" / "results" / "tfidf" / "oof_predictions.csv"
TFIDF_ARM = "TF-IDF word+char"
TOPICS, SOURCES = list(gc.TOPICS), ["review", "chat"]
VARIANTS = ("minimal", "examples")
P_TARGET, R_TARGET, MIN_SUPPORT = 0.90, 0.80, 20
PAY = r"\b(?:pay|paid|payment|purchase|bill|fuel|ticket|parking|top[- ]?up)\w*"
EXAMPLE_SLOTS = [  # (name, pattern over the lowercased text, condition on the item)
    ("pending cashback, no shortfall or delay", r"pending cashback|cashback[^.?!]{0,40}pending",
     lambda it: "cashback_missing" not in it["gold"]),
    ("pending cashback with a shortfall or delay", r"pending cashback|cashback[^.?!]{0,40}pending",
     lambda it: "cashback_missing" in it["gold"]),
    ("payment returned only after a delay", r"\breturn(?:ed)?\b|\brefund", lambda it: "payment_stuck" in it["gold"]),
    ("ordinary refund or return", r"\breturn(?:ed)?\b|\brefund", lambda it: "payment_stuck" not in it["gold"]),
    ("receipt how-to question", r"receipt|statement", lambda it: "home_navigation" not in it["gold"]),
    ("receipt lost on the new Home", r"receipt|statement", lambda it: "home_navigation" in it["gold"]),
    ("both cashback topics", r"cashback", lambda it: {"cashback_missing", "cashback_rules"} <= it["gold"]),
    ("lower cashback because of the rules", r"cashback",
     lambda it: "cashback_rules" in it["gold"] and "cashback_missing" not in it["gold"]),
    ("review: a stuck payment", PAY, lambda it: it["source"] == "review" and "payment_stuck" in it["gold"]),
    ("review: a payment problem that is not stuck", PAY,
     lambda it: it["source"] == "review" and not it["gold"] and it["residual"] == "other_issue"),
]


def h(s: str) -> str:
    return gc.sha256(s)


def codebook_sha() -> str:
    return gc.sha256(dev_base.CODEBOOK.read_bytes())


def items_nonempty() -> list:
    items = [it for it in dev_base.load() if it["text"].strip()]
    reserve = dev_base.reserved_ids()
    assert not {it["id"] for it in items} & reserve, "a reserved ID is in the development base"
    return items


def examples_for(items: list, fold: int | None) -> list:
    """Labeled examples for a record of outer fold `fold` (None: the final prompt, from all development data)."""
    pool = sorted((it for it in items if (fold is None or it["outer"] != fold) and len(it["text"]) <= 400),
                  key=lambda it: h("example|" + it["id"]))
    reserve = dev_base.reserved_ids()
    chosen, groups = [], set()
    for name, pattern, cond in EXAMPLE_SLOTS:
        rx = re.compile(pattern)
        for it in pool:
            if it["group"] in groups or it["id"] in reserve or not rx.search(it["text"].lower()) or not cond(it):
                continue
            chosen.append({"id": it["id"], "slot": name, "text": it["text"], "topics": sorted(it["gold"]),
                           "residual": None if it["gold"] else it["residual"]})
            groups.add(it["group"])
            break
    return chosen


def prompts(items: list, variant: str) -> dict:
    """fold -> (system prompt, its sha256, example IDs). 'minimal' has one prompt for every fold."""
    out = {}
    for f in range(dev_base.OUTER):
        ex = examples_for(items, f) if variant == "examples" else []
        p = gc.system_prompt(ex)
        out[f] = (p, gc.sha256(p), [x["id"] for x in ex])
    return out


def subset(items: list, name: str) -> list:
    order = sorted(items, key=lambda it: h("trial|" + it["id"]))
    rep = [it for it in order if it["part"] == "history"]
    if name == "representative":
        return rep
    if name == "enriched":
        return [it for it in order if it["part"] == "enriched"]
    if name == "all":
        return order
    if name == "smoke":
        picked = []
        for s in SOURCES:
            for t in TOPICS:
                picked += [it for it in rep if it["source"] == s and t in it["gold"]][:5]
            picked += [it for it in rep if it["source"] == s and not it["gold"]][:10]
        seen = set()
        return [it for it in picked if not (it["id"] in seen or seen.add(it["id"]))]
    raise SystemExit(f"unknown subset {name!r}")


def params() -> dict:
    return dict(gc.DEFAULT_PARAMS)


def client_from_env() -> gc.GigaChatClient:
    key = os.environ.get("GIGACHAT_CREDENTIALS", "").strip()
    key_file = os.environ.get("GIGACHAT_CREDENTIALS_FILE", "").strip()
    if not key and key_file:
        path = Path(key_file).expanduser().resolve()
        if ROOT in path.parents:
            raise SystemExit("Keep the key file outside the repository.")
        key = path.read_text(encoding="utf-8").strip().removeprefix("GIGACHAT_CREDENTIALS=").strip("\"'")
    if not key:
        raise SystemExit("Set GIGACHAT_CREDENTIALS (the authorization key). Calls also need the team's approval to "
                         "send cleaned record texts (CODEBOOK_V1_2_DECISION_RU.md).")
    return gc.GigaChatClient(key, scope=os.environ.get("GIGACHAT_SCOPE", "GIGACHAT_API_PERS"),
                             ca_file=os.environ.get("GIGACHAT_CA_FILE") or None)


def model_from(args) -> str:
    m = getattr(args, "model", None) or os.environ.get("GIGACHAT_MODEL", "")
    if not m:
        raise SystemExit("Choose a model ID from `gigachat_trial.py models` (--model or GIGACHAT_MODEL).")
    return m


# ---------------------------------------------------------------- calls
def cmd_models(args) -> None:
    for m in client_from_env().models():
        print(m)


PROBE_TEXT = "My bill payment is still pending. My cashback for groceries never arrived."


def cmd_probe(args) -> None:
    """The decision's own example, not a pack record: checks auth, TLS, the schema and the validator."""
    e = gc.ask(client_from_env(), PROBE_TEXT, gc.system_prompt(), model_from(args), params())
    print(json.dumps({k: e[k] for k in ("status", "answer", "errors", "attempts", "usage", "seconds",
                                        "model_reported")}, indent=1, ensure_ascii=False))


def record_entry(it: dict, variant: str, fold, prompt_sha: str, model: str, prm: dict, ans: dict, cb: str) -> dict:
    return {"key": gc.cache_key(it["text"], cb, prompt_sha, model, prm), "record_id": it["id"],
            "variant": variant, "fold": fold, "prompt_sha256": prompt_sha, "model": model, "params": prm,
            "schema_sha256": gc.SCHEMA_SHA256, "codebook_sha256": cb,
            "text_sha256": gc.sha256(it["text"]), "created": dt.datetime.now().isoformat(timespec="seconds"),
            **ans}


def ask_all(todo: list, prompt_of, variant: str, model: str, retry_failed: bool, prm: dict | None = None,
            cb: str | None = None) -> None:
    """todo: items; prompt_of(item) -> (fold, prompt, prompt_sha). Appends every answer to the cache at once."""
    client, prm, cb = client_from_env(), prm or params(), cb or codebook_sha()
    cache = gc.load_cache()
    done = n = 0
    for it in todo:
        fold, prompt, psha = prompt_of(it)
        key = gc.cache_key(it["text"], cb, psha, model, prm)
        old = cache.get(key)
        if old and (old["status"] == "ok" or not retry_failed):
            continue
        try:
            ans = gc.ask(client, it["text"], prompt, model, prm)
        except gc.BudgetExhausted as exc:
            print(f"stopped: {exc}. {done} answers were saved; run again after the balance is topped up.")
            return
        gc.append_cache(record_entry(it, variant, fold, psha, model, prm, ans, cb))
        done += 1
        n += ans["status"] != "ok"
        if done % 10 == 0:
            print(f"  {done} answered ({n} without a valid answer)", flush=True)
    print(f"done: {done} new answers ({n} without a valid answer); cache {gc.CACHE.relative_to(ROOT)}")


def cmd_run(args) -> None:
    if args.variant not in VARIANTS:
        raise SystemExit(f"variant: {VARIANTS}")
    items = items_nonempty()
    model = model_from(args)
    pr = prompts(items, args.variant)
    todo = subset(items, args.subset)[:args.limit or None]
    print(f"{len(todo)} records, variant {args.variant}, model {model}; one request at a time")
    ask_all(todo, lambda it: (it["outer"], pr[it["outer"]][0], pr[it["outer"]][1]), args.variant, model,
            args.retry_failed)


# ---------------------------------------------------------------- report (offline)
def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (None, None)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - half), min(1.0, c + half))


def pct(v) -> str:
    return "-" if v is None else f"{v * 100:.0f}%"


def cells(items: list, pred: dict, part: str) -> dict:
    """pred: id -> set of topics, or None for a record without a valid answer (a miss for each of its topics)."""
    out = {}
    for s in SOURCES:
        for t in TOPICS:
            sel = [it for it in items if it["source"] == s and it["part"] == part and it["id"] in pred]
            tp = fp = fn = fn_err = 0
            for it in sel:
                g, p = t in it["gold"], pred[it["id"]]
                hit = p is not None and t in p
                tp += g and hit
                fp += (not g) and hit
                fn += g and not hit
                fn_err += g and p is None
            pos = tp + fn
            P = tp / (tp + fp) if tp + fp else None
            R = tp / pos if pos else None
            v = ("insufficient evidence" if P is None or R is None else "fail" if P < P_TARGET or R < R_TARGET else
                 "pass" if pos >= MIN_SUPPORT else "insufficient evidence")
            out[f"{s}/{t}"] = {"source": s, "topic": t, "scope": "topic", "positives": pos, "tp": tp, "fp": fp,
                               "fn": fn, "fn_no_answer": fn_err, "precision": P, "recall": R,
                               "precision_ci": wilson(tp, tp + fp), "recall_ci": wilson(tp, pos), "verdict": v}
    return out


def reference_predictions(items: list) -> dict:
    rules = Classifier()
    out = {"rules v1.1": {it["id"]: set(rules.classify(it["text"]).topics) for it in items}}
    if TFIDF_OOF.exists():
        tf = defaultdict(set)
        seen = set()
        with open(TFIDF_OOF, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["candidate"] == TFIDF_ARM:
                    seen.add(r["record_id"])
                    if r["decision"] == "positive":
                        tf[r["record_id"]].add(r["topic"])
        out[f"{TFIDF_ARM} (out-of-fold)"] = {k: tf.get(k, set()) for k in seen}
    return out


def cmd_report(args) -> None:
    items = items_nonempty()
    by_id = {it["id"]: it for it in items}
    cache = gc.load_cache()
    cb = codebook_sha()
    current = {v: {p[1] for p in prompts(items, v).values()} for v in VARIANTS}
    dev = [e for e in cache.values() if e.get("record_id") in by_id and e.get("variant") in VARIANTS]
    is_current = lambda e: (e["prompt_sha256"] in current[e["variant"]] and e.get("codebook_sha256") == cb
                            and e.get("schema_sha256") == gc.SCHEMA_SHA256
                            and e.get("repair_sha256") == gc.REPAIR_SHA256)
    combos = sorted({(e["variant"], e["model"], json.dumps(e["params"], sort_keys=True)) for e in dev
                     if is_current(e)})
    superseded, old_prompts = defaultdict(Counter), defaultdict(set)
    for e in dev:
        if not is_current(e):
            k = (e["variant"], e["model"], (e.get("schema_sha256") or "")[:8], (e.get("repair_sha256") or "none")[:8])
            superseded[k][e["status"]] += 1
            old_prompts[k].add(e["prompt_sha256"][:8])
    refs = reference_predictions(items)
    OUT.mkdir(parents=True, exist_ok=True)
    n_rep = sum(it["part"] == "history" for it in items)
    md = ["# GigaChat on development data", "",
          f"Generated {dt.datetime.now().isoformat(timespec='seconds')} by `evaluation/gigachat_trial.py report` "
          f"from `{gc.CACHE.relative_to(ROOT)}`. Records: the frozen development base "
          f"(`{dev_base.BASE.name}`, {n_rep} non-empty representative records, enriched set separately). A record "
          "without a valid answer counts as a miss for each of its topics. Design: the module docstring.", ""]
    manifest = {"created": dt.datetime.now().isoformat(timespec="seconds"),
                "development_base_sha256": gc.sha256(dev_base.BASE.read_bytes()), "codebook_sha256": cb,
                "schema_sha256": gc.SCHEMA_SHA256, "repair_sha256": gc.REPAIR_SHA256, "runs": []}
    rows_csv = []
    if not combos:
        md += ["**No answers yet** for the current prompt and schema. The trial needs API access and the team's "
               "approval to send cleaned texts; then `run VARIANT SUBSET` fills the cache and this report is "
               "regenerated offline.", ""]
    if superseded:
        md += ["Earlier runs with a superseded prompt, schema, repair turn or codebook (kept in the cache, not scored here; "
               "counts are answers, one per distinct text):", ""]
        md += [f"* {v} · {m} · schema {s} · repair turn {r} · prompts {', '.join(sorted(old_prompts[(v, m, s, r)]))}: "
               f"{sum(c.values())} answers, {c['ok']} valid, "
               f"{sum(c.values()) - c['ok']} without a valid answer "
               f"({100 * (sum(c.values()) - c['ok']) / sum(c.values()):.1f}%)"
               for (v, m, s, r), c in sorted(superseded.items())]
        md.append("")
        manifest["superseded_runs"] = [{"variant": v, "model": m, "schema_sha256_prefix": s,
                                        "repair_sha256_prefix": r, "prompt_sha256_prefixes": sorted(old_prompts[k]),
                                        "status": dict(c)}
                                       for k, c in sorted(superseded.items()) for v, m, s, r in [k]]
    for variant, model, prm_s in combos:
        prm = json.loads(prm_s)
        pr = prompts(items, variant)
        pred, entries = {}, {}
        for it in items:
            e = cache.get(gc.cache_key(it["text"], cb, pr[it["outer"]][1], model, prm))
            if e:
                entries[it["id"]] = e
                pred[it["id"]] = ({t["id"] for t in e["answer"]["topics"]} if e["status"] == "ok" else None)
        rep_ids = [it["id"] for it in items if it["part"] == "history"]
        cov = sum(k in pred for k in rep_ids)
        rep_cells, enr_cells = cells(items, pred, "history"), cells(items, pred, "enriched")
        st = Counter(e["status"] for e in entries.values())
        tok = Counter()
        for e in entries.values():
            tok.update({k: v for k, v in e.get("usage", {}).items() if isinstance(v, (int, float))})
        secs = [e["seconds"] for e in entries.values()]
        retried = sum(e["attempts"] > 1 for e in entries.values())
        n = len(entries)
        verdicts = Counter(c["verdict"] for c in rep_cells.values())
        md += [f"## {variant} · {model} · {prm_s}", "",
               f"Answered {n} development records ({cov} of {n_rep} representative"
               f"{'; partial, so no verdict' if cov < n_rep else ''}). Valid {st['ok']}, invalid {st['invalid']}, "
               f"API error {st['api_error']} (failed answers {100 * (n - st['ok']) / max(n, 1):.1f}%). "
               f"Retried {retried}. Tokens: {tok.get('total_tokens', 0):,} total, "
               f"{tok.get('total_tokens', 0) / max(n, 1):.0f} per record "
               f"(prompt {tok.get('prompt_tokens', 0):,}, completion {tok.get('completion_tokens', 0):,}, "
               f"cached {tok.get('precached_prompt_tokens', 0):,}). Time {sum(secs):.0f} s, "
               f"{sum(secs) / max(n, 1):.1f} s per record"
               + (f". Cost at {args.price} RUB per 1,000 tokens: {tok.get('total_tokens', 0) / 1000 * args.price:,.0f}"
                  f" RUB" if args.price else "") + ".", "",
               f"**{verdicts['pass']} of 8 cells pass** on the answered representative records.", "",
               "| Cell | Positives | TP | FP | FN (no answer) | Precision (95% CI) | Recall (95% CI) | Verdict |",
               "|---|---|---|---|---|---|---|---|"]
        for k, c in rep_cells.items():
            md.append(f"| {k} | {c['positives']} | {c['tp']} | {c['fp']} | {c['fn']} ({c['fn_no_answer']}) | "
                      f"{pct(c['precision'])} ({pct(c['precision_ci'][0])}–{pct(c['precision_ci'][1])}) | "
                      f"{pct(c['recall'])} ({pct(c['recall_ci'][0])}–{pct(c['recall_ci'][1])}) | {c['verdict']} |")
        md += ["", "Enriched diagnostic set (keyword strata; not a precision or recall estimate): " + " · ".join(
            f"{k} R {pct(c['recall'])} ({c['positives']}), FP {c['fp']}" for k, c in enr_cells.items()), "",
               "Paired errors on the same representative records (only one of the two right):", "",
               "| Cell | " + " | ".join(f"only {r} right | only GigaChat right" for r in refs) + " |",
               "|---|" + "---|---|" * len(refs)]
        for s in SOURCES:
            for t in TOPICS:
                row = []
                for r, rp in refs.items():
                    a = b = 0
                    for it in items:
                        if it["part"] != "history" or it["source"] != s or it["id"] not in pred or it["id"] not in rp:
                            continue
                        g = t in it["gold"]
                        mine = pred[it["id"]] is not None and t in pred[it["id"]]
                        theirs = t in rp[it["id"]]
                        a += (theirs == g) and (mine != g)
                        b += (mine == g) and (theirs != g)
                    row += [str(a), str(b)]
                md.append(f"| {s}/{t} | " + " | ".join(row) + " |")
        md.append("")
        manifest["runs"].append({
            "variant": variant, "model": model, "params": prm, "answered": n, "representative_answered": cov,
            "representative_total": n_rep, "status": dict(st), "tokens": dict(tok), "seconds": round(sum(secs), 1),
            "prompts": {str(f): {"sha256": p[1], "examples": p[2]} for f, p in pr.items()},
            "representative": rep_cells, "enriched": enr_cells,
            "models_reported": sorted({e.get("model_reported") or "" for e in entries.values()} - {""})})
        for k, e in entries.items():
            it = by_id[k]
            rows_csv.append([k, it["source"], it["part"], it["outer"], variant, model, e["status"],
                             ";".join(sorted(it["gold"])), ";".join(t["id"] for t in (e["answer"] or {}).get(
                                 "topics", [])), (e["answer"] or {}).get("residual") or "",
                             " | ".join(f'{t["id"]}: {t["quote"]}' for t in (e["answer"] or {}).get("topics", [])),
                             "; ".join(e["errors"])])
    md += choice_lines(manifest["runs"])
    (OUT / "comparison.md").write_text("\n".join(md), encoding="utf-8")
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    with open(OUT / "predictions.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["record_id", "source", "part", "outer_fold", "variant", "model", "status", "gold", "topics",
                    "residual", "quotes", "errors"])
        w.writerows(rows_csv)
    print("\n".join(md))


def choice_lines(runs: list) -> list:
    """The declared choice among complete runs: more passing cells; on a tie fewer failed answers, then fewer
    tokens. Then what the freeze file says, and whether the reserve may be scored."""
    done = [r for r in runs if r["representative_answered"] >= r["representative_total"]]
    if not done:
        return []

    def key(r):
        n = max(r["answered"], 1)
        return (-sum(c["verdict"] == "pass" for c in r["representative"].values()),
                (n - r["status"].get("ok", 0)) / n, r["tokens"].get("total_tokens", 0))
    ranked = sorted(done, key=key)
    desc = "; ".join(f"{r['variant']} · {r['model']}: {-key(r)[0]} of 8 cells, failed answers "
                     f"{100 * key(r)[1]:.1f}%, {key(r)[2]:,} tokens" for r in ranked)
    out = ["## Choice", "",
           "Rule (declared before the runs): more passing cells; on a tie fewer failed answers, then fewer tokens. "
           f"{desc}. Chosen: **{ranked[0]['variant']} · {ranked[0]['model']}**."]
    if config.GIGACHAT_FROZEN.exists():
        cfg = json.loads(config.GIGACHAT_FROZEN.read_text(encoding="utf-8"))
        out.append(f"Frozen in `nimbus/models/gigachat.json`: {cfg['variant']} · {cfg['model']}, prompt "
                   f"`{cfg['prompt_sha256'][:8]}`; {cfg['status']}.")
    passed = -key(ranked[0])[0] == 8
    out += ["", "**Development check: " + ("passed.** The frozen candidate may be scored once on the reserved "
                                          "sample." if passed else
                                          "not passed.** Under the decision rule the reserved sample stays "
                                          "unscored, and the released app keeps rules v1.1."), ""]
    return out


# ---------------------------------------------------------------- freeze and demo cache
def cmd_freeze(args) -> None:
    if config.GIGACHAT_FROZEN.exists():
        raise SystemExit(f"{config.GIGACHAT_FROZEN.name} exists: a candidate is frozen. A new prompt is a new "
                         "candidate: move the file aside deliberately and say so in the report.")
    man = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    runs = [r for r in man["runs"] if r["variant"] == args.variant]
    if not runs:
        raise SystemExit("run the variant on the representative records and `report` first")
    r = max(runs, key=lambda x: x["representative_answered"])
    if r["representative_answered"] < r["representative_total"]:
        raise SystemExit(f"only {r['representative_answered']} of {r['representative_total']} representative "
                         "records answered: the development comparison is incomplete")
    items = items_nonempty()
    ex = examples_for(items, None) if args.variant == "examples" else []
    prompt = gc.system_prompt(ex)
    passed = sum(c["verdict"] == "pass" for c in r["representative"].values())
    cfg = {"variant": args.variant, "model": r["model"], "params": r["params"], "schema_sha256": gc.SCHEMA_SHA256,
           "repair_sha256": gc.REPAIR_SHA256,
           "codebook_sha256": codebook_sha(), "system_prompt": prompt, "prompt_sha256": gc.sha256(prompt),
           "examples": [{"id": x["id"], "slot": x["slot"]} for x in ex],
           "created": dt.datetime.now().isoformat(timespec="seconds"),
           "status": f"candidate, not released: {passed} of 8 development cells pass",
           "quality": {"kind": "development (out-of-fold examples)" if ex else "development",
                       "title": f"GigaChat {args.variant} on the development base",
                       "records": r["representative_total"], "rows": list(r["representative"].values())}}
    config.GIGACHAT_FROZEN.write_text(json.dumps(cfg, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"froze {args.variant} ({cfg['prompt_sha256'][:8]}): {cfg['status']}. The reserved sample is scored once, "
          f"and only if the development verdict passes.")


def week_samples(pack, weeks) -> tuple:
    """The non-empty records of the weeks' digest samples, without reserved ones: the reserve is sent to the API
    only for its single scoring. Returns (records to ask, number of reserved records left out)."""
    reserve = dev_base.reserved_ids()
    todo, skipped = [], 0
    for week in weeks:
        for s in SOURCES:
            rs = sorted((r for r in pack.records if r["week"] == week and r["source"] == s),
                        key=lambda r: digest._order_key(week, s, r["record_id"]))[:config.DIGEST_SAMPLE_PER_SOURCE]
            for r in rs:
                if not r["text"].strip():
                    continue
                if r["record_id"] in reserve:
                    skipped += 1
                else:
                    todo.append({"id": r["record_id"], "text": r["text"]})
    return todo, skipped


def cmd_cache_weeks(args) -> None:
    """Answers of the frozen candidate for the demo weeks' samples, so the app can replay them offline."""
    clf = gc.GigaChatClassifier(config.GIGACHAT_FROZEN, config.GIGACHAT_CACHE)
    cfg = clf.config
    if cfg["codebook_sha256"] != codebook_sha():
        raise SystemExit("the codebook changed after the freeze: a new codebook needs a new candidate")
    todo, skipped = week_samples(ingest.load_pack(), args.weeks)
    print(f"{len(todo)} sampled records in {len(args.weeks)} weeks for the frozen candidate {clf.version}")
    if skipped:
        print(f"left out {skipped} reserved records: the reserve goes to the API only for its single scoring, so "
              "these weeks stay held in the candidate app")
    ask_all(todo, lambda it: (None, cfg["system_prompt"], cfg["prompt_sha256"]), cfg["variant"], cfg["model"],
            args.retry_failed, prm=cfg["params"], cb=cfg["codebook_sha256"])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("models")
    p = sub.add_parser("probe")
    p.add_argument("--model")
    p = sub.add_parser("run")
    p.add_argument("variant")
    p.add_argument("subset")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--model")
    p.add_argument("--retry-failed", action="store_true")
    p = sub.add_parser("report")
    p.add_argument("--price", type=float, default=0.0, help="RUB per 1,000 tokens, for the cost line")
    p = sub.add_parser("freeze")
    p.add_argument("variant")
    p = sub.add_parser("cache-weeks")
    p.add_argument("weeks", nargs="+")
    p.add_argument("--retry-failed", action="store_true")
    args = ap.parse_args()
    {"models": cmd_models, "probe": cmd_probe, "run": cmd_run, "report": cmd_report, "freeze": cmd_freeze,
     "cache-weeks": cmd_cache_weeks}[args.cmd](args)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # output has ≥, · and –: never fail on a cp1252 or ASCII console
    main()
