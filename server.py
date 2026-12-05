#!/usr/bin/env python3
"""Roku ECP proxy server.

Serves a web-based remote (index.html) and forwards keypress / launch
requests to a Roku TV's unauthenticated ECP API (port 8060).

Usage:
    ROKU_IP=192.168.x.x python3 server.py
    python3 server.py --ip 192.168.x.x

Then open http://localhost:8080 (works from any device on the same Wi-Fi).
"""

import argparse
import os
import json
import re
import urllib.request
import urllib.error
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

PORT = 8080
TIMEOUT_SECONDS = 3
INDEX_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")

ALLOWED_KEYS = {
    "PowerOff",
    "PowerOn",
    "Home",
    "VolumeUp",
    "VolumeDown",
    "VolumeMute",
    "Up",
    "Down",
    "Left",
    "Right",
    "Select",
    "Back",
    "Play",
}

ALLOWED_APPS = {
    "12": "Netflix",
    "13": "Prime Video",
    "837": "YouTube",
}

IDENT_RE = re.compile(r"[A-Za-z0-9]+")


class ECPHandler(BaseHTTPRequestHandler):
    def send_json(self, obj, status=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_html(self):
        with open(INDEX_PATH, "rb") as f:
            body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def drain_body(self):
        # Discard any request body so the connection stays clean.
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length:
            self.rfile.read(length)

    def do_GET(self):
        self.drain_body()
        if self.path == "/" or self.path == "/index.html":
            self.send_html()
            return
        if self.path == "/api/device-info":
            try:
                req = urllib.request.Request(
                    f"http://{self.server.roku_ip}:8060/query/device-info"
                )
                with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
                    xml = resp.read().decode("utf-8", errors="replace")
                self.send_json({"ok": True, "device_info": xml})
            except Exception as e:
                self.send_json({"ok": False, "error": str(e)}, 502)
            return
        self.send_json({"ok": False, "error": f"unknown endpoint: {self.path}"}, 404)

    def do_POST(self):
        self.drain_body()
        if self.path.startswith("/api/keypress/"):
            key = self.path.split("/api/keypress/", 1)[1]
            self.proxy_press("keypress", key, ALLOWED_KEYS)
            return
        if self.path.startswith("/api/launch/"):
            app_id = self.path.split("/api/launch/", 1)[1]
            self.proxy_press("launch", app_id, ALLOWED_APPS)
            return
        self.send_json({"ok": False, "error": f"unknown endpoint: {self.path}"}, 404)

    def proxy_press(self, kind, ident, whitelist):
        if not IDENT_RE.fullmatch(ident) or ident not in whitelist:
            self.send_json(
                {"ok": False, "error": f"not allowed: {ident}"}, 400)
            return
        url = f"http://{self.server.roku_ip}:8060/{kind}/{ident}"
        try:
            req = urllib.request.Request(url, method="POST", data=b"")
            with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
                resp.read()
            self.send_json({"ok": True})
        except urllib.error.HTTPError as e:
            msg = f"TV returned HTTP {e.code}"
            if e.code == 403:
                msg += " (set Roku 'Control by mobile apps' to Permissive)"
            self.send_json({"ok": False, "error": msg}, 502)
        except Exception as e:
            self.send_json({"ok": False, "error": str(e)}, 502)

    def log_message(self, format, *args):
        print(f"[{self.server.roku_ip}] {format % args}")


def main():
    parser = argparse.ArgumentParser(description="Roku ECP proxy server")
    parser.add_argument("--ip", help="Roku TV IP address")
    parser.add_argument("--port", default=PORT, type=int, help="proxy port")
    args = parser.parse_args()

    roku_ip = args.ip or os.environ.get("ROKU_IP")
    if not roku_ip:
        parser.exit(
            2,
            "No Roku IP given. Set ROKU_IP or pass --ip, e.g.\n"
            "  ROKU_IP=192.168.x.x python3 server.py\n",
        )

    server = ThreadingHTTPServer(("0.0.0.0", args.port), ECPHandler)
    server.roku_ip = roku_ip
    print(f"Roku proxy: serving http://0.0.0.0:{args.port} -> {roku_ip}:8060")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    main()
