from __future__ import annotations

import argparse
import os
from http.server import BaseHTTPRequestHandler, HTTPServer


def make_handler(service_id: str, message: str) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            body = f"{message}\n".encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Service-Id", service_id)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            return

    return Handler


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", default="service")
    parser.add_argument("--port", type=int, default=int(os.getenv("SERVICE_PORT", "8080")))
    parser.add_argument("--message", default=os.getenv("CLIENT_MESSAGE", "hello client"))
    args = parser.parse_args()

    print(f"[{args.id}] serving on 127.0.0.1:{args.port}", flush=True)
    HTTPServer(("127.0.0.1", args.port), make_handler(args.id, args.message)).serve_forever()


if __name__ == "__main__":
    main()
