"""One command: build the evidence database if needed and open the digest in your browser.

    python run.py                # Windows: py run.py
    python run.py --rebuild      # rebuild from the data pack
    python run.py --port 9000 --no-browser
    python run.py --classifier tfidf   # the TF-IDF candidate, in its own database (var/nimbus-tfidf.sqlite3)
    python run.py --classifier gigachat   # the GigaChat candidate: offline replay of cached answers, own database
"""
import argparse
import sys

if sys.version_info < (3, 9):
    sys.exit("Python 3.9 or newer is required (found %d.%d)." % sys.version_info[:2])

import errno  # noqa: E402
import threading  # noqa: E402
import webbrowser  # noqa: E402

from nimbus import build, config, web  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description="Nimbus weekly voice-of-customer digest (local prototype)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--rebuild", action="store_true", help="rebuild the database from the data pack")
    ap.add_argument("--no-browser", action="store_true", help="do not open a browser window")
    ap.add_argument("--build-only", action="store_true", help="build the database and exit")
    ap.add_argument("--classifier", choices=("rules", "tfidf", "gigachat"), default=None,
                    help="rules (released, default), or a candidate in its own database: tfidf, or gigachat "
                         "(replays cached answers offline; never calls the API)")
    args = ap.parse_args()
    if args.classifier:
        config.CLASSIFIER = args.classifier
    if config.CLASSIFIER != "rules":
        need = {"tfidf": (config.TFIDF_ARTIFACT, "run evaluation/train_tfidf.py export first"),
                "gigachat": (config.GIGACHAT_FROZEN, "no frozen GigaChat candidate yet: run the development trial "
                                                     "(evaluation/gigachat_trial.py), then its freeze command")}
        path, how = need[config.CLASSIFIER]
        if not path.exists():
            sys.exit(f"No {path.name}: {how}.")
        config.DB_PATH = config.VAR_DIR / f"nimbus-{config.CLASSIFIER}.sqlite3"
        print(f"Candidate classifier '{config.CLASSIFIER}': using {config.DB_PATH.name}, separate from the "
              f"released digest.")

    build.ensure_db(force=args.rebuild)
    if args.build_only:
        return
    app = web.App()
    server = None
    for port in range(args.port, args.port + 20):
        try:
            server = web.serve(args.host, port, app)
            break
        except OSError as exc:
            if exc.errno not in (errno.EADDRINUSE, getattr(errno, "WSAEADDRINUSE", -1), 10048, 48, 98):
                raise
    if server is None:
        sys.exit(f"No free port between {args.port} and {args.port + 19}. Try --port 9000.")
    url = f"http://{args.host}:{server.server_address[1]}/"
    print(f"\nNimbus digest is running at {url}\nPress Ctrl+C to stop.\n", flush=True)
    if not args.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # output has ≥, · and –: never fail on a cp1252 or ASCII console
    main()
