"""Build (or reuse) the local evidence database from the pack.

A rebuild never rewrites history. It stages a complete new database next to the live one:
import and classify the pack, carry over every frozen edition (with its evidence), every analyst correction
and every lead decision unchanged, build editions only for weeks that have none, and then switch the staged
file into service in one rename. If the rebuild is interrupted, the live database is untouched.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

from . import __version__, classifiers, config, db, digest, ingest

PKG = Path(__file__).resolve().parent
# Every input that changes derived data. A change to any of them triggers a staged rebuild on start.
DERIVED_INPUTS = ("__init__.py", "config.py", "db.py", "ingest.py", "classify.py", "classifiers.py", "tfidf.py",
                  "gigachat.py", "digest.py", "build.py", "taxonomy.json", "real_words.txt")
# Human records and frozen editions: carried over by every rebuild, never regenerated.
PRESERVED = ("snapshot", "snapshot_member", "snapshot_assignment", "snapshot_count", "audit_item",
             "correction", "decision")


def fingerprint() -> str:
    h = hashlib.sha256()
    h.update(config.PACK_ZIP.read_bytes())
    for name in DERIVED_INPUTS:
        h.update(name.encode())
        h.update((PKG / name).read_bytes())
    h.update(__version__.encode())
    # the classifier in use and its files: the TF-IDF artifact (vocabulary, weights, thresholds) or the frozen
    # GigaChat prompt and its answer cache
    h.update(f"classifier={config.CLASSIFIER}".encode())
    for f in config.candidate_files(config.CLASSIFIER):
        if f.exists():
            h.update(f.read_bytes())
    return h.hexdigest()


def _db_files(path: Path) -> list:
    return [path, path.with_name(path.name + "-wal"), path.with_name(path.name + "-shm"),
            path.with_name(path.name + "-journal")]


def _remove(path: Path) -> None:
    for f in _db_files(path):
        if f.exists():
            f.unlink()


def _carry_over(stage, live: Path, log) -> int:
    """Copy frozen editions and human records from the live database into the staged one."""
    stage.execute("ATTACH DATABASE ? AS old", (str(live),))
    try:
        old_tables = {r[0] for r in stage.execute("SELECT name FROM old.sqlite_master WHERE type='table'")}
        old_cols = {t: [r[1] for r in stage.execute(f"PRAGMA old.table_info({t})")] for t in old_tables}
        with stage:
            for t in PRESERVED:
                if t not in old_tables:
                    continue
                cols = [r[1] for r in stage.execute(f"PRAGMA main.table_info({t})") if r[1] in old_cols[t]]
                stage.execute(f"INSERT INTO main.{t}({','.join(cols)}) SELECT {','.join(cols)} FROM old.{t}")
            if "snapshot_member" in old_tables and "record_json" not in old_cols["snapshot_member"]:
                _upgrade_schema1_editions(stage, log)
        return stage.execute("SELECT COUNT(*) FROM snapshot").fetchone()[0]
    finally:
        stage.execute("DETACH DATABASE old")


def _upgrade_schema1_editions(stage, log) -> None:
    """Editions frozen before schema 2 stored IDs only. Fill their evidence from the old database's automatic
    output (the rules that froze them) and the re-imported records (same pack, same IDs)."""
    for m in stage.execute("SELECT m.snapshot_id, m.record_id, s.status, s.near_miss FROM main.snapshot_member m "
                           "LEFT JOIN old.record_status s ON s.record_id=m.record_id").fetchall():
        rec = stage.execute("SELECT * FROM main.record WHERE record_id=?", (m["record_id"],)).fetchone()
        has_topic = stage.execute("SELECT 1 FROM main.snapshot_assignment WHERE snapshot_id=? AND record_id=?",
                                  (m["snapshot_id"], m["record_id"])).fetchone()
        auto = m["status"] or "no_issue"
        final = "topic" if has_topic else ("analyst_cleared" if auto == "topic" else auto)
        stage.execute("UPDATE main.snapshot_member SET status=?, near_miss=?, final_status=?, record_json=? "
                      "WHERE snapshot_id=? AND record_id=?",
                      (auto, m["near_miss"], final,
                       json.dumps({f: rec[f] for f in digest.RECORD_FIELDS}) if rec else None,
                       m["snapshot_id"], m["record_id"]))
    stage.execute("UPDATE main.snapshot_assignment SET (span_start, span_end, matched, taxonomy_version) = "
                  "(SELECT a.span_start, a.span_end, a.matched, a.taxonomy_version FROM old.assignment a WHERE "
                  "a.record_id=main.snapshot_assignment.record_id AND a.topic=main.snapshot_assignment.topic) "
                  "WHERE origin='rule'")
    log("  upgraded editions frozen before schema 2 (evidence filled from the rules that froze them)")


def ensure_db(force: bool = False, log=print):
    if not config.PACK_ZIP.exists():
        raise SystemExit(f"Data pack not found at {config.PACK_ZIP}. Download the full repository ZIP.")
    live = config.DB_PATH
    fp = fingerprint()
    if live.exists() and not force:
        conn = db.connect(live)
        if db.get_meta(conn, "fingerprint") == fp and conn.execute("SELECT COUNT(*) FROM snapshot").fetchone()[0]:
            log("Using the existing database (pack, rules and code unchanged).")
            return conn
        conn.close()
    t = time.time()
    stage_path = live.with_name(live.name + ".staging")
    _remove(stage_path)                       # a leftover from an interrupted rebuild
    log("Building the evidence database from the data pack (takes a few seconds)...")
    stage = db.connect(stage_path)
    try:
        pack = ingest.load_pack()
        ingest.store_pack(stage, pack)
        db.set_meta(stage, "pack_sha256", pack.pack_sha256)
        db.set_meta(stage, "schema_version", db.SCHEMA_VERSION)
        stage.commit()
        log(f"  imported {sum(b.rows_loaded for b in pack.batches):,} records ({len(pack.quarantine)} quarantined, "
            f"{sum(b.rows_duplicate for b in pack.batches)} duplicates dropped)")
        clf = classifiers.load()
        digest.classify_all(stage, clf)
        log(f"  classified with {'model ' if getattr(clf, 'kind', 'rules') != 'rules' else 'taxonomy '}{clf.version}")
        if live.exists():
            kept = _carry_over(stage, live, log)
            log(f"  carried over {kept} frozen editions, analyst corrections and lead decisions unchanged")
        digest.build_missing(stage, clf, progress=log)
        db.set_meta(stage, "fingerprint", fp)
        stage.commit()
        stage.execute("PRAGMA journal_mode=DELETE")    # fold the WAL into the file before the switch
    finally:
        stage.close()
    if live.exists():                                  # flush the live WAL so no stale -wal survives the rename
        old = db.connect(live)
        old.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        old.execute("PRAGMA journal_mode=DELETE")
        old.close()
    try:
        os.replace(stage_path, live)
    except PermissionError:
        raise SystemExit("The database is in use by another running copy of the app. Close it and start again; "
                         "the live database was not changed.")
    for f in _db_files(live)[1:] + _db_files(stage_path)[1:]:    # stale WAL/SHM of the old and the staged file
        if f.exists():
            f.unlink()
    conn = db.connect(live)
    conn.execute("PRAGMA journal_mode=WAL")
    log(f"Done in {time.time() - t:.0f} s.")
    return conn
