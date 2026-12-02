#!/usr/bin/env python3
"""Serve site/ on http://localhost:8000 with the checker pointed at a local
server, to try the website against `tintype serve --demo` on this machine:

    target/release/tintype serve --device cpu --bind 127.0.0.1:8791 \
        --demo --demo-origin http://localhost:8000 [--contributions DIR]
    scripts/serve-site.py

The page is served as it is on disk, except that `data-endpoint` on `#demo`
is replaced by the local endpoint. Nothing is cached, so edits show on
reload. With `--host 0.0.0.0` a phone on the same network can open the page
by this machine's address, to feel the touch behaviour on real hardware; the
local checker only answers a page on localhost, so checks themselves need a
deployed checker. See docs/WEBSITE.md.
"""
import argparse
import http.server
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "site"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--endpoint", default="http://127.0.0.1:8791/v1/detect", help="the local checker's detect URL")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1", help="0.0.0.0 to open the page from a phone on the same network")
    args = parser.parse_args()

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(ROOT), **k)

        def do_GET(self):
            if self.path.split("?")[0] not in ("/", "/index.html"):
                return super().do_GET()
            page = (ROOT / "index.html").read_text(encoding="utf-8")
            start = page.index('data-endpoint="') + len('data-endpoint="')
            body = (page[:start] + args.endpoint + page[page.index('"', start):]).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

    print(f"http://{args.host}:{args.port} -> {args.endpoint}")
    http.server.ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
