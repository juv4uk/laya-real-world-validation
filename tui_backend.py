import json, threading, time
from http.server import HTTPServer, BaseHTTPRequestHandler

class h(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.wfile.write(json.dumps({"profiles": ["multilingual", "laya-uk-tech-v1"], "loaded": ["multilingual"]}).encode())
        elif self.path == "/schema":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.wfile.write(json.dumps({"questions": {"domain": {"type": "choice", "instructions": "test"}, "failure": {"type": "choice", "instructions": "test"}}}).encode())
        elif self.path == "/load":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.wfile.write(json.dumps({"status": "loaded", "profile": "multilingual"}).encode())
        elif self.path == "/unload":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.wfile.write(json.dumps({"status": "unloaded"}).encode())
        elif self.path == "/predict":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.wfile.write(json.dumps({"answers": [{"choice": "build_toolchain", "answer_confidence": 0.85}], "routing": {"model": "multilingual"}}).encode())
        else:
            self.send_response(404)
            self.wfile.write(b"Not found")
    def log_message(self, format, *args):
        pass

s = HTTPServer(("127.0.0.1", 8765), h)
print("Backend OK on 127.0.0.1:8765", flush=True)
server.serve_forever()