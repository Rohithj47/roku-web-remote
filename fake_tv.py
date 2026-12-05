#!/usr/bin/env python3
"""Test stub simulating a Roku TV's ECP API on port 8060."""
from http.server import HTTPServer, BaseHTTPRequestHandler

class FakeTV(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0") or 0)
        self.rfile.read(length)
        # Echo the endpoint back as a tiny confirmation payload.
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        body = json_body(self.path)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/query/device-info":
            xml = "<DeviceInfo><ModelName>Roku-Stub</ModelName></DeviceInfo>"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(xml)))
            self.end_headers()
            self.wfile.write(xml.encode())
        else:
            self.send_response(404)
            self.end_headers()

def json_body(path):
    import json
    return json.dumps({"echo": path}).encode()

HTTPServer(("127.0.0.1", 8060), FakeTV).serve_forever()
