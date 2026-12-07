"""Build (or reuse) the local evidence database from the pack."""
from __future__ import annotations

import hashlib
import time

from . import __version__, config, db, digest, ingest
from .classify import Classifier


def fingerprint() -> str:
    h = hashlib.sha256()
    h.update(config.PACK_ZIP.read_bytes())
    h.update(config.TAXONOMY.read_bytes())
    h.update(__version__.encode())
    return h.hexdigest()


def ensure_db(force: bool = False, log=print):
    if not config.PACK_ZIP.exists():
        raise SystemExit(f"Data pack not found at {config.PACK_ZIP}. Download the full repository ZIP.")
    conn = db.connect(config.DB_PATH)
    fp = fingerprint()
    if not force and db.get_meta(conn, "fingerprint") == fp and conn.execute("SELECT COUNT(*) FROM snapshot").fetchone()[0]:
        log("Using the existing database (pack, rules and code unchanged).")
        return conn
    t = time.time()
    log("Building the evidence database from the data pack (takes a few seconds)...")
    pack = ingest.load_pack()
    ingest.store_pack(conn, pack)
    db.set_meta(conn, "pack_sha256", pack.pack_sha256)
    conn.commit()
    loaded = sum(b.rows_loaded for b in pack.batches)
    log(f"  imported {loaded:,} records ({len(pack.quarantine)} quarantined, "
        f"{sum(b.rows_duplicate for b in pack.batches)} duplicates dropped)")
    clf = Classifier()
    digest.classify_all(conn, clf)
    log(f"  classified with taxonomy {clf.version}")
    digest.build_all(conn, clf, progress=log)
    db.set_meta(conn, "fingerprint", fp)
    conn.commit()
    log(f"Done in {time.time() - t:.0f} s.")
    return conn
