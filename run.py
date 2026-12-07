"""One command: build the evidence database if needed and open the digest in your browser.

    python run.py                # Windows: py run.py
    python run.py --rebuild      # rebuild from the data pack
    python run.py --port 9000 --no-browser
"""
import argparse
import sys

if sys.version_info < (3, 9):
    sys.exit("Python 3.9 or newer is required (found %d.%d)." % sys.version_info[:2])

import errno  # noqa: E402
import threading  # noqa: E402
import webbrowser  # noqa: E402

from nimbus import build, web  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description="Nimbus weekly voice-of-customer digest (local prototype)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--rebuild", action="store_true", help="rebuild the database from the data pack")
    ap.add_argument("--no-browser", action="store_true", help="do not open a browser window")
    ap.add_argument("--build-only", action="store_true", help="build the database and exit")
    args = ap.parse_args()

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
    main()
