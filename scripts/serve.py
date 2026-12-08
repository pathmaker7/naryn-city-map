"""Serve web/ on http://127.0.0.1:8642 (localhost only). Usage: python3 scripts/serve.py [port]"""
import functools
import http.server
import sys
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "web"


class Server(http.server.ThreadingHTTPServer):
    request_queue_size = 128  # default 5 drops parallel asset requests


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                      ".mjs": "text/javascript", ".geojson": "application/geo+json",
                      ".pbf": "application/x-protobuf"}


def main(port=8642):
    handler = functools.partial(Handler, directory=str(WEB))
    with Server(("127.0.0.1", port), handler) as s:
        print(f"Naryn map on http://127.0.0.1:{port}/", flush=True)
        s.serve_forever()


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 8642)
